"""Video-Forge: provider detection (pure) and, when FFmpeg is installed, real end-to-end runs
on a generated test clip (testsrc2 + sine tone, no downloaded fixtures)."""

import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from videoforge import media, providers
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
        self.assertEqual(payload["version"], "0.1.0")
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
