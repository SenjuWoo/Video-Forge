"""Captions from speech timings, reusing AssetForge's Whisper runtime read-only.

Video-Forge never builds a second Whisper runtime: `providers.
whisper_runtime_provider()` detects AssetForge's installed speech runtime
(interpreter + smoke-test marker under the AssetForge audio home), and this
module runs `captions_worker.py` inside that interpreter with an argument
list, exactly as AssetForge runs its own audio worker. FFmpeg (the required
provider) extracts the soundtrack to 16 kHz mono WAV first, because the
transformers ASR pipeline garbles anything else. The runtime is another
forge's tree: this module writes nothing there except taking the shared GPU
lock file (`gpu.lock` in the audio home) so a caption run and an AssetForge
GPU job never hold the card at once.

Whisper's raw segments can run a whole sentence long; `shape_cues` turns
them (or word timings, with `words=True`) into readable cues: at most
`lines` lines of `max_chars` characters, never longer than `max_duration`
seconds, split at sentence ends and pauses, never overlapping.
"""

from __future__ import annotations

import contextlib
import itertools
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from . import media, providers

MODEL = "openai/whisper-large-v3-turbo"
GPU_WAIT_DEFAULT = 4 * 3600.0  # same default and variable as AssetForge's audio.gpu_lock
MIN_CUE = 0.6  # seconds a cue stays up at least, when the next cue leaves room
PAUSE_BREAK = 0.8  # a gap this long between words starts a new cue


# ---------------------------------------------------------------- formats


def _timestamp(seconds: float, fmt: str) -> str:
    total_ms = max(0, int(round(float(seconds) * 1000)))
    hours, rem = divmod(total_ms, 3_600_000)
    minutes, rem = divmod(rem, 60_000)
    secs, ms = divmod(rem, 1000)
    sep = "," if fmt == "srt" else "."
    return f"{hours:02d}:{minutes:02d}:{secs:02d}{sep}{ms:03d}"


def _cue_text(text: str) -> str:
    # a blank line would end the cue early in both formats; "-->" would read as timing
    lines = [" ".join(line.split()) for line in str(text).splitlines()]
    return "\n".join(line for line in lines if line).replace("-->", "->")


def render_srt(segments: list[dict]) -> str:
    blocks = [
        f"{i}\n{_timestamp(s['start'], 'srt')} --> {_timestamp(s['end'], 'srt')}\n{_cue_text(s['text'])}"
        for i, s in enumerate((s for s in segments if _cue_text(s["text"])), 1)
    ]
    return "\n\n".join(blocks) + "\n" if blocks else ""


def render_vtt(segments: list[dict]) -> str:
    blocks = [
        f"{_timestamp(s['start'], 'vtt')} --> {_timestamp(s['end'], 'vtt')}\n{_cue_text(s['text'])}"
        for s in segments
        if _cue_text(s["text"])
    ]
    return "WEBVTT\n\n" + ("\n\n".join(blocks) + "\n" if blocks else "")


# ---------------------------------------------------------------- cue shaping


def wrap(text: str, max_chars: int, lines: int) -> list[str] | None:
    """Split text into at most `lines` lines of at most `max_chars`; None when it cannot fit.

    Two-line cues are balanced (the split that minimises the longer line), as
    subtitle style guides prefer; a single word longer than the limit stands alone.
    """
    words = text.split()
    if not words:
        return []
    if len(text) <= max_chars or len(words) == 1:
        return [" ".join(words)]
    if lines < 2:
        return None
    if lines == 2:
        best = None
        for cut in range(1, len(words)):
            a, b = " ".join(words[:cut]), " ".join(words[cut:])
            if len(a) <= max_chars and len(b) <= max_chars:
                score = max(len(a), len(b))
                if best is None or score < best[0]:
                    best = (score, [a, b])
        return best[1] if best else None
    out: list[str] = []
    for word in words:  # greedy fill for 3+ lines
        if out and len(out[-1]) + 1 + len(word) <= max_chars:
            out[-1] += " " + word
        else:
            out.append(word)
    return out if len(out) <= lines and all(len(x) <= max_chars or " " not in x for x in out) else None


