"""Agent contract: the checks every forge CLI and its MCP bridge must pass.

Shared shape across forges; only BASE (how to start this CLI) differs. Runs under
unittest and pytest, standard library only.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ["-m", "videoforge"]
PYTHONPATH = ["src"]
BRIDGE = ROOT / "forge_mcp.py"


def cli(*args: str, timeout: float = 180) -> subprocess.CompletedProcess:
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    if PYTHONPATH:
        env["PYTHONPATH"] = os.pathsep.join([str(ROOT / p) for p in PYTHONPATH] + [env.get("PYTHONPATH", "")])
    return subprocess.run([sys.executable, *BASE, *args], cwd=ROOT, env=env, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=timeout, stdin=subprocess.DEVNULL)


class AgentContract(unittest.TestCase):
    def test_version_exits_zero(self):
        r = cli("--version")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertRegex(r.stdout, r"\d+\.\d+\.\d+")

    def test_capabilities_and_plan_accept_json(self):
        for args in (("capabilities", "--json"), ("plan", "make a new thing", "--json")):
            r = cli(*args)
            self.assertNotEqual(r.returncode, 2, f"{args}: usage error\n{r.stdout}\n{r.stderr}")
            json.loads(r.stdout[r.stdout.index("{") if "{" in r.stdout else 0:] or "null")

    def test_capabilities_is_real_and_plan_never_routes_to_itself(self):
        r = cli("capabilities", "--json")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        caps = json.loads(r.stdout)
        self.assertIn("reframe", caps["commands"])
        for request in ("make a vertical short with captions", "plan a capabilities listing"):
            matches = json.loads(cli("plan", request, "--json").stdout)["matches"]
            self.assertFalse({"plan", "capabilities"} & {m["id"] for m in matches}, matches)

    def test_unknown_command_fails_with_usage(self):
        r = cli("no-such-command-xyz")
        self.assertNotEqual(r.returncode, 0)

    def test_usage_error_under_json_is_one_envelope(self):
        """exit 2, stderr empty, `error` + `fix` + `next`, and `next` names the subcommand and runs."""
        for args, nxt in ((("reframe", "--json"), "videoforge capabilities reframe --json"),
                          (("no-such-command-xyz", "--json"), "videoforge capabilities --json"),
                          (("export", "a.mp4", "b.mp4", "--preset", "myspace", "--json"),
                           "videoforge capabilities export --json")):
            r = cli(*args)
            self.assertEqual(r.returncode, 2, args)
            self.assertEqual(r.stderr, "", args)
            doc = json.loads(r.stdout)
            self.assertEqual(doc["error"]["kind"], "usage")
            self.assertTrue(doc["fix"])
            self.assertEqual(doc["next"], nxt)
            follow = cli(*nxt.split()[1:])
            self.assertEqual(follow.returncode, 0, follow.stdout)

    def test_failure_without_json_keeps_the_stderr_line(self):
        r = cli("info", "no-such-clip.mp4")
        self.assertEqual(r.returncode, 3)
        self.assertEqual(r.stderr.strip().splitlines(), ["input not found: no-such-clip.mp4"])
        self.assertEqual(json.loads(r.stdout)["next"], "videoforge capabilities info --json")

    def test_listings_stay_under_8kb_and_compact(self):
        for args in (("capabilities", "--json"), ("capabilities", "reframe", "--json"), ("doctor", "--json"),
                     ("providers", "--json"), ("plan", "burn subtitles into my clip", "--json")):
            r = cli(*args)
            size = len(r.stdout.encode("utf-8"))
            self.assertLess(size, 8192, f"{args}: {size} bytes")
            self.assertEqual(len(r.stdout.strip().splitlines()), 1, f"{args}: JSON is compact off a terminal")

    def test_capabilities_full_lists_every_argument_with_help(self):
        r = cli("capabilities", "--full", "--json")
        self.assertEqual(r.returncode, 0, r.stdout)
        commands = json.loads(r.stdout)["commands"]
        self.assertGreaterEqual(len(commands), 13)
        empty = [(c["command"], a["name"]) for c in commands for a in c["arguments"] if not a["help"]]
        self.assertEqual(empty, [])

    def test_plan_routes_common_requests(self):
        table = {
            "make a vertical short with captions": "export",
            "burn subtitles into my clip": "burn",
            "transcribe the speech to an srt file": "captions",
            "download a video from youtube": "fetch",
            "normalize the volume to -14 lufs": "export",
            "make a cover image for the video": "thumbnail",
            "turn my html animation into an mp4": "render",
            "start a new html title card": "compose",
            "check my html composition for errors": "check",
            "preview stills of my html page before rendering": "snapshot",
            "crop a landscape clip to square": "reframe",
            "add subtitles to my video": "captions",
            "is my gameplay clip stuttering": "inspect",
            "check if the animation froze, I cannot see video": "inspect",
        }
        for request, want in table.items():
            doc = json.loads(cli("plan", request, "--json").stdout)
            self.assertEqual(doc["matches"][0]["id"], want, (request, doc["matches"]))
            self.assertTrue(doc["next"].startswith(f"videoforge {want} "), doc["next"])

    def test_help_prints_text_and_exits_zero(self):
        for args in (("--help",), ("reframe", "--help"), ("capabilities", "--help")):
            r = cli(*args, timeout=60)
            self.assertEqual(r.returncode, 0, args)
            self.assertIn("usage:", r.stdout)

    @unittest.skipUnless(BRIDGE.is_file(), "this forge ships its own MCP server")
    def test_mcp_bridge_stdio_handshake(self):
        msgs = [{"jsonrpc": "2.0", "id": 1, "method": "initialize",
                 "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                                   "clientInfo": {"name": "t", "version": "0"}}},
                {"jsonrpc": "2.0", "method": "notifications/initialized"},
                {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
                {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                 "params": {"name": "x_capabilities", "arguments": {}}},
                {"jsonrpc": "2.0", "id": 4, "method": "no/such"}]
        feed = "".join(json.dumps(m) + "\n" for m in msgs)
        env = dict(os.environ, PYTHONPATH=os.pathsep.join(
            [str(ROOT / x) for x in PYTHONPATH] + [os.environ.get("PYTHONPATH", "")]))
        r = subprocess.run([sys.executable, str(BRIDGE)], input=feed, capture_output=True, text=True,
                           encoding="utf-8", timeout=240, cwd=ROOT, env=env)
        replies = {m["id"]: m for m in map(json.loads, r.stdout.splitlines())}
        init = replies[1]["result"]
        self.assertEqual(init["protocolVersion"], "2025-06-18")
        tid = init["serverInfo"]["name"]
        names = [t["name"] for t in replies[2]["result"]["tools"]]
        # a richer server may add tools; these four are the contract
        for k in ("plan", "capabilities", "doctor", "run"):
            self.assertIn(f"{tid}_{k}", names)
        self.assertIn("error", replies[3])  # wrong prefix is refused, not guessed
        self.assertEqual(replies[4]["error"]["code"], -32601)
        call = {"jsonrpc": "2.0", "id": 5, "method": "tools/call",
                "params": {"name": f"{tid}_capabilities", "arguments": {}}}
        r = subprocess.run([sys.executable, str(BRIDGE)], input=json.dumps(call) + "\n", capture_output=True,
                           text=True, encoding="utf-8", timeout=240, cwd=ROOT, env=env)
        res = json.loads(r.stdout)["result"]
        self.assertFalse(res["isError"], res)
        self.assertTrue(res["structuredContent"]["commands"])


if __name__ == "__main__":
    unittest.main()
