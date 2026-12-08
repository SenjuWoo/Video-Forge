"""Caption worker for Video-Forge.

Runs inside AssetForge's speech runtime (never inside Video-Forge's own
environment, never importing the videoforge package): started as
`<runtime python> -I captions_worker.py REQUEST.json` with an argument list.
The request names the 16 kHz mono WAV to hear; the worker loads Whisper once,
transcribes with timestamps, and writes RESULT.json beside the request.
That mirrors AssetForge's `audio_worker.py` protocol, but Video-Forge ships
its own worker because AssetForge's Whisper check returns text without
timings, and captions are timings.

Request:  {"audio": "<wav path>", "language": "<optional ISO/name>",
           "model": "<hf id>", "timestamps": "segment" | "word"}
Result:   {"ok": bool, "chunks": [{"start": f, "end": f, "text": s}],
           "text": s, "model": s, "timestamps": s, "audio_seconds": f,
           "seconds": f, "error"?: s, "traceback"?: s}
"""

from __future__ import annotations

import json
import sys
import time
import traceback
from pathlib import Path

DEFAULT_MODEL = "openai/whisper-large-v3-turbo"


def log(message: str) -> None:
    print(message, file=sys.stderr, flush=True)


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: captions_worker.py REQUEST.json", file=sys.stderr)
        return 2
    request_path = Path(sys.argv[1])
    result_path = request_path.with_name("result.json")
    request = json.loads(request_path.read_text(encoding="utf-8"))
    model = request.get("model") or DEFAULT_MODEL
    mode = "word" if request.get("timestamps") == "word" else "segment"
    result: dict = {"ok": False, "model": model, "timestamps": mode, "chunks": [], "text": ""}
    started = time.time()
    try:
        import soundfile as sf
        import torch
        from transformers import pipeline

        audio, sr = sf.read(request["audio"], dtype="float32", always_2d=False)
        if audio.ndim > 1:  # average channels down to mono
            audio = audio.mean(axis=1)
        if sr != 16000:
            # Given 44.1 kHz input, the transformers ASR pipeline returns a
            # run of dots instead of words (seen in AssetForge, 2026-11-13);
            # Video-Forge extracts 16 kHz itself, this is a belt-and-braces
            # resample for any request that did not.
            import torchaudio

            audio = torchaudio.functional.resample(torch.from_numpy(audio), sr, 16000).numpy()
            sr = 16000
        duration = len(audio) / float(sr)
        result["audio_seconds"] = round(duration, 3)
        cuda = torch.cuda.is_available()
        log(f"loading {model} ({'cuda' if cuda else 'cpu'}), {duration:.1f} s of audio, {mode} timestamps")
        pipe = pipeline(
            "automatic-speech-recognition",
            model=model,
            dtype=torch.float16 if cuda else torch.float32,
            device=0 if cuda else -1,
        )
        # transformers' Whisper pipeline takes return_timestamps=True (segment
        # timings, long-form sequential decoding past 30 s) or "word".
        kwargs: dict = {"return_timestamps": "word" if mode == "word" else True}
        if mode == "word":
            # word timings come from cross-attention per 30 s window: chunked decoding
            kwargs.update({"chunk_length_s": 30, "batch_size": 8})
        language = (request.get("language") or "").strip()
        if language:
            kwargs["generate_kwargs"] = {"language": language.lower(), "task": "transcribe"}
        heard = pipe({"raw": audio, "sampling_rate": sr}, **kwargs)
        chunks = []
        for chunk in heard.get("chunks") or []:
            start, end = chunk.get("timestamp") or (None, None)
            text = (chunk.get("text") or "").strip()
            if not text or start is None:
                continue
            # Whisper leaves the last chunk open-ended when speech runs to the end
            end = duration if end is None else end
            chunks.append({"start": float(start), "end": float(max(end, start)), "text": text})
        result["chunks"] = chunks
        result["text"] = (heard.get("text") or "").strip()
        result["ok"] = True
    except Exception as exc:  # the caller reports this as a run failure
        result["error"] = f"{type(exc).__name__}: {exc}"
        result["traceback"] = traceback.format_exc()[-4000:]
    result["seconds"] = round(time.time() - started, 2)
    result_path.write_text(json.dumps(result, indent=1, default=str), encoding="utf-8")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