def _words(segments: list[dict], word_level: bool) -> list[dict]:
    """Timed words with a `brk` flag where a cue must end after them."""
    words: list[dict] = []
    for seg in segments:
        start, end = float(seg["start"]), float(seg["end"])
        end = max(end, start)
        tokens = str(seg["text"]).split()
        if not tokens:
            continue
        # spread the chunk's time over its tokens by length (a word-level chunk is one token)
        weights = [len(t) + 1 for t in tokens]
        total, acc = sum(weights), 0
        for tok, w in zip(tokens, weights, strict=True):
            t0 = start + (end - start) * acc / total
            acc += w
            words.append({"start": t0, "end": start + (end - start) * acc / total, "text": tok, "brk": False})
        if not word_level:
            words[-1]["brk"] = True  # keep Whisper's segment boundaries: they carry its timing
    for this, nxt in itertools.pairwise(words):
        if this["text"].endswith((".", "?", "!", "…")) or nxt["start"] - this["end"] >= PAUSE_BREAK:
            this["brk"] = True
    return words


def _rebalance(groups: list[list[dict]], max_chars: int, lines: int, max_duration: float) -> None:
    """Greedy filling leaves the end of a sentence as a one-word cue that flashes by: when a phrase ran over
    into a short cue, split the pair where the two halves are closest in length instead (in place)."""
    def size(group: list[dict]) -> int:
        return len(" ".join(w["text"] for w in group))

    def fits(group: list[dict]) -> bool:
        return (wrap(" ".join(w["text"] for w in group), max_chars, lines) is not None
                and group[-1]["end"] - group[0]["start"] <= max_duration)

    for i in range(1, len(groups)):
        before, after = groups[i - 1], groups[i]
        if before[-1]["brk"] or before[-1]["text"].endswith((",", ";", ":")) or size(after) * 3 > size(before):
            continue
        both = before + after
        cuts = [c for c in range(1, len(both)) if fits(both[:c]) and fits(both[c:])]
        if cuts:
            # on a tie the greedy split stays: it reads in the order the words were filled
            cut = min(cuts, key=lambda c: (abs(size(both[:c]) - size(both[c:])), c != len(before)))
            groups[i - 1], groups[i] = both[:cut], both[cut:]


