"""Video-Forge: provider detection (pure) and, when FFmpeg is installed, real end-to-end runs
on a generated test clip (testsrc2 + sine tone, no downloaded fixtures)."""

import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from videoforge import __version__, captions, media, providers
from videoforge.cli import main

FFMPEG = providers.ffmpeg_provider()["path"]


def _cli(*argv: str) -> tuple[int, dict]:
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(list(argv))
    return code, json.loads(out.getvalue() or "{}")


@unittest.skipUnless(FFMPEG, "ffmpeg not available")
class RealRun(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = tempfile.TemporaryDirectory()
        cls.dir = Path(cls.tmp.name)
        cls.clip = cls.dir / "clip.mp4"
        subprocess.run(
            [
                FFMPEG, "-v", "error", "-y",
                "-f", "lavfi", "-i", "testsrc2=size=640x360:rate=30:duration=3",
                "-f", "lavfi", "-i", "sine=frequency=440:duration=3",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(cls.clip),
            ],
            check=True, capture_output=True, text=True, timeout=300,
        )

    @classmethod
    def tearDownClass(cls) -> None:
        cls.tmp.cleanup()

    def test_info(self) -> None:
        meta = media.info(FFMPEG, self.clip)
        self.assertEqual((meta["width"], meta["height"]), (640, 360))
        self.assertTrue(meta["audio"])
        self.assertGreater(meta["duration"], 2.5)

    def test_loudness_measures(self) -> None:
        report = media.loudness(FFMPEG, self.clip, -14.0)
        for key in ("input_i", "input_tp", "input_lra", "output_i"):
            self.assertIsInstance(report["measured"][key], float, key)
        self.assertEqual(report["target_lufs"], -14.0)

    def test_reframe_crop_to_vertical(self) -> None:
        out = self.dir / "vertical.mp4"
        result = media.reframe(FFMPEG, self.clip, out, "9:16", "crop")
        self.assertEqual((result["width"], result["height"]), (1080, 1920))
        self.assertEqual(result["pix_fmt"], "yuv420p")

    def test_reframe_pad_to_square(self) -> None:
        out = self.dir / "square.mp4"
        result = media.reframe(FFMPEG, self.clip, out, "1:1", "pad")
        self.assertEqual((result["width"], result["height"]), (1080, 1080))

    def test_export_shorts_normalises_loudness(self) -> None:
        out = self.dir / "short.mp4"
        result = media.export_platform(FFMPEG, self.clip, out, "shorts")
        self.assertEqual((result["width"], result["height"]), (1080, 1920))
        self.assertIsNotNone(result["loudness_before_input_i"])
        self.assertIsNotNone(result["loudness_after_input_i"])
        self.assertAlmostEqual(result["loudness_after_input_i"], -14.0, delta=3.0)

    def test_cli_info_and_missing_input(self) -> None:
        code, payload = _cli("info", str(self.clip), "--json")
        self.assertEqual(code, 0)
        self.assertEqual(payload["width"], 640)
        code, payload = _cli("info", str(self.dir / "nope.mp4"), "--json")
        self.assertEqual(code, 3)
        self.assertEqual(payload["error"]["kind"], "input_missing")


class ProvidersTest(unittest.TestCase):
    def test_registry_shape(self) -> None:
        items = providers.all_providers()
        ids = {p["id"] for p in items}
        self.assertEqual(ids, {"ffmpeg", "yt-dlp", "node", "whisper-runtime", "hyperframes"})
        for item in items:
            self.assertIn("available", item)
            self.assertIn("use", item)

    def test_doctor_report(self) -> None:
        code, payload = _cli("doctor", "--json")
        self.assertEqual(payload["version"], __version__)
        ffmpeg_ok = providers.ffmpeg_provider()["available"]
        self.assertEqual(code, 0 if ffmpeg_ok else 5)
        self.assertEqual(payload["status"], "PASS" if ffmpeg_ok else "FAIL")

    def test_fetch_without_yt_dlp_is_provider_error(self) -> None:
        provider = providers.yt_dlp_provider()
        if provider["available"]:
            self.skipTest("yt-dlp is installed here; the missing-provider path cannot be exercised")
        code, payload = _cli("fetch", "https://example.invalid/x", "out", "--json")
        self.assertEqual(code, 4)
        self.assertEqual(payload["error"]["kind"], "provider_unavailable")


class CaptionsPureTest(unittest.TestCase):
    """Caption formatting and provider gates: no GPU runtime, no FFmpeg needed."""

    SEGMENTS = [
        {"start": 0.0, "end": 1.5, "text": "Hello there."},
        {"start": 61.25, "end": 62.0, "text": "Second line."},
    ]

    def test_render_srt(self) -> None:
        self.assertEqual(
            captions.render_srt(self.SEGMENTS),
            "1\n00:00:00,000 --> 00:00:01,500\nHello there.\n\n"
            "2\n00:01:01,250 --> 00:01:02,000\nSecond line.\n",
        )
        self.assertEqual(captions.render_srt([]), "")

    def test_render_vtt(self) -> None:
        self.assertEqual(
            captions.render_vtt(self.SEGMENTS),
            "WEBVTT\n\n00:00:00.000 --> 00:00:01.500\nHello there.\n\n"
            "00:01:01.250 --> 00:01:02.000\nSecond line.\n",
        )
        self.assertEqual(captions.render_vtt([]), "WEBVTT\n\n")

    def test_captions_missing_input_is_exit_3(self) -> None:
        code, payload = _cli("captions", "nope-missing.mp4", "out.srt", "--json")
        self.assertEqual(code, 3)
        self.assertEqual(payload["error"]["kind"], "input_missing")

    def test_captions_without_runtime_is_exit_4_with_hint(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "clip.mp4"
            src.write_bytes(b"not really media; the provider gate must fire first")
            with mock.patch.dict(os.environ, {"ASSETFORGE_AUDIO_HOME": tmp}):
                code, payload = _cli("captions", str(src), str(Path(tmp) / "out.srt"), "--json")
        self.assertEqual(code, 4)
        self.assertEqual(payload["error"]["kind"], "provider_unavailable")
        self.assertIn("assetforge audio-setup speech", payload["error"]["message"])
        self.assertEqual(payload["error"]["hint"], "assetforge audio-setup speech")


@unittest.skipUnless(providers.whisper_runtime_provider()["available"], "AssetForge speech runtime not installed here")
@unittest.skipUnless(os.environ.get("VIDEO_FORGE_SPEECH_WAV"), "set VIDEO_FORGE_SPEECH_WAV to a spoken clip to run the real Whisper path")
class CaptionsRealTest(unittest.TestCase):
    def test_captions_real_speech(self) -> None:
        src = os.environ["VIDEO_FORGE_SPEECH_WAV"]
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "caps.srt"
            code, payload = _cli("captions", src, str(out), "--format", "srt", "--json")
            self.assertEqual(code, 0, payload)
            self.assertGreaterEqual(payload["captions"], 1)
            self.assertTrue(out.is_file() and out.stat().st_size > 0)
            self.assertTrue(payload["segments"][0]["text"].strip())
            self.assertGreaterEqual(payload["segments"][0]["end"], payload["segments"][0]["start"])


class HyperframesPureTest(unittest.TestCase):
    def test_argv_direct_binary(self) -> None:
        self.assertEqual(
            providers.hyperframes_argv("/tools/hyperframes", ["--version"]),
            [str(Path("/tools/hyperframes")), "--version"],
        )

    def test_argv_shim_without_entry_is_refused(self) -> None:
        with self.assertRaises(ValueError):
            providers.hyperframes_argv("somewhere/hyperframes.cmd", ["--version"])

    def test_argv_shim_uses_node_entry_in_npm_layout(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            entry = Path(tmp) / "node_modules" / "hyperframes" / "bin" / "hyperframes.mjs"
            entry.parent.mkdir(parents=True)
            entry.write_text("// entry", encoding="utf-8")
            shim = Path(tmp) / "hyperframes.cmd"  # global layout: <prefix>/hyperframes.cmd
            shim.write_text("@echo off", encoding="utf-8")
            node = shutil.which("node")
            if not node:
                self.skipTest("node not available to resolve the shim entry")
            argv = providers.hyperframes_argv(str(shim), ["--version"])
            self.assertEqual(argv[0], node)
            self.assertEqual(Path(argv[1]), entry)
            self.assertEqual(argv[2], "--version")

    def test_render_missing_project_is_exit_3(self) -> None:
        code, payload = _cli("render", "nope-missing-project", "out.mp4", "--json")
        self.assertEqual(code, 3)
        self.assertEqual(payload["error"]["kind"], "input_missing")


@unittest.skipUnless(providers.hyperframes_provider()["available"], "hyperframes not installed here")
@unittest.skipUnless(os.environ.get("VIDEO_FORGE_HYPER_PROJECT"), "set VIDEO_FORGE_HYPER_PROJECT to a HyperFrames project folder to run the real render")
class HyperframesRealTest(unittest.TestCase):
    def test_render_real_project(self) -> None:
        project = os.environ["VIDEO_FORGE_HYPER_PROJECT"]
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "rendered.mp4"
            code, payload = _cli("render", project, str(out), "--quality", "draft", "--json")
            self.assertEqual(code, 0, payload)
            self.assertTrue(out.is_file() and out.stat().st_size > 0)
            self.assertEqual(payload["bytes"], out.stat().st_size)


@unittest.skipUnless(FFMPEG, "ffmpeg not available")
class PureMathTest(unittest.TestCase):
    def test_even_sizes(self) -> None:
        self.assertEqual(media._even(719), 718)
        self.assertEqual(media._even(720), 720)

    def test_parse_size_rejects_odd(self) -> None:
        with self.assertRaises(media.VideoError):
            media._parse_size("1081x1920")

    def test_cli_parser_has_every_command(self) -> None:
        # exercise the two no-input commands through the parser
        for argv in (["doctor"], ["providers"]):
            code, _ = _cli(*argv, "--json")
            self.assertEqual(code, 0)


if __name__ == "__main__":
    unittest.main()
