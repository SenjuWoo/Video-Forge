"""Repository guards: the release archive carries every file the docs name, the agent docs keep
their shape, and public tracked text carries no personal path or name. Standard library only.

The archive test builds the zip the release path builds (`git archive`, `export-ignore` honoured)
from the current index, so a staged file counts before it is committed. It skips outside a Git
checkout (an extracted release zip has no `.git`).
"""
from __future__ import annotations

import getpass
import io
import json
import re
import shutil
import subprocess
import sys
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERSION = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
PREFIX = f"Video-Forge-{VERSION}/"
DOCS = ("AGENTS.md", "CLAUDE.md", "README.md", "docs/RELEASE.md")
# names the docs use for things that are not files of this release, each with its reason
NOT_SHIPPED = {
    "docs/VIDEO.md": "AssetForge's doc, named as the asset-video route",
    "index.html": "a render project's composition file, written by the user",
    "reference/": "prompt gallery on GitHub main only (export-ignore, DECISIONS 2026-12-06)",
    "reference/opus5-5-videos/": "the same gallery",
    "dist/": "local, git-ignored release build folder",
    "dist/SHA256SUMS": "release asset written next to the zip",
    "lesson-inbox/": "the owner's local lesson inbox, git-ignored",
    "lesson.py": "the agent bundle's lesson tool, not a file of this forge",
}
PATH_TOKEN = re.compile(r"(?<![\w./-])((?:[\w-][\w.-]*/)+(?:[\w-][\w.-]*)?|[\w-][\w.-]*\."
                        r"(?:md|py|ps1|cmd|json|toml|yml|gif|mp4|png|html))(?![\w/-])")


def _git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, timeout=120)


def _in_git() -> bool:
    return (ROOT / ".git").exists() and shutil.which("git") is not None


def _named_paths() -> set[str]:
    names: set[str] = set()
    for doc in DOCS:
        # fenced blocks hold example commands (clip.mp4, OUT.srt), not repo files
        text = re.sub(r"```.*?```", "", (ROOT / doc).read_text(encoding="utf-8"), flags=re.S)
        for chunk in re.findall(r"`([^`]+)`|\]\(([^)#]+)\)", text):
            for part in chunk:
                if "://" in part or part.startswith(("gh ", "git ")):
                    continue  # URLs and API paths inside a gh/git command line
                for token in PATH_TOKEN.findall(part):
                    stem = token.rsplit("/", 1)[-1].split(".")[0]
                    if token.startswith("-") or "X.Y.Z" in token or (stem.isupper() and stem.isalpha()):
                        continue  # options and placeholders (OUT.mp4, Video-Forge-X.Y.Z/)
                    names.add(token.removeprefix("./"))
    return names


@unittest.skipUnless(_in_git(), "needs a Git checkout")
class ReleaseArchiveTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        tree = _git("write-tree")
        if tree.returncode != 0:
            raise unittest.SkipTest(f"git write-tree failed: {tree.stderr.decode(errors='replace')}")
        zipped = _git("archive", "--format=zip", f"--prefix={PREFIX}", tree.stdout.decode().strip())
        if zipped.returncode != 0:
            raise unittest.SkipTest(f"git archive failed: {zipped.stderr.decode(errors='replace')}")
        cls.names = zipfile.ZipFile(io.BytesIO(zipped.stdout)).namelist()

    def test_prefix_and_no_reference_gallery(self) -> None:
        self.assertTrue(all(n.startswith(PREFIX) for n in self.names))
        self.assertEqual([n for n in self.names if "/reference/" in n], [])

    def test_every_file_the_docs_name_ships(self) -> None:
        inside = {n[len(PREFIX):] for n in self.names}
        dirs = {p.rsplit("/", 1)[0] + "/" for p in inside if "/" in p}
        names = _named_paths()
        self.assertIn("forge_mcp.py", names)  # the scan must actually see the doc paths
        missing = sorted(n for n in names if n not in NOT_SHIPPED and n not in inside and n not in dirs)
        self.assertEqual(missing, [], "named by the docs but not in the release archive")
        for must in ("Install.ps1", "videoforge.cmd", "forge_mcp.py", "AGENTS.md", "CLAUDE.md", "VERSION",
                     "src/videoforge/cli.py", "uabs-companion.json", "docs/RELEASE.md"):
            self.assertIn(must, inside)


class AgentDocsTest(unittest.TestCase):
    def test_claude_md_imports_agents_md(self) -> None:
        self.assertEqual((ROOT / "CLAUDE.md").read_text(encoding="utf-8").strip(), "@AGENTS.md")

    def test_agents_md_is_small_and_names_real_commands(self) -> None:
        text = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
        self.assertLess(len(text.encode("utf-8")), 6144)
        sys.path.insert(0, str(ROOT / "src"))
        from videoforge import agent, cli
        known = {c["command"] for c in agent.commands(cli.build_parser())}
        used = set(re.findall(r"\bvideoforge ([a-z][a-z-]*)", text))
        self.assertTrue(used)
        self.assertEqual(sorted(used - known), [])


class JsonContractsTest(unittest.TestCase):
    """The agent bundle's tools read these files; nothing in this package does, so a broken one shows nowhere else."""

    def test_every_tracked_json_file_parses(self) -> None:
        names = {"uabs-companion.json", "upstreams.json"}  # also checked where there is no Git
        if _in_git():
            tracked = set(filter(None, _git("ls-files", "-z", "*.json").stdout.decode("utf-8").split("\0")))
            self.assertLessEqual(names, tracked)
            names = tracked
        for name in sorted(names):
            with self.subTest(file=name):
                self.assertIsInstance(json.loads((ROOT / name).read_text(encoding="utf-8-sig")), (dict, list))


@unittest.skipUnless(_in_git(), "needs a Git checkout")
class PublicTextTest(unittest.TestCase):
    """Public tracked text names only SenjuWoo: no home path, drive layout or machine user name.
    `reference/` is a vendored third-party gallery (its own authors' text) and is not scanned."""

    SYNTHETIC = re.compile(r"[A-Z]:/definitely/not/")
    PATTERNS = (
        re.compile(r"\b[A-Za-z]:[\\/]+(?:Users|Documents and Settings)[\\/]", re.I),
        re.compile(r"(?<![\w.])/(?:Users|home)/[A-Za-z]"),
        re.compile(r"\b[A-Za-z]:\\"),
        re.compile(r"\bAi (?:tools|documentation)\b", re.I),
        re.compile(r"github\.com/(?!SenjuWoo/)[\w.-]+/(?:Video-Forge|AssetForge)\b", re.I),
    )

    def test_no_personal_paths_or_names(self) -> None:
        files = _git("ls-files", "-z").stdout.decode("utf-8").split("\0")
        user = getpass.getuser()
        patterns = list(self.PATTERNS)
        if len(user) >= 3 and user.lower() not in {"runner", "runneradmin", "root", "user", "admin"}:
            patterns.append(re.compile(rf"\b{re.escape(user)}\b", re.I))
        hits = []
        for rel in filter(None, files):
            if rel.startswith("reference/"):
                continue
            path = ROOT / rel
            try:
                text = path.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                continue  # binary (png/gif/mp4)
            text = self.SYNTHETIC.sub("", text)
            for pattern in patterns:
                for m in pattern.finditer(text):
                    hits.append(f"{rel}: {m.group(0)!r}")
        self.assertEqual(hits, [])


if __name__ == "__main__":
    unittest.main()
