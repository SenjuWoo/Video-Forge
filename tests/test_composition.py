"""HTML compositions: compose, check, snapshot, render.

A stand-in HyperFrames (a Python file run through NODE_EXE) answers with the JSON shapes that
HyperFrames 0.10.63 printed, so the wrapper is tested everywhere. The real provider runs when
VIDEO_FORGE_HYPER_PROJECT is set: a project folder, or `starter` for the one `compose` writes.
"""
from __future__ import annotations

import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from html.parser import HTMLParser
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from videoforge import composition, providers
from videoforge.cli import main

FFMPEG, FFPROBE, _ = providers.ffmpeg_tools()
HAVE_FFMPEG = bool(FFMPEG and FFPROBE)

# argv and environment go to calls.json; the reply comes from reply.json beside this file
FAKE = '''
import json, os, pathlib, subprocess, sys
here = pathlib.Path(__file__).parent
args = sys.argv[1:]
if args == ["--version"]:
    print("9.9.9"); sys.exit(0)
env = {k: v for k, v in os.environ.items() if k.startswith(("HYPERFRAMES_", "PRODUCER_"))}
values = None
if "--variables-file" in args:
    values = json.loads(pathlib.Path(args[args.index("--variables-file") + 1]).read_text(encoding="utf-8"))
(here / "calls.json").write_text(json.dumps({"args": args, "env": env, "cwd": os.getcwd(), "values": values}))
reply = json.loads((here / "reply.json").read_text(encoding="utf-8"))
if reply["code"] == 0 and args[0] == "render":
    out = args[args.index("--output") + 1]
    subprocess.run([env["HYPERFRAMES_FFMPEG_PATH"], "-v", "error", "-f", "lavfi", "-i", "color=red:s=64x64:d=0.2",
                    "-pix_fmt", "yuv420p", out], check=True)
if args[0] == "snapshot" and reply["code"] == 0:
    folder = pathlib.Path(args[args.index("--output") + 1])
    for name in ("frame-00-at-0s.png", "contact-sheet.jpg"):
        (folder / name).write_bytes(b"new")
    reply["doc"] = {"ok": True, "frames": [{"path": str(folder / "frame-00-at-0s.png"), "time": 0}],
                    "contactSheets": [str(folder / "contact-sheet.jpg")]}
print(reply.get("noise", ""))
print(json.dumps(reply["doc"], indent=2))
print(reply.get("stderr", ""), file=sys.stderr)
sys.exit(reply["code"])
'''


def _cli(*argv: str) -> tuple[int, dict]:
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(list(argv))
    return code, json.loads(out.getvalue())


def _part(*findings: dict) -> dict:
    count = {s: sum(f["severity"] == s for f in findings) for s in ("error", "warning", "info")}
    return {"ok": not count["error"], "findings": list(findings), **{f"{s}Count": n for s, n in count.items()}}


def _report(ok: bool = True, **parts: dict) -> dict:
    doc = {"ok": ok, "strict": False, "browserSkipped": False, "lint": _part(), "runtime": _part(),
           "layout": _part() | {"samples": [0.5, 1.5]}, "contrast": _part(), "craft": _part(), "audio": _part()}
    return doc | parts