def shape_cues(segments: list[dict], max_chars: int = 42, lines: int = 2, max_duration: float = 7.0,
               words: bool = False) -> list[dict]:
    """Readable caption cues from Whisper segments (or word timings when `words`).

    `max_chars <= 0` returns the segments unchanged (one cue per Whisper chunk).
    """
    clean = [
        {"start": float(s["start"]), "end": float(s["end"]), "text": " ".join(str(s["text"]).split())}
        for s in segments
        if str(s.get("text") or "").strip()
    ]
    if max_chars <= 0:
        return clean
    groups: list[list[dict]] = []
    current: list[dict] = []
    for word in _words(clean, words):
        candidate = [*current, word]
        text = " ".join(w["text"] for w in candidate)
        too_long = candidate[-1]["end"] - candidate[0]["start"] > max_duration
        if current and (wrap(text, max_chars, lines) is None or too_long):
            # prefer to end the full cue at its last comma (past its first half) over mid-phrase
            cut = next((i for i in range(len(current) - 1, len(current) // 2 - 1, -1)
                        if current[i]["text"].endswith((",", ";", ":"))), None)
            if cut is not None and cut < len(current) - 1:
                rest = [*current[cut + 1:], word]
                if wrap(" ".join(w["text"] for w in rest), max_chars, lines) is not None:
                    groups.append(current[:cut + 1])
                    current = rest
                    if word["brk"]:
                        groups.append(current)
                        current = []
                    continue
            groups.append(current)
            candidate = [word]
        current = candidate
        if word["brk"]:
            groups.append(current)
            current = []
    if current:
        groups.append(current)
    _rebalance(groups, max_chars, lines, max_duration)
    cues = []
    for group in groups:
        text = " ".join(w["text"] for w in group)
        cues.append({
            "start": group[0]["start"],
            "end": group[-1]["end"],
            "text": "\n".join(wrap(text, max_chars, lines) or [text]),
        })
    for i, cue in enumerate(cues):  # minimum display time without overlapping the next cue
        limit = cues[i + 1]["start"] if i + 1 < len(cues) else None
        want = max(cue["end"], cue["start"] + MIN_CUE)
        cue["end"] = min(want, limit) if limit is not None else want
        cue["start"], cue["end"] = round(cue["start"], 3), round(max(cue["end"], cue["start"] + 0.001), 3)
    return cues


# ---------------------------------------------------------------- GPU lock


def _gpu_wait() -> float:
    value = os.environ.get("ASSETFORGE_AUDIO_GPU_WAIT", "").strip()
    try:
        return max(0.0, float(value)) if value else GPU_WAIT_DEFAULT
    except ValueError:
        raise media.UsageError(f"ASSETFORGE_AUDIO_GPU_WAIT must be a number of seconds, not {value!r}") from None


def _lock(handle) -> None:
    handle.seek(0)
    if sys.platform == "win32":
        import msvcrt

        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
    else:
        import fcntl

        fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)


def _unlock(handle) -> None:
    handle.seek(0)
    if sys.platform == "win32":
        import msvcrt

        msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
    else:
        import fcntl

        fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


@contextlib.contextmanager
def _gpu_lock(audio_home: Path, wait: float | None = None):
    """Take AssetForge's shared GPU lock (`gpu.lock`, the same 1-byte OS lock its
    `audio.gpu_lock` uses), queueing up to ASSETFORGE_AUDIO_GPU_WAIT seconds
    (default 4 h; 0 fails at once). Two Whisper jobs on one 16 GB card have
    stalled this machine class before. If the lock file cannot be opened at
    all the run proceeds unlocked: the lock protects the machine, it does not
    change the output.
    """
    wait = _gpu_wait() if wait is None else max(0.0, wait)
    path = audio_home / "gpu.lock"
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        handle = open(path, "a+b")  # noqa: SIM115 - held for the block, closed in finally
    except OSError:
        yield
        return
    try:
        deadline = time.monotonic() + wait
        told = False
        while True:
            try:
                _lock(handle)
                break
            except OSError:
                if time.monotonic() >= deadline:
                    raise media.VideoError(
                        f"GPU busy: another AssetForge GPU job holds {path} (waited {wait:g} s; "
                        "ASSETFORGE_AUDIO_GPU_WAIT sets the wait)"
                    ) from None
                if not told:
                    print(f"waiting for the GPU: another AssetForge GPU job holds {path}", file=sys.stderr, flush=True)
                    told = True
                time.sleep(0.5)
        try:
            yield
        finally:
            with contextlib.suppress(OSError):
                _unlock(handle)
    finally:
        handle.close()


# ---------------------------------------------------------------- run


def _worker_env(audio_home: Path) -> dict:
    env = dict(os.environ)
    hf_home = audio_home / "hf"
    if hf_home.is_dir():
        env["HF_HOME"] = str(hf_home)
        snapshots = hf_home / "hub" / ("models--" + MODEL.replace("/", "--")) / "snapshots"
        cached = snapshots.is_dir() and any(child.is_dir() for child in snapshots.iterdir())
        # A fully cached model runs offline (no surprise 1.5 GB download);
        # a user-set HF_HUB_OFFLINE always wins, as in AssetForge.
        if cached and "HF_HUB_OFFLINE" not in env:
            env["HF_HUB_OFFLINE"] = "1"
    env.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
    env.setdefault("TORCHDYNAMO_DISABLE", "1")
    env.setdefault("PYTHONIOENCODING", "utf-8")
    env.setdefault("TOKENIZERS_PARALLELISM", "false")
    return env


