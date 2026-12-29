"""Video-Forge tests: pure logic always; real FFmpeg runs on generated clips (lavfi sources,
no downloaded fixtures) when FFmpeg is installed; the GPU Whisper path only when its env
gate names a real input. HTML compositions: tests/test_composition.py."""

import io
import itertools
import json
import os
import re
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

FFMPEG, FFPROBE, _ = providers.ffmpeg_tools()
HAVE_FFMPEG = bool(FFMPEG and FFPROBE)


def _cli(*argv: str) -> tuple[int, dict]:
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(list(argv))
    return code, json.loads(out.getvalue() or "{}")


def _ff(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([FFMPEG, "-hide_banner", "-nostdin", "-y", *args], check=True,
                          capture_output=True, text=True, timeout=300)


def _ssim(a: Path, b: Path) -> float:
    proc = subprocess.run([FFMPEG, "-hide_banner", "-nostdin", "-i", str(a), "-i", str(b), "-lavfi", "ssim",
                           "-f", "null", "-"], capture_output=True, text=True, timeout=300)
    return float(re.search(r"All:([0-9.]+)", proc.stderr).group(1))


def _frame(src: Path, out: Path, at: float = 0.5, vf: str | None = None) -> Path:
    _ff("-ss", str(at), "-i", str(src), *(["-vf", vf] if vf else []), "-frames:v", "1", str(out))
    return out


def _sample_rate(path: Path) -> int:
    out = subprocess.run([FFPROBE, "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=sample_rate",
                          "-of", "csv=p=0", str(path)], capture_output=True, text=True, timeout=60).stdout
    return int(out.strip())


@unittest.skipUnless(HAVE_FFMPEG, "ffmpeg/ffprobe not available")
class RealRun(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = tempfile.TemporaryDirectory(prefix="vf test ")  # a space, like real user paths
        cls.dir = Path(cls.tmp.name)
        cls.clip = cls.dir / "clip.mp4"
        _ff("-f", "lavfi", "-i", "testsrc2=size=640x360:rate=30:duration=2",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=2",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(cls.clip))
        cls.rotated = cls.dir / "rotated.mp4"  # stored 640x360, displayed 360x640 (phone footage)
        _ff("-display_rotation", "90", "-i", str(cls.clip), "-c", "copy", str(cls.rotated))
        cls.anamorphic = cls.dir / "anamorphic.mp4"  # stored 640x360, SAR 4:3 -> displayed ~853x360
        _ff("-i", str(cls.clip), "-vf", "setsar=4/3", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "copy",
            str(cls.anamorphic))
        cls.silent = cls.dir / "silent.mp4"
        _ff("-f", "lavfi", "-i", "testsrc2=size=640x360:rate=30:duration=2",
            "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", "2",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(cls.silent))
        cls.audio_only = cls.dir / "tone.m4a"
        _ff("-f", "lavfi", "-i", "sine=frequency=440:duration=2", "-c:a", "aac", str(cls.audio_only))

    @classmethod
    def tearDownClass(cls) -> None:
        cls.tmp.cleanup()

    # -- probe
    def test_info(self) -> None:
        meta = media.info(FFMPEG, self.clip)
        self.assertEqual((meta["width"], meta["height"]), (640, 360))
        self.assertEqual((meta["display_width"], meta["display_height"]), (640, 360))
        self.assertTrue(meta["audio"] and meta["video"])
        self.assertGreater(meta["duration"], 1.5)
        self.assertEqual(meta["rotation"], 0)

    def test_info_rotated_reports_display_size(self) -> None:
        meta = media.info(FFMPEG, self.rotated)
        self.assertEqual((meta["width"], meta["height"]), (640, 360))
        self.assertEqual(meta["rotation"], 90)
        self.assertEqual((meta["display_width"], meta["display_height"]), (360, 640))

    def test_info_audio_only_and_loudness_work(self) -> None:
        meta = media.info(FFMPEG, self.audio_only)
        self.assertFalse(meta["video"])
        self.assertIsNone(meta["width"])
        self.assertIsInstance(media.loudness(FFMPEG, self.audio_only)["measured"]["input_i"], float)
        code, payload = _cli("reframe", str(self.audio_only), str(self.dir / "x.mp4"))
        self.assertEqual(code, 6)
        self.assertIn("no video stream", payload["error"]["message"])

    def test_info_ignores_attached_cover_art(self) -> None:
        mp3 = self.dir / "cover.mp3"
        cover = self.dir / "cover.png"
        _ff("-f", "lavfi", "-i", "color=red:s=64x64", "-frames:v", "1", str(cover))
        _ff("-i", str(self.audio_only), "-i", str(cover), "-map", "0:a", "-map", "1:v", "-c:a", "libmp3lame",
            "-c:v", "png", "-disposition:v", "attached_pic", str(mp3))
        meta = media.info(FFMPEG, mp3)
        self.assertFalse(meta["video"])
        self.assertTrue(meta["audio"])

    # -- loudness
    def test_loudness_measures(self) -> None:
        report = media.loudness(FFMPEG, self.clip, -14.0)
        for key in ("input_i", "input_tp", "input_lra", "output_i"):
            self.assertIsInstance(report["measured"][key], float, key)
        self.assertFalse(report["silent"])

    def test_loudness_silence_is_valid_json(self) -> None:
        code, payload = _cli("loudness", str(self.silent), "--json")
        self.assertEqual(code, 0)
        self.assertTrue(payload["silent"])
        self.assertIsNone(payload["measured"]["input_i"])

    # -- reframe
    def test_reframe_crop_to_vertical(self) -> None:
        result = media.reframe(FFMPEG, self.clip, self.dir / "vertical.mp4", "9:16", "crop")
        self.assertEqual((result["width"], result["height"]), (1080, 1920))
        self.assertEqual(result["pix_fmt"], "yuv420p")

    def test_reframe_pad_to_square(self) -> None:
        result = media.reframe(FFMPEG, self.clip, self.dir / "square.mp4", "1:1", "pad")
        self.assertEqual((result["width"], result["height"]), (1080, 1080))

    def test_reframe_rotated_uses_the_displayed_frame(self) -> None:
        out = self.dir / "rot916.mp4"
        media.reframe(FFMPEG, self.rotated, out, "9:16", "crop")
        # the displayed 360x640 frame is already 9:16, so the whole frame must survive
        reference = _frame(self.rotated, self.dir / "rot_ref.png", vf="scale=1080:1920:flags=lanczos")
        self.assertGreater(_ssim(reference, _frame(out, self.dir / "rot_got.png")), 0.9)

    def test_reframe_anamorphic_keeps_display_aspect(self) -> None:
        out = self.dir / "anam11.mp4"
        media.reframe(FFMPEG, self.anamorphic, out, "1:1", "pad")
        proc = subprocess.run([FFMPEG, "-hide_banner", "-nostdin", "-i", str(out), "-vf", "cropdetect=limit=24:round=2",
                               "-frames:v", "10", "-f", "null", "-"], capture_output=True, text=True, timeout=120)
        height = int(re.findall(r"crop=\d+:(\d+):", proc.stderr)[-1])
        # 1080 / (853.3/360) = 456 px of picture; ignoring SAR would give 608
        self.assertAlmostEqual(height, 456, delta=12)

    def test_reframe_blur_trim_and_focus(self) -> None:
        result = media.reframe(FFMPEG, self.clip, self.dir / "blur.mp4", "9:16", "blur", start=0.5, end=1.5,
                               focus="0")
        self.assertEqual((result["width"], result["height"]), (1080, 1920))
        self.assertAlmostEqual(result["duration"], 1.0, delta=0.15)
        self.assertEqual(result["trim"], {"start": 0.5, "end": 1.5})

    def test_export_shorts_two_pass_loudness(self) -> None:
        out = self.dir / "short.mp4"
        result = media.export_platform(FFMPEG, self.clip, out, "shorts")
        self.assertEqual((result["width"], result["height"]), (1080, 1920))
        self.assertIsNotNone(result["loudness_before_input_i"])
        self.assertAlmostEqual(result["loudness_after_input_i"], -14.0, delta=1.0)
        self.assertIn(result["normalization"], ("linear", "dynamic"))
        self.assertLessEqual(result["loudness_after_true_peak"], -1.0)
        self.assertEqual(_sample_rate(out), 48000)

    def test_export_silent_track_is_left_alone(self) -> None:
        code, payload = _cli("export", str(self.silent), str(self.dir / "silent_out.mp4"), "--json")
        self.assertEqual(code, 0, payload)
        self.assertEqual(payload["normalization"], "none")
        self.assertTrue(payload["warnings"])
        self.assertEqual(_sample_rate(self.dir / "silent_out.mp4"), 48000)

    def test_export_preset_override_and_tiktok(self) -> None:
        code, payload = _cli("export", str(self.clip), str(self.dir / "tt.mp4"), "--preset", "tiktok",
                             "--lufs", "-16", "--crf", "23")
        self.assertEqual(code, 0, payload)
        self.assertEqual(payload["target_lufs"], -16.0)
        self.assertAlmostEqual(payload["loudness_after_input_i"], -16.0, delta=1.0)

    # -- burn / thumbnail
    def test_burn_captions_on_a_path_with_spaces(self) -> None:
        if not media.has_filter(FFMPEG, "subtitles"):
            self.skipTest("this FFmpeg build has no libass subtitles filter")
        srt = self.dir / "my caps, v1.srt"
        srt.write_text("1\n00:00:00,000 --> 00:00:01,900\nHello: captions, burned in\n", encoding="utf-8")
        out = self.dir / "burned out.mp4"
        code, payload = _cli("burn", str(self.clip), str(srt), str(out), "--style", "classic")
        self.assertEqual(code, 0, payload)
        self.assertEqual((payload["width"], payload["height"]), (640, 360))
        plain = _frame(self.clip, self.dir / "plain.png")
        self.assertLess(_ssim(plain, _frame(out, self.dir / "burned.png")), 0.995)  # pixels changed

    def test_burned_captions_stay_in_sync_with_start(self) -> None:
        if not media.has_filter(FFMPEG, "subtitles"):
            self.skipTest("this FFmpeg build has no libass subtitles filter")
        srt = self.dir / "sync.srt"
        srt.write_text("1\n00:00:00,000 --> 00:00:00,900\nA\n\n"
                       "2\n00:00:01,100 --> 00:00:02,000\nSECOND CAPTION, WIDE LINE\n", encoding="utf-8")
        full, cut = self.dir / "sync_full.mp4", self.dir / "sync_cut.mp4"
        plain = self.dir / "sync_plain.mp4"
        media.reframe(FFMPEG, self.clip, full, "16:9", "crop", "640x360", captions=srt)
        media.reframe(FFMPEG, self.clip, cut, "16:9", "crop", "640x360", start=1.0, captions=srt)
        media.reframe(FFMPEG, self.clip, plain, "16:9", "crop", "640x360", start=1.0)
        band = "crop=iw:ih*0.4:0:ih*0.6"  # the caption band
        # output 0.5 s of the cut is source 1.5 s: cue 2 must be on screen in both
        a = _frame(full, self.dir / "sync_a.png", at=1.5, vf=band)
        b = _frame(cut, self.dir / "sync_b.png", at=0.5, vf=band)
        p = _frame(plain, self.dir / "sync_p.png", at=0.5, vf=band)
        # relative oracle (encoder/libass noise differs per build): the cut's band must look
        # like the captioned source band, not the uncaptioned one. Measured: fixed +0.063,
        # cue times taken as output time (the old bug) -0.065.
        self.assertGreater(_ssim(a, b) - _ssim(p, b), 0.03)

    def test_start_on_sparse_keyframe_ts_keeps_video(self) -> None:
        # MPEG-TS, one keyframe, non-zero start time: FFmpeg's input seek decodes no video and
        # still exits 0 (0.3.0 shipped an audio-only "reframe" for this). Exact seek must recover.
        ts = self.dir / "sparse.ts"
        _ff("-f", "lavfi", "-i", "testsrc2=size=640x360:rate=25:duration=5", "-f", "lavfi", "-i", "sine=duration=5",
            "-c:v", "libx264", "-g", "300", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest",
            "-output_ts_offset", "3.1", "-f", "mpegts", str(ts))
        out = self.dir / "sparse_cut.mp4"
        code, payload = _cli("reframe", str(ts), str(out), "--aspect", "16:9", "--size", "640x360", "--start", "1")
        self.assertEqual(code, 0, payload)
        meta = media.info(FFMPEG, out)
        self.assertTrue(meta["video"], meta)
        self.assertAlmostEqual(meta["duration"], 4.0, delta=0.2)
        code, payload = _cli("thumbnail", str(ts), str(self.dir / "sparse.png"), "--at", "1")
        self.assertEqual(code, 0, payload)

    def test_thumbnail_sized_and_timed(self) -> None:
        result = media.thumbnail(FFMPEG, self.clip, self.dir / "thumb.jpg", size="1280x720")
        self.assertEqual((result["width"], result["height"]), (1280, 720))
        self.assertEqual(result["method"], "representative")
        timed = media.thumbnail(FFMPEG, self.rotated, self.dir / "thumb.png", at=1.0)
        self.assertEqual((timed["width"], timed["height"]), (360, 640))

    # -- what happens over time
    def test_inspect_finds_what_a_still_cannot_show(self) -> None:
        # 0-2 s moving, 2-3.5 s held, 3.5-4 s black, 4-6 s a second shot at 15 fps inside 30 fps; tone until 3 s
        bad = self.dir / "bad.mp4"
        _ff("-f", "lavfi", "-i", "testsrc2=s=640x360:r=30:d=2", "-f", "lavfi", "-i", "color=black:s=640x360:r=30:d=0.5",
            "-f", "lavfi", "-i", "mandelbrot=s=640x360:r=15", "-f", "lavfi", "-i", "sine=440:d=3", "-filter_complex",
            "[0]tpad=stop_mode=clone:stop_duration=1.5[a];[2]trim=duration=2,fps=30[c];[a][1][c]concat=n=3[v];"
            "[3]apad=whole_dur=6[s]", "-map", "[v]", "-map", "[s]", "-t", "6", "-c:v", "libx264", "-pix_fmt", "yuv420p",
            "-c:a", "aac", str(bad))
        sheet = self.dir / "bad.png"
        code, doc = _cli("inspect", str(bad), "--sheet", str(sheet), "--tiles", "12", "--json")
        self.assertEqual(code, 0, doc)
        self.assertEqual([f["kind"] for f in doc["findings"]], ["repeated_frames", "frozen", "silence", "black"])
        for kind, start, end in (("frozen", 2.0, 3.5), ("black", 3.5, 4.0)):
            self.assertEqual(len(doc[kind]), 1, doc[kind])
            self.assertAlmostEqual(doc[kind][0]["start"], start, delta=0.07)
            self.assertAlmostEqual(doc[kind][0]["end"], end, delta=0.07)
        self.assertAlmostEqual(doc["audio"]["silence"][0]["start"], 3.0, delta=0.1)
        self.assertEqual([round(c, 1) for c in doc["cuts"]], [3.5, 4.0])
        self.assertLess(doc["unique_fps"], 27)
        # the sheet is a picture of the times it lists: the one tile inside the black span is the black one
        tiles = doc["sheet"]
        size = media.info(FFMPEG, sheet)
        w, h = size["width"] / tiles["columns"], size["height"] / tiles["rows"]
        dark = []
        for i, at in enumerate(tiles["times"]):
            x, y = int((i % tiles["columns"] + 0.25) * w), int((i // tiles["columns"] + 0.25) * h)
            raw = subprocess.run([FFMPEG, "-v", "error", "-i", str(sheet), "-vf",
                                  f"crop={int(w / 2)}:{int(h / 2)}:{x}:{y},scale=1:1:flags=area,format=gray",
                                  "-f", "rawvideo", "-"], capture_output=True, check=True, timeout=60).stdout
            if raw[0] < 24:
                dark.append(at)
        self.assertEqual(dark, [at for at in tiles["times"] if 3.5 <= at < 4.0])
        self.assertEqual(len(dark), 1)

    def test_inspect_is_quiet_on_a_clean_clip_and_keeps_source_time(self) -> None:
        code, doc = _cli("inspect", str(self.clip), "--start", "1", "--sheet", str(self.dir / "s.jpg"), "--tiles", "3")
        self.assertEqual(code, 0, doc)
        self.assertEqual(doc["findings"], [])
        self.assertAlmostEqual(doc["sheet"]["times"][0], 1.0, delta=0.05)
        # slow, small movement is movement: a thin bar crossing a flat picture is not a frozen shot
        bar = self.dir / "bar.mp4"
        _ff("-f", "lavfi", "-i", "color=0x101820:s=1280x720:r=30:d=2", "-f", "lavfi", "-i",
            "color=0x3ec8e8:s=1280x16:r=30:d=2", "-filter_complex", "[0][1]overlay=x='-1280+t*427':y=704",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", str(bar))
        self.assertEqual(_cli("inspect", str(bar))[1]["findings"], [])

    def test_hdr_phone_footage_exports_with_its_real_colours(self) -> None:
        # HLG written into 8-bit H.264 unconverted plays grey and flat. Oracle: the SDR picture it was made from.
        if not (media.has_filter(FFMPEG, "zscale") and media.has_filter(FFMPEG, "tonemap")):
            self.skipTest("this FFmpeg build has no zscale/tonemap filter")
        sdr, hlg, out = (self.dir / n for n in ("sdr.mp4", "hlg.mp4", "hlg_out.mp4"))
        source = "color=0x7a5a46:s=640x360:r=25:d=0.4"  # a mid-tone: skin must keep its level exactly
        _ff("-f", "lavfi", "-i", source, "-vf", "scale=out_color_matrix=bt709,format=yuv420p", "-colorspace", "bt709",
            "-color_trc", "bt709", "-color_primaries", "bt709", "-c:v", "libx264", str(sdr))
        _ff("-i", str(sdr), "-vf", "zscale=pin=bt709:tin=bt709:min=bt709:p=bt2020:t=arib-std-b67:m=bt2020nc:npl=203,"
            "format=yuv420p10le",
            "-c:v", "libx264", "-color_primaries", "bt2020", "-color_trc", "arib-std-b67", "-colorspace", "bt2020nc",
            str(hlg))
        code, doc = _cli("export", str(hlg), str(out), "--preset", "youtube", "--size", "640x360")
        self.assertEqual((code, doc.get("source_hdr"), doc.get("hdr")), (0, "hlg", None), doc)

        def colour(path: Path) -> list[int]:
            return list(subprocess.run([FFMPEG, "-v", "error", "-i", str(path), "-frames:v", "1", "-vf",
                                        "scale=1:1:flags=area,format=yuv444p", "-f", "rawvideo", "-"],
                                       capture_output=True, check=True, timeout=60).stdout[:3])

        for got, want in zip(colour(out), colour(sdr), strict=True):
            self.assertLessEqual(abs(got - want), 4, (colour(out), colour(sdr)))

    # -- safety
    def test_output_that_is_the_input_is_refused(self) -> None:
        victim = self.dir / "victim.mp4"
        shutil.copyfile(self.clip, victim)
        size = victim.stat().st_size
        code, payload = _cli("reframe", str(victim), os.path.abspath(victim))
        self.assertEqual(code, 2)
        self.assertEqual(payload["error"]["kind"], "usage")
        self.assertEqual(victim.stat().st_size, size)

    def test_cli_info_and_missing_input(self) -> None:
        code, payload = _cli("info", str(self.clip), "--json")
        self.assertEqual(code, 0)
        self.assertEqual(payload["width"], 640)
        code, payload = _cli("info", str(self.dir / "nope.mp4"), "--json")
        self.assertEqual(code, 3)
        self.assertEqual(payload["error"]["kind"], "input_missing")

    def test_usage_errors_are_json(self) -> None:
        for argv in (
            ["reframe", str(self.clip), str(self.dir / "out.mkv")],
            ["reframe", str(self.clip), str(self.dir / "o.mp4"), "--focus", "2"],
            ["reframe", str(self.clip), str(self.dir / "o.mp4"), "--start", "1:99"],
            ["reframe", str(self.clip), str(self.dir / "o.mp4"), "--start", "1.5", "--end", "1"],
            ["export", str(self.clip), str(self.dir / "o.mp4"), "--lufs", "3"],
            ["loudness", str(self.clip), "--target", "-90"],
            ["thumbnail", str(self.clip), str(self.dir / "t.gif")],
        ):
            code, payload = _cli(*argv)
            self.assertEqual(code, 2, argv)
            self.assertEqual(payload["error"]["kind"], "usage", argv)

    def test_missing_ffprobe_fails_doctor_and_commands(self) -> None:
        with mock.patch.dict(os.environ, {"FFPROBE_EXE": str(self.dir / "no-ffprobe.exe")}):
            with mock.patch.object(providers, "PROBES", (providers.ffmpeg_provider,)):
                code, payload = _cli("doctor")
            self.assertEqual((code, payload["status"]), (5, "FAIL"))
            code, payload = _cli("info", str(self.clip))
            self.assertEqual(code, 4)
            self.assertIn("FFPROBE_EXE", payload["error"]["message"])


class AtomicOutputTest(unittest.TestCase):
    def test_failed_run_keeps_the_previous_output(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out.mp4"
            out.write_bytes(b"previous good render")
            with self.assertRaises(media.VideoError), media._atomic(out) as part:
                part.write_bytes(b"half")
                raise media.VideoError("encode died")
            self.assertEqual(out.read_bytes(), b"previous good render")
            self.assertEqual(sorted(p.name for p in Path(tmp).iterdir()), ["out.mp4"])


class ProvidersTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        # one real doctor run (every provider probed, cold yt-dlp included) shared by the shape checks
        cls.doctor_code, cls.doctor = _cli("doctor", "--json")

    def test_registry_shape(self) -> None:
        items = self.doctor["providers"]
        self.assertEqual([p["id"] for p in items], ["ffmpeg", "yt-dlp", "node", "whisper-runtime", "hyperframes"])
        for item in items:
            for key in ("available", "use", "reason", "required", "path", "version", "install_hint"):
                self.assertIn(key, item)

    def test_doctor_report(self) -> None:
        code, payload = self.doctor_code, self.doctor
        self.assertEqual(payload["version"], __version__)
        ffmpeg_ok = payload["providers"][0]["available"]
        self.assertEqual(code, 0 if ffmpeg_ok else 5)
        self.assertEqual(payload["status"], "PASS" if ffmpeg_ok else "FAIL")
        for check in payload["checks"]:  # a missing provider names its fix; a present one needs none
            self.assertEqual("fix" in check, check["status"] != "PASS", check)

    def test_set_but_wrong_ffmpeg_is_a_decision(self) -> None:
        # only the provider under test is probed: the assertion is about FFmpeg alone
        with mock.patch.dict(os.environ, {"FFMPEG_EXE": "Z:/definitely/not/ffmpeg.exe"}), \
                mock.patch.object(providers, "PROBES", (providers.ffmpeg_provider,)):
            code, payload = _cli("doctor")
        self.assertEqual((code, payload["status"]), (5, "FAIL"))
        self.assertIn("FFMPEG_EXE is set", payload["checks"][0]["reason"])

    def test_fetch_without_yt_dlp_is_provider_error(self) -> None:
        with mock.patch.dict(os.environ, {"YTDLP_EXE": "Z:/definitely/not/yt-dlp.exe"}):
            code, payload = _cli("fetch", "https://example.invalid/x", "out", "--json")
        self.assertEqual(code, 4)
        self.assertEqual(payload["error"]["kind"], "provider_unavailable")
        self.assertIn("winget install yt-dlp", payload["error"]["hint"])

    def test_fetch_rejects_option_like_urls(self) -> None:
        with mock.patch.dict(os.environ, {"YTDLP_EXE": sys.executable}):
            for url in ("--exec=calc", "-o", "file:///etc/passwd", "ytsearch:cats"):
                code, payload = _cli("fetch", "--", url, "out")
                self.assertEqual(code, 2, url)
                self.assertEqual(payload["error"]["kind"], "usage")

    def test_fetch_argv_is_safe(self) -> None:
        seen = {}

        def fake_run(cmd, timeout=0, cwd=None):
            seen["cmd"] = cmd
            return subprocess.CompletedProcess(cmd, 0, "", "")

        node = {"path": "C:/node/node.exe", "version": "v26.1.0"}
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(media, "_run_proc", fake_run), \
                mock.patch.object(media, "_run", return_value="--js-runtimes RUNTIME"), \
                mock.patch.object(providers, "node_provider", return_value=node):
            result = media.fetch("yt-dlp", "https://example.com/watch?v=1", Path(tmp), max_height=720,
                                 ffmpeg="ffmpeg-bin")
        cmd = seen["cmd"]
        self.assertEqual(cmd[cmd.index("--js-runtimes") + 1], "node:C:/node/node.exe")
        self.assertEqual(cmd[cmd.index("--encoding") + 1], "utf-8")
        self.assertEqual(cmd[-2:], ["--", "https://example.com/watch?v=1"])
        self.assertIn("--no-playlist", cmd)
        self.assertEqual(cmd[cmd.index("--ffmpeg-location") + 1], "ffmpeg-bin")
        self.assertIn("bv*[height<=720]+ba/b[height<=720]", cmd)
        self.assertEqual(result["files"], [])

    def test_fetch_names_what_went_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(providers, "node_provider", return_value={}):
            there = Path(tmp) / "What is this？ Café ｜ Part 1.mp4"
            there.write_bytes(b"x")
            gone = Path(tmp) / "gone.mp4"
            for printed, count in (([there, gone], 2), ([gone], None)):
                done = subprocess.CompletedProcess([], 0, "\n".join(map(str, printed)),
                                                   "WARNING: [youtube] formats may be missing\n")
                with mock.patch.object(media, "_run_proc", return_value=done):
                    if count is None:
                        with self.assertRaisesRegex(media.VideoError, "not there"):
                            media.fetch("yt-dlp", "https://example.com/1", Path(tmp))
                        continue
                    result = media.fetch("yt-dlp", "https://example.com/1", Path(tmp))
                self.assertEqual(len(result["warnings"]), count)
                self.assertTrue(Path(result["files"][0]).is_file())

    def test_only_bt709_video_is_left_as_it_is(self) -> None:
        def step(**meta):
            return media.bt709_filter({"width": 1920, "height": 1080, "pix_fmt": "yuv420p", "color_space": "bt709",
                                       "color_range": "tv", **meta})

        self.assertIsNone(step())
        self.assertIsNone(step(color_space=None, color_range=None))
        self.assertIn("yuv444p", step(pix_fmt="gbrp", color_space="gbr"))
        self.assertIn("yuv444p", step(pix_fmt="bgra", color_space=None))
        untagged = step(width=720, height=480, color_space="unknown")
        self.assertTrue(untagged.startswith("setparams=colorspace=smpte170m,"))
        self.assertIn("out_range=tv", step(pix_fmt="yuvj420p", color_range="pc"))


class CliContractTest(unittest.TestCase):
    def test_no_command_and_bad_args_are_json(self) -> None:
        self.assertEqual(_cli()[0], 2)
        code, payload = _cli("reframe")
        self.assertEqual(code, 2)
        self.assertIn("required", payload["error"]["message"])
        code, payload = _cli("export", "a.mp4", "b.mp4", "--preset", "myspace")
        self.assertEqual((code, payload["error"]["kind"]), (2, "usage"))

    def test_unexpected_exception_is_json_exit_6(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "a.mp4"
            src.write_bytes(b"x")
            with mock.patch.object(media, "info", side_effect=KeyError("width")), \
                    mock.patch.object(providers, "ffmpeg_tools", return_value=("ffmpeg", "ffprobe", "")):
                code, payload = _cli("info", str(src))
        self.assertEqual(code, 6)
        self.assertEqual(payload["error"]["kind"], "internal_error")


class PureMathTest(unittest.TestCase):
    def test_even_sizes(self) -> None:
        self.assertEqual(media._even(719), 718)
        self.assertEqual(media._even(720), 720)

    def test_parse_size_rejects_odd(self) -> None:
        with self.assertRaises(media.UsageError):
            media._parse_size("1081x1920")

    def test_ratio_and_number_guards(self) -> None:
        self.assertIsNone(media._ratio("0/0"))
        self.assertIsNone(media._ratio("N/A"))
        self.assertEqual(float(media._ratio("30000/1001")), 30000 / 1001)
        self.assertEqual(media._ratio("4:3"), media.Fraction(4, 3))
        self.assertIsNone(media._number("-inf"))
        self.assertIsNone(media._number("nan"))

    def test_parse_time_and_focus(self) -> None:
        self.assertEqual(media.parse_time("12.5"), 12.5)
        self.assertEqual(media.parse_time("1:05"), 65.0)
        self.assertEqual(media.parse_time("0:01:05.250"), 65.25)
        self.assertIsNone(media.parse_time(None))
        for bad in ("x", "1:60", "-3", "1:2:3:4"):
            with self.assertRaises(media.UsageError, msg=bad):
                media.parse_time(bad)
        self.assertEqual(media.parse_focus(None), (0.5, 0.5))
        self.assertEqual(media.parse_focus("0.2"), (0.2, 0.5))
        self.assertEqual(media.parse_focus("1,0"), (1.0, 0.0))

    def test_shape_filter_uses_decoded_frame(self) -> None:
        crop = media.shape_filter(1080, 1920, "crop", (0.25, 0.5))
        self.assertIn("min(iw,trunc(ih*1080/1920/2)*2)", crop)
        self.assertIn("(iw-ow)*0.25", crop)
        self.assertTrue(media.shape_filter(1080, 1080, "pad", sar_fix=True).startswith("scale=trunc(iw*sar/2)*2"))
        self.assertIn("overlay", media.shape_filter(1080, 1920, "blur"))
        with self.assertRaises(media.UsageError):
            media.shape_filter(2, 2, "stretch")

    def test_youtube_keeps_a_larger_source_and_never_enlarges_past_1080p(self) -> None:
        spec = media.PLATFORM_PRESETS["youtube"]
        for (w, h, fit), want in {
            (3840, 2160, "crop"): (3840, 2160), (4096, 2160, "crop"): (3840, 2160), (2560, 1440, "crop"): (2560, 1440),
            (3840, 1600, "crop"): (2560, 1440), (3840, 1600, "pad"): (3840, 2160), (1280, 720, "crop"): (1920, 1080),
        }.items():
            got = media._preset_size({"display_width": w, "display_height": h}, spec, fit)
            self.assertEqual(got, want, (w, h, fit))
        big = {"display_width": 3840, "display_height": 2160}
        self.assertEqual(media._preset_size(big, media.PLATFORM_PRESETS["shorts"], "crop"), (1080, 1920))

    def test_documented_sizes(self) -> None:
        # the public sizes; the real runs above prove that a chosen size reaches the file
        self.assertEqual(media.ASPECT_SIZES,
                         {"9:16": (1080, 1920), "16:9": (1920, 1080), "1:1": (1080, 1080), "4:5": (1080, 1350)})
        small = {"display_width": 640, "display_height": 360}
        self.assertEqual({name: media._preset_size(small, spec, spec["fit"])
                          for name, spec in media.PLATFORM_PRESETS.items()},
                         {"shorts": (1080, 1920), "reels": (1080, 1920), "tiktok": (1080, 1920),
                          "youtube": (1920, 1080), "instagram-feed": (1080, 1350)})

    def test_aac_bitrate_follows_the_channel_count(self) -> None:
        seen = []

        def fake_run(cmd, *_, **__):
            seen.append(cmd[cmd.index("-b:a") + 1])
            Path(cmd[-1]).write_bytes(b"x")
            return mock.Mock(stderr="")

        meta = {"video_stream": 0, "audio": True, "audio_stream": 1, "hdr": None}
        with (tempfile.TemporaryDirectory() as tmp, mock.patch.object(media, "_run_proc", fake_run),
              mock.patch.object(media, "_has_video", return_value=True)):
            for channels in (1, 2, 6, 8):
                media._encode("ffmpeg", Path("in.mp4"), Path(tmp) / "out.mp4", {**meta, "channels": channels}, "null")
        self.assertEqual(seen, ["192k", "384k", "512k", "512k"])

    def test_two_pass_loudnorm_args(self) -> None:
        m = {"input_i": -21.5, "input_tp": -9.0, "input_lra": 14.2, "input_thresh": -32.0, "target_offset": 0.3}
        af, lra = media._loudnorm_two_pass(-14.0, m)
        self.assertIn("linear=true", af)
        self.assertIn("measured_I=-21.50", af)
        self.assertEqual(lra, 16)  # raised above the measured range so the gain stays linear

    def test_subtitles_filter_quotes_style(self) -> None:
        f = media._subtitles_filter("captions.srt", "shorts", 15)
        self.assertTrue(f.startswith("subtitles=filename=captions.srt:force_style='"))
        self.assertIn("FontSize=15", f)
        self.assertEqual(media._subtitles_filter("captions.ass", None, None), "subtitles=filename=captions.ass")


class CaptionsPureTest(unittest.TestCase):
    """Caption formatting, cue shaping and provider gates: no GPU runtime, no FFmpeg needed."""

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

    def test_render_keeps_cues_intact(self) -> None:
        srt = captions.render_srt([{"start": 0, "end": 1, "text": "a\n\nb --> c"}])
        self.assertEqual(srt, "1\n00:00:00,000 --> 00:00:01,000\na\nb -> c\n")

    def test_wrap_balances_two_lines(self) -> None:
        self.assertEqual(captions.wrap("one two three four five six", 20, 2), ["one two three", "four five six"])
        self.assertIsNone(captions.wrap("one two three four five six seven eight nine", 10, 2))
        self.assertEqual(captions.wrap("supercalifragilistic", 5, 1), ["supercalifragilistic"])

    def test_shape_splits_long_segments(self) -> None:
        text = ("A phone records tall video, but the file often says it is wide, "
                "and the player turns it around before anyone sees it.")
        cues = captions.shape_cues([{"start": 10.0, "end": 18.0, "text": text}], max_chars=42, lines=2)
        self.assertGreater(len(cues), 1)
        for cue in cues:
            lines = cue["text"].split("\n")
            self.assertLessEqual(len(lines), 2)
            self.assertTrue(all(len(line) <= 42 for line in lines), cue)
        self.assertEqual(cues[0]["start"], 10.0)
        self.assertEqual(cues[-1]["end"], 18.0)
        self.assertTrue(cues[0]["text"].replace("\n", " ").endswith(","))  # split at a comma, not mid-phrase
        self.assertEqual(" ".join(c["text"].replace("\n", " ") for c in cues), text)
        for a, b in itertools.pairwise(cues):
            self.assertLessEqual(a["end"], b["start"])

    def test_a_sentence_that_barely_overflows_leaves_no_one_word_cue(self) -> None:
        text = "The quick brown fox jumps over the lazy dog while the farmer sleeps in the old red barn tonight."
        cues = captions.shape_cues([{"start": 0.0, "end": 6.0, "text": text}])
        self.assertEqual(" ".join(c["text"].replace("\n", " ") for c in cues), text)
        self.assertEqual(len(cues), 2)
        self.assertGreater(min(len(c["text"]) for c in cues), 40, cues)

    def test_shape_word_timings(self) -> None:
        tokens = ["This", "is", "a", "short", "caption", "test.", "Next", "sentence", "here"]
        words = [{"start": i * 0.4, "end": i * 0.4 + 0.35, "text": w} for i, w in enumerate(tokens)]
        cues = captions.shape_cues(words, max_chars=16, lines=1, words=True)
        self.assertEqual([c["text"] for c in cues], ["This is a short", "caption test.", "Next sentence", "here"])
        self.assertEqual(cues[1]["end"], 2.35)

    def test_shape_disabled_and_min_duration(self) -> None:
        raw = [{"start": 0.0, "end": 0.1, "text": " hi "}, {"start": 5.0, "end": 6.0, "text": "there"}]
        self.assertEqual(captions.shape_cues(raw, max_chars=0)[0]["text"], "hi")
        cues = captions.shape_cues(raw)
        self.assertAlmostEqual(cues[0]["end"], captions.MIN_CUE)

    def test_gpu_lock_contention_times_out(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            holder = captions._gpu_lock(home, wait=0)
            with holder, self.assertRaises(media.VideoError) as ctx, captions._gpu_lock(home, wait=0):
                pass
            self.assertIn("GPU busy", str(ctx.exception))
            with captions._gpu_lock(home, wait=0):  # released after the block
                pass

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
@unittest.skipUnless(os.environ.get("VIDEO_FORGE_SPEECH_WAV"),
                     "set VIDEO_FORGE_SPEECH_WAV to a spoken clip to run the real Whisper path")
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
            for seg in payload["segments"]:
                self.assertGreater(seg["end"], seg["start"])
            self.assertAlmostEqual(payload["segments"][-1]["end"], payload["audio_seconds"], delta=2.0)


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
        node = shutil.which("node")
        if not node:
            self.skipTest("node not available to resolve the shim entry")
        with tempfile.TemporaryDirectory() as tmp:
            entry = Path(tmp) / "node_modules" / "hyperframes" / "bin" / "hyperframes.mjs"
            entry.parent.mkdir(parents=True)
            entry.write_text("// entry", encoding="utf-8")
            shim = Path(tmp) / "hyperframes.cmd"  # global layout: <prefix>/hyperframes.cmd
            shim.write_text("@echo off", encoding="utf-8")
            with mock.patch.dict(os.environ, {"NODE_EXE": node}):
                argv = providers.hyperframes_argv(str(shim), ["--version"])
            self.assertEqual(argv[0], node)
            self.assertEqual(Path(argv[1]), entry)
            self.assertEqual(argv[2], "--version")

    def test_entry_point_named_directly_runs_through_node(self) -> None:
        with mock.patch.dict(os.environ, {"NODE_EXE": sys.executable}):
            argv = providers.hyperframes_argv("/x/bin/hyperframes.mjs", ["--version"])
        self.assertEqual((argv[0], argv[2]), (sys.executable, "--version"))


if __name__ == "__main__":
    unittest.main()