class _Page(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.tags: dict[str, dict] = {}

    def handle_starttag(self, tag, attrs):
        found = dict(attrs)
        self.tags[found.get("id") or tag] = found


class ComposeTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory(prefix="vf compose ")
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def _page(self, *extra: str) -> tuple[dict, _Page, str]:
        code, doc = _cli("compose", str(self.dir / "p"), *extra, "--json")
        self.assertEqual(code, 0, doc)
        text = Path(doc["path"]).read_text(encoding="utf-8")
        page = _Page()
        page.feed(text)
        return doc, page, text

    def test_text_survives_quotes_and_markup(self) -> None:
        title = "Fish & Chips' \"Best\" <b> $w Größe"
        _, page, _ = self._page("--title", title)
        declared = json.loads(page.tags["html"]["data-composition-variables"])
        self.assertEqual({v["id"]: v["default"] for v in declared}["title"], title)
        self.assertNotIn("b", page.tags)  # the title's <b> is text, not an element

    def test_shape_and_times_follow_the_arguments(self) -> None:
        doc, page, text = self._page("--size", "1920x1080", "--duration", "4", "--fps", "30000/1001")
        root = page.tags["root"]
        self.assertEqual((root["data-width"], root["data-height"], root["data-duration"], root["data-fps"]),
                         ("1920", "1080", "4", "30000/1001"))
        clip = page.tags["subtitle"]
        self.assertEqual(float(clip["data-start"]) + float(clip["data-duration"]), 4)
        self.assertNotIn("http", text)  # nothing to download
        self.assertIn('check "', doc["next"])  # the folder has a space

    def test_clips_end_with_the_video_and_next_is_quoted(self) -> None:
        _, page, _ = self._page("--duration", "1000.125")
        self.assertEqual(page.tags["root"]["data-duration"], "1000.125")
        clip = page.tags["subtitle"]
        self.assertEqual(float(clip["data-start"]) + float(clip["data-duration"]), 1000.125)
        self.assertEqual(composition._quoted(Path("a&b")), '"a&b"')
        self.assertEqual(composition._quoted(Path("plain-1.mp4")), "plain-1.mp4")

    def test_never_overwrites_and_checks_numbers(self) -> None:
        self._page()
        for extra in ((), ("--size", "1081x1920"), ("--duration", "0.5"), ("--duration", "nan"), ("--fps", "0"),
                      ("--fps", "60:1"), ("--fps", "+30"), ("--fps", "1_0"), ("--fps", "")):
            target = self.dir / ("p" if not extra else "q")
            code, doc = _cli("compose", str(target), *extra, "--json")
            self.assertEqual((code, doc["error"]["kind"]), (2, "usage"), extra)
        self.assertFalse((self.dir / "q").exists())


@unittest.skipUnless(HAVE_FFMPEG, "ffmpeg/ffprobe not available")
class WrapperTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory(prefix="vf hyper ")
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.project = self.dir / "my page"
        composition.compose(self.project)
        fake = self.dir / "fake.mjs"
        fake.write_text(FAKE, encoding="utf-8")
        clean = {k: v for k, v in os.environ.items() if not k.startswith(("HYPERFRAMES_", "PRODUCER_"))}
        patch = mock.patch.dict(os.environ, clean | {"NODE_EXE": sys.executable, "HYPERFRAMES_EXE": str(fake)},
                                clear=True)
        patch.start()
        self.addCleanup(patch.stop)

    def reply(self, doc: dict, code: int = 0, **more: str) -> None:
        (self.dir / "reply.json").write_text(json.dumps({"doc": doc, "code": code, **more}), encoding="utf-8")

    def call(self) -> dict:
        return json.loads((self.dir / "calls.json").read_text(encoding="utf-8"))

    def test_child_is_quiet_leaves_nothing_running_and_gets_our_ffmpeg(self) -> None:
        self.reply(_report())
        with mock.patch.dict(os.environ, {"HYPERFRAMES_NO_TELEMETRY": "0"}):
            self.assertEqual(_cli("check", str(self.project), "--json")[0], 0)
        call = self.call()
        self.assertEqual({k: v for k, v in call["env"].items() if "_NO_" in k or "SKIP" in k},
                         {"HYPERFRAMES_NO_TELEMETRY": "0",  # the user's own choice stays
                          "HYPERFRAMES_NO_UPDATE_CHECK": "1", "HYPERFRAMES_NO_AUTO_INSTALL": "1",
                          "HYPERFRAMES_SKIP_SKILLS": "1", "HYPERFRAMES_NO_WARM_CHECK": "1"})
        self.assertTrue(os.path.samefile(call["env"]["HYPERFRAMES_FFMPEG_PATH"], FFMPEG))
        # its low-priority encoder never ran on a full CPU (0 of 90 frames after 11 minutes)
        self.assertEqual({k: v for k, v in call["env"].items() if k.startswith("PRODUCER_")},
                         {"PRODUCER_ENABLE_STREAMING_ENCODE": "false", "PRODUCER_ENABLE_CHUNKED_ENCODE": "true",
                          "PRODUCER_CHUNK_SIZE_FRAMES": "1000000"})
        self.assertTrue(os.path.samefile(call["cwd"], self.project))

    def test_check_fail_is_exit_5_with_errors_first(self) -> None:
        warn = {"code": "w", "severity": "warning", "message": "small", "time": 0, "selector": "#a"}
        bad = {"code": "contrast_aa_failure", "severity": "error", "message": "low", "time": 1.5,
               "suggestedColor": "rgb(1,2,3)", "sourceFile": str(self.project / "compositions" / "x.html")}
        info = {"code": "audio_none", "severity": "info", "message": "no sound"}
        self.reply(_report(False, lint=_part(warn), contrast=_part(bad), audio=_part(info)), 1, noise="log line {x}")
        code, doc = _cli("check", str(self.project), "--at", "0.5, 1:02", "--json")
        self.assertEqual((code, doc["status"], doc["errors"], doc["warnings"]), (5, "FAIL", 1, 1))
        self.assertEqual([f["code"] for f in doc["findings"]], ["contrast_aa_failure", "w"])
        self.assertEqual(doc["findings"][0]["suggested_color"], "rgb(1,2,3)")
        self.assertEqual(doc["findings"][0]["file"], "compositions/x.html")
        self.assertNotIn("time", doc["findings"][1])  # lint has no time
        self.assertEqual(self.call()["args"][-2:], ["--at", "0.5,62.0"])

    def test_next_after_a_fail_asks_the_same_question(self) -> None:
        self.reply(_report(layout=_part({"code": "w", "severity": "warning", "message": "m"}) | {"samples": [1]}))
        _, doc = _cli("check", str(self.project), "--strict", "--at", "1,2", "--json")
        self.assertTrue(doc["next"].endswith('" --strict --at 1,2 --json'), doc["next"])

    def test_strict_fails_on_a_warning_hyperframes_lets_through(self) -> None:
        self.reply(_report(layout=_part({"code": "outside_safe_zone", "severity": "warning", "message": "m"})
                           | {"samples": [1]}))
        self.assertEqual(_cli("check", str(self.project), "--json")[0], 0)
        code, doc = _cli("check", str(self.project), "--strict", "--json")
        self.assertEqual((code, doc["ok"]), (5, False))

    def test_check_that_looked_at_no_frame_says_so(self) -> None:
        self.reply(_report(False, layout=_part()), 1)
        self.assertIn("no frame", _cli("check", str(self.project), "--json")[1]["note"])

    def test_provider_error_is_a_run_failure_not_a_verdict(self) -> None:
        self.reply({"ok": False, "error": {"message": "Chrome gone", "hint": "run doctor"}}, 1)
        for args in (("check",), ("snapshot", str(self.dir / "s")), ("render", str(self.dir / "o.mp4"))):
            code, doc = _cli(args[0], str(self.project), *args[1:], "--json")
            self.assertEqual((code, doc["error"]["kind"]), (6, "run_failed"), args)
            self.assertIn("Chrome gone: run doctor", doc["error"]["message"])

    def test_snapshot_keeps_the_files_already_in_the_folder(self) -> None:
        out = self.dir / "stills"
        out.mkdir()
        (out / "frame-99-at-9s.png").write_bytes(b"mine")
        self.reply({})
        code, doc = _cli("snapshot", str(self.project), str(out), "--at", "0", "--json")
        self.assertEqual(code, 0, doc)
        self.assertEqual((out / "frame-99-at-9s.png").read_bytes(), b"mine")
        for path in (doc["frames"][0]["path"], doc["sheets"][0]):
            self.assertEqual((Path(path).parent, Path(path).read_bytes()), (out, b"new"))
        self.assertIn("--no-end", self.call()["args"])

    def test_render_fails_on_missing_media_unless_allowed(self) -> None:
        out = self.dir / "o.mp4"
        out.write_bytes(b"earlier render")
        self.reply({"ok": False, "error": {"message": "Render failed", "hint": "- media_load_failed: image"}}, 1)
        code, doc = _cli("render", str(self.project), str(out), "--json")
        self.assertEqual(code, 6)
        self.assertIn("--no-best-effort", self.call()["args"])
        self.assertTrue(doc["next"].startswith("videoforge check "), doc["next"])
        self.assertEqual(out.read_bytes(), b"earlier render")
        self.reply({})
        self.assertEqual(_cli("render", str(self.project), str(out), "--allow-missing", "--json")[0], 0)
        self.assertIn("--best-effort", self.call()["args"])

    def test_render_never_replaces_a_file_the_page_uses(self) -> None:
        self.reply({})
        clip = self.project / "footage.mp4"
        clip.write_bytes(b"source")
        old = self.project / "old render.mp4"
        old.write_bytes(b"old")
        page = self.project / "index.html"
        page.write_text(page.read_text(encoding="utf-8").replace("</body>", '<video src="footage.mp4"></video></body>'),
                        encoding="utf-8")
        code, doc = _cli("render", str(self.project), str(clip), "--json")
        self.assertEqual((code, doc["error"]["kind"], clip.read_bytes()), (2, "usage", b"source"))
        self.assertEqual(_cli("render", str(self.project), str(old), "--json")[0], 0)  # a second take is normal

    def test_variables_file_from_windows_powershell(self) -> None:
        self.reply({})
        file = self.dir / "v.json"
        out = str(self.dir / "o.mp4")
        file.write_text('{"title": "Größe"}', encoding="utf-16")  # `... | Out-File v.json`
        self.assertEqual(_cli("render", str(self.project), out, "--variables", str(file), "--json")[0], 0)
        self.assertEqual(self.call()["values"], {"title": "Größe"})
        file.write_text('{"title": "Größe"}', encoding="cp1252")
        code, doc = _cli("render", str(self.project), out, "--variables", str(file), "--json")
        self.assertEqual((code, doc["error"]["kind"]), (2, "usage"))

    def test_render_passes_variables_span_and_format(self) -> None:
        self.reply({})
        file = self.dir / "v.json"
        file.write_text('{"title": "Größe"}', encoding="utf-8-sig")  # Windows editors add a BOM
        for value in (str(file), '{"title": "Größe"}'):
            code, doc = _cli("render", str(self.project), str(self.dir / "o.mov"), "--variables", value,
                             "--start", "1", "--end", "0:02", "--fps", "60", "--json")
            self.assertEqual(code, 0, doc)
            call = self.call()
            self.assertEqual(call["values"], {"title": "Größe"})
            line = " ".join(call["args"])
            for want in ("--format mov", "--start 1.0", "--end 2.0", "--fps 60", "--strict-variables"):
                self.assertIn(want, line)
            self.assertTrue(doc["transparency"])
        self.assertEqual([p.name for p in self.dir.glob(".o.*")], [])

    def test_bad_arguments_never_start_the_provider(self) -> None:
        project, out = str(self.project), str(self.dir / "o.mp4")
        (self.dir / "folder.mp4").mkdir()
        for args, code in ((("render", project, str(self.dir / "o.gif")), 2),
                           (("render", project, out, "--fps", "999"), 2),
                           (("render", project, out, "--start", "3", "--end", "2"), 2),
                           (("render", project, out, "--variables", "[1]"), 3),
                           (("render", project, out, "--variables", "{nope}"), 2),
                           (("render", project, out, "--variables", '{"n": NaN}'), 2),
                           (("render", project, out, "--variables", ""), 2),
                           (("render", project, out, "--fps", ""), 2),
                           (("render", project, out, "--fps", "30:1"), 2),
                           (("render", project, str(self.dir / "fake.mjs" / "o.mp4")), 2),
                           (("render", project, str(self.dir / "folder.mp4")), 2),
                           (("snapshot", project, str(self.dir / "fake.mjs" / "s")), 2),
                           (("compose", str(self.dir / "fake.mjs")), 2),
                           (("check", project, "--at", ""), 2),
                           (("render", str(self.dir), out), 3),
                           (("check", str(self.dir / "none")), 3),
                           (("check", project, "--at", "1,,2"), 2),
                           (("snapshot", project, str(self.dir / "fake.mjs")), 2),
                           (("snapshot", project, str(self.dir / "s"), "--frames", "0"), 2)):
            self.assertEqual(_cli(*args, "--json")[0], code, args)
        self.assertFalse((self.dir / "calls.json").exists())

    def test_a_wrong_ffmpeg_choice_is_not_bypassed(self) -> None:
        self.reply({})
        with mock.patch.dict(os.environ, {"FFMPEG_EXE": str(self.dir / "none.exe")}):
            code, doc = _cli("render", str(self.project), str(self.dir / "o.mp4"), "--json")
        self.assertEqual((code, doc["error"]["kind"]), (4, "provider_unavailable"))


@unittest.skipUnless(os.environ.get("VIDEO_FORGE_HYPER_PROJECT"),
                     "set VIDEO_FORGE_HYPER_PROJECT to `starter` or a project folder to run the real HyperFrames")
class HyperframesRealTest(unittest.TestCase):
    def test_check_snapshot_render(self) -> None:
        with tempfile.TemporaryDirectory(prefix="vf real ", ignore_cleanup_errors=True) as tmp:
            project = os.environ["VIDEO_FORGE_HYPER_PROJECT"]
            if project == "starter":
                project = str(Path(tmp) / "starter")
                self.assertEqual(_cli("compose", project, "--duration", "3", "--size", "540x960", "--json")[0], 0)
                code, doc = _cli("check", project, "--strict", "--json")
                self.assertEqual(code, 0, doc)
            code, doc = _cli("snapshot", project, str(Path(tmp) / "stills"), "--at", "0,1", "--json")
            self.assertEqual(code, 0, doc)
            self.assertEqual([f["time"] for f in doc["frames"]], [0, 1])
            out = Path(tmp) / "out.mp4"
            code, doc = _cli("render", project, str(out), "--quality", "draft", "--json")
            self.assertEqual(code, 0, doc)
            self.assertEqual(doc["bytes"], out.stat().st_size)
            if os.name == "nt":
                left = subprocess.run(["powershell.exe", "-NoProfile", "-Command",
                                       "@(Get-CimInstance Win32_Process -Filter \"Name='node.exe'\" | "
                                       "Where-Object { $_.CommandLine -match 'warmCheck' -and "
                                       "$_.CommandLine -match 'videoforge-snap' }).Count"],
                                      capture_output=True, text=True, timeout=60)
                self.assertEqual(left.stdout.strip(), "0", "a warm process was left running")


if __name__ == "__main__":
    unittest.main()