def captions(src: Path, out: Path, fmt: str | None = None, language: str | None = None, *,
             max_chars: int = 42, lines: int = 2, words: bool = False, max_duration: float = 7.0) -> dict:
    """Transcribe `src` to an SRT/VTT caption file at `out` (exit codes via media errors)."""
    media._require_input(src)
    if fmt is None:
        fmt = "vtt" if out.suffix.lower() == ".vtt" else "srt"
    if fmt not in ("srt", "vtt"):
        raise media.UsageError(f"caption format must be srt or vtt, not {fmt!r}")
    if lines < 1 or max_duration <= 0:
        raise media.UsageError("--lines must be at least 1 and --max-duration positive")
    if media._same_file(src, out):
        raise media.UsageError(f"output {out} is the input file; choose another path")
    provider = providers.whisper_runtime_provider()
    if not provider["available"]:
        raise media.ProviderUnavailable(provider["reason"] or "the AssetForge speech runtime is not available",
                                        hint=providers.SPEECH_HINT)
    ffmpeg, _, reason = providers.ffmpeg_tools()
    if not ffmpeg:
        raise media.ProviderUnavailable(reason or "ffmpeg is not available", hint=providers.FFMPEG_HINT)
    audio_home = Path(provider["details"]["audio_home"])
    python = provider["path"]
    worker = Path(__file__).with_name("captions_worker.py")

    with tempfile.TemporaryDirectory(prefix="videoforge-captions-") as tmp:
        work = Path(tmp)
        wav = work / "audio.wav"
        media._run(
            [ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-y", "-i", media._arg(src), "-map", "0:a:0",
             "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(wav)],
            timeout=3600,
        )
        request = {"audio": str(wav), "language": language or "", "model": MODEL,
                   "timestamps": "word" if words else "segment"}
        request_path = work / "request.json"
        request_path.write_text(json.dumps(request, indent=1), encoding="utf-8")
        with _gpu_lock(audio_home):
            try:
                proc = subprocess.run(
                    [python, "-I", str(worker), str(request_path)],
                    capture_output=True, text=True, encoding="utf-8", errors="replace",
                    timeout=4 * 3600, env=_worker_env(audio_home), cwd=work, stdin=subprocess.DEVNULL,
                )
            except (OSError, subprocess.TimeoutExpired) as exc:
                raise media.VideoError(f"caption worker did not run: {exc}") from None
        try:
            result = json.loads((work / "result.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            raise media.VideoError(
                f"caption worker wrote no result (exit {proc.returncode}): {media._tail(proc.stderr)}"
            ) from None
        if not result.get("ok"):
            detail = media._tail(result.get("traceback") or "", lines=4)
            raise media.VideoError(f"caption worker failed: {result.get('error') or 'unknown error'}"
                                   + (f"\n{detail}" if detail else ""))
    raw = [
        {"start": float(c["start"]), "end": float(c["end"]), "text": str(c["text"]).strip()}
        for c in result.get("chunks") or []
        if str(c.get("text") or "").strip()
    ]
    segments = shape_cues(raw, max_chars=max_chars, lines=lines, max_duration=max_duration, words=words)
    media.write_text_atomic(out, render_srt(segments) if fmt == "srt" else render_vtt(segments))
    return {
        "source": str(src),
        "path": str(out),
        "format": fmt,
        "captions": len(segments),
        "segments": segments,
        "provider": "whisper-runtime",
        "model": MODEL,
        "timestamps": "word" if words else "segment",
        "max_chars": max_chars,
        "lines": lines,
        "language": result.get("language") or language or None,
        "audio_seconds": result.get("audio_seconds"),
        "worker_seconds": result.get("seconds"),
    }
