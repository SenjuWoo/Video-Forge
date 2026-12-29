"""HTML compositions through HyperFrames: compose (a starter), check, snapshot, render.

HyperFrames is an optional detected provider (Node >= 22.19 + FFmpeg + headless Chrome on the
machine); this forge installs none of it. `compose` needs nothing: it writes one plain HTML file.
The provider always runs without a shell and without a terminal, and `providers.hyperframes_env`
keeps it from sending telemetry, updating itself or installing agent skills.
"""

from __future__ import annotations

import contextlib
import html
import json
import os
import re
import shutil
import string
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import unquote

from . import media, providers
from .media import InputMissing, ProviderUnavailable, UsageError, VideoError

QUALITIES = ("draft", "standard", "high")
FORMATS = {".mp4": "mp4", ".mov": "mov", ".webm": "webm"}  # mov (ProRes 4444) and webm (VP9) keep transparency
SECTIONS = ("lint", "runtime", "layout", "motion", "contrast", "craft", "audio")
MAX_FINDINGS = 40
CHECK_FAIL = 5
_SEVERITY = {"error": 0, "warning": 1}

# CSS animation only: no script library, so nothing is downloaded and there is no timeline to register.
STARTER = string.Template("""<!doctype html>
<html lang="en" data-composition-variables='$variables'>
  <head>
    <meta charset="utf-8" />
    <title>$title</title>
    <style>
      * { margin: 0; box-sizing: border-box; }
      html, body { width: ${w}px; height: ${h}px; overflow: hidden; background: #101418; }
      #root { position: relative; width: ${w}px; height: ${h}px; overflow: hidden; color: #fff;
              font-family: Inter, sans-serif; text-align: center; }
      #title { position: absolute; left: 18%; width: 64%; bottom: ${title_bottom}%; line-height: 1.05;
               font-size: ${big}px; font-weight: 900; animation: settle 0.8s cubic-bezier(0.2, 0.8, 0.2, 1) both; }
      #subtitle { position: absolute; left: 18%; width: 64%; top: ${subtitle_top}%; line-height: 1.3;
                  font-size: ${small}px; font-weight: 400; animation: rise 0.6s cubic-bezier(0.2, 0.8, 0.2, 1) both; }
      #glow { position: absolute; left: -40%; top: 0; width: 180%; height: 100%;
              background: radial-gradient(closest-side, #1f5f8a, transparent);
              animation: drift ${duration}s linear both; }
      #progress { position: absolute; left: 0; bottom: 0; width: 100%; height: ${bar}px; background: #4cc2ff;
                  transform-origin: left; animation: grow ${duration}s linear both; }
      @keyframes settle { from { transform: scale(1.12); } to { transform: none; } }
      @keyframes rise { from { opacity: 0; transform: translateY(${bar}px); } to { opacity: 1; transform: none; } }
      @keyframes drift { from { transform: translate(-25%, -30%); } to { transform: translate(25%, 30%); } }
      @keyframes grow { from { transform: scaleX(0); } to { transform: scaleX(1); } }
    </style>
  </head>
  <body>
    <!-- Times are seconds. A clip shows from data-start for data-duration; raise the root's
         data-duration to make the video longer. Rules: docs/COMPOSITIONS.md in Video-Forge. -->
    <div id="root" data-composition-id="main" data-start="0" data-duration="$duration"
         data-width="$w" data-height="$h" data-fps="$fps" data-no-timeline>
      <div id="glow"></div>
      <h1 id="title" class="clip" data-start="0" data-duration="$duration" data-track-index="0"
          data-var-text="title">$title</h1>
      <p id="subtitle" class="clip" data-start="0.5" data-duration="$sub_duration" data-track-index="1"
         data-var-text="subtitle">$subtitle</p>
      <div id="progress"></div>
    </div>
  </body>
</html>
""")


def _quoted(path: Path) -> str:
    """A path for a `next` line: quoted unless every character is plain in cmd, PowerShell and sh."""
    text = str(path)
    return text if re.fullmatch(r"[\w./\\:-]+", text) else f'"{text}"'


def _number(value: float) -> str:
    return f"{value:.3f}".rstrip("0").rstrip(".")


def _project(project: Path) -> Path:
    if not project.is_dir():
        raise InputMissing(f"project folder not found: {project}")
    if not (project / "index.html").is_file():
        raise InputMissing(f"no index.html in {project}: it is the composition",
                           hint="videoforge compose DIR writes a starter index.html")
    return project


def _fps(text: str) -> str:
    # only the forms HyperFrames reads: it renders at 30 without a word when data-fps is anything else
    rate = media._ratio(text) if re.fullmatch(r"[0-9]+(/[0-9]+)?", text) else None
    if rate is None or not 1 <= rate <= 240:
        raise UsageError(f"fps must be 1 to 240, e.g. 30 or 30000/1001, not {text!r}")
    return text


def _document(text: str) -> dict | None:
    """The JSON document in a child's stdout; progress or log lines may come before it."""
    start = text.find("{")
    while start != -1:
        with contextlib.suppress(ValueError):
            value = json.loads(text[start:])
            return value if isinstance(value, dict) else None
        newline = text.find("\n{", start)
        start = newline + 1 if newline != -1 else -1
    return None


def _run(args: list[str], project: Path, timeout: float) -> tuple[subprocess.CompletedProcess, dict | None, str]:
    """Run HyperFrames in the project folder: (process, its JSON document, its version)."""
    provider = providers.hyperframes_provider()
    if not provider["available"]:
        raise ProviderUnavailable(provider["reason"] or "hyperframes is not available",
                                  hint=providers.HYPERFRAMES_HINT)
    ffmpeg, ffprobe, reason = providers.ffmpeg_tools()
    if not (ffmpeg and ffprobe):
        raise ProviderUnavailable(reason or "ffmpeg is not available", hint=providers.FFMPEG_HINT)
    env = providers.hyperframes_env() | {"HYPERFRAMES_FFMPEG_PATH": os.path.abspath(ffmpeg),
                                         "HYPERFRAMES_FFPROBE_PATH": os.path.abspath(ffprobe)}
    try:
        proc = subprocess.run(
            providers.hyperframes_argv(provider["path"], args), capture_output=True, text=True, encoding="utf-8",
            errors="replace", timeout=timeout, cwd=str(project), env=env, stdin=subprocess.DEVNULL,
        )
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        raise VideoError(f"hyperframes {args[0]} did not finish: {exc}") from None
    return proc, _document(proc.stdout or ""), provider["version"]


def _failure(command: str, proc: subprocess.CompletedProcess, doc: dict | None) -> VideoError:
    error = (doc or {}).get("error")
    if isinstance(error, dict) and error.get("message"):
        text = ": ".join(str(error[k]).strip() for k in ("message", "hint") if error.get(k))
    else:
        text = media._tail(proc.stderr or proc.stdout) or "no message"
    return VideoError(f"hyperframes {command} failed (exit {proc.returncode}): {text}")


def _times(text: str) -> str:
    """'0.5, 1:02' -> '0.5,62'; anything that is not a list of times is a usage error."""
    times = [media.parse_time(t.strip() or None) for t in text.split(",")]
    if any(t is None for t in times):
        raise UsageError(f"--at takes times separated by commas, e.g. 0.5,2,4.5, not {text!r}")
    return ",".join(str(t) for t in times)


# ---------------------------------------------------------------- commands


def compose(outdir: Path, *, size: str = "1080x1920", duration: float = 6.0, fps: str = "30",
            title: str = "Your title", subtitle: str = "One line that says why it matters") -> dict:
    """Write a starter composition that passes `check`. Nothing is run or downloaded."""
    w, h = media._parse_size(size)
    _fps(fps)
    if not 3 <= duration <= 3600:
        raise UsageError(f"duration must be 3 to 3600 seconds (a closing line needs 2 s on screen), not {duration:g}")
    page = Path(os.path.abspath(outdir)) / "index.html"
    if page.exists():
        raise UsageError(f"{page} exists; choose another folder (it would be overwritten)")
    unit = min(w, h)
    # tall video: inside the area TikTok, Reels and Shorts all keep clear (x 11-82%, y 15-43%)
    title_bottom, subtitle_top = (66, 35.5) if h > 1.5 * w else (52, 51)
    variables = [{"id": "title", "type": "string", "label": "Title", "default": title},
                 {"id": "subtitle", "type": "string", "label": "Subtitle", "default": subtitle}]
    media.write_text_atomic(page, STARTER.substitute(
        w=w, h=h, fps=fps, duration=_number(duration), sub_duration=_number(duration - 0.5),
        big=round(unit * 0.11), small=round(unit * 0.045), bar=max(4, round(unit * 0.02)),
        title_bottom=title_bottom, subtitle_top=subtitle_top, title=html.escape(title), subtitle=html.escape(subtitle),
        variables=html.escape(json.dumps(variables, ensure_ascii=False)),
    ))
    return {"path": str(page), "project": str(page.parent), "width": w, "height": h, "fps": fps,
            "duration": duration, "variables": [v["id"] for v in variables],
            "next": f"videoforge check {_quoted(page.parent)} --json"}


def _finding(section: str, raw: dict, project: Path) -> dict:
    out = {"section": section, "severity": raw["severity"], "code": raw.get("code"), "message": raw.get("message")}
    if raw.get("selector"):
        out["selector"] = raw["selector"]
    if section != "lint" and isinstance(raw.get("time"), (int, float)):
        out["time"] = raw["time"]  # lint reads the file: its time is always 0
    if raw.get("fixHint"):
        out["fix"] = raw["fixHint"]
    if raw.get("suggestedColor"):
        out["suggested_color"] = raw["suggestedColor"]
    name = str(raw.get("sourceFile") or "index.html")
    if os.path.isabs(name):
        with contextlib.suppress(ValueError):  # another drive: keep it absolute
            name = os.path.relpath(name, project)
    if name != "index.html":
        out["file"] = name.replace("\\", "/")
    return out


def check(project: Path, *, strict: bool = False, at: str | None = None) -> dict:
    """HyperFrames' lint, runtime, layout, contrast and craft checks as one short verdict."""
    args = ["check", "--json", *(["--strict"] if strict else []), *(["--at", _times(at)] if at is not None else [])]
    proc, doc, version = _run(args, _project(project), 900)
    if not doc or not isinstance(doc.get("lint"), dict):
        raise _failure("check", proc, doc)
    parts = {name: doc[name] for name in SECTIONS if isinstance(doc.get(name), dict)}
    findings = [_finding(name, f, project) for name, part in parts.items() for f in part.get("findings") or []
                if f.get("severity") in _SEVERITY]
    findings.sort(key=lambda f: _SEVERITY[f["severity"]])
    warnings = sum(int(p.get("warningCount") or 0) for p in parts.values())
    samples = (doc.get("layout") or {}).get("samples") or []
    # HyperFrames' own --strict still passes some warnings (text outside a safe area); here it means all of them
    ok = doc.get("ok") is True and proc.returncode == 0 and not (strict and warnings)
    result = {"source": str(project), "ok": ok, "status": "PASS" if ok else "FAIL", "strict": strict,
              "errors": sum(int(p.get("errorCount") or 0) for p in parts.values()),
              "warnings": warnings,
              "findings": findings[:MAX_FINDINGS], "sampled_at": samples, "provider": "hyperframes",
              "version": version}
    if len(findings) > MAX_FINDINGS:
        result["findings_omitted"] = len(findings) - MAX_FINDINGS
    if doc.get("browserSkipped") or not samples:
        result["note"] = "no frame was looked at: fix the errors, then check again"
    same = (" --strict" if strict else "") + (f" --at {at.replace(' ', '')}" if at else "")
    result["next"] = (f"videoforge snapshot {_quoted(project)} OUTDIR --json" if ok
                      else f"videoforge check {_quoted(project)}{same} --json")
    return result


def snapshot(project: Path, outdir: Path, *, frames: int = 6, at: str | None = None) -> dict:
    """Stills of a composition plus one labelled sheet, without rendering it.

    HyperFrames deletes older stills from the folder it writes to, so it gets a folder of its own
    and only the new files move into OUTDIR, replacing stills of the same name and nothing else.
    """
    if not 1 <= frames <= 64:
        raise UsageError(f"frames must be 1 to 64, not {frames}")
    if outdir.exists() and not outdir.is_dir():
        raise UsageError(f"{outdir} is a file; snapshot writes into a folder")
    pick = ["--at", _times(at), "--no-end"] if at is not None else ["--frames", str(frames)]
    out_abs = Path(os.path.abspath(outdir))
    _project(project)
    media.make_folder(out_abs)
    with tempfile.TemporaryDirectory(prefix="videoforge-snap-") as tmp:
        proc, doc, version = _run(["snapshot", "--json", "--output", tmp, *pick], project, 900)
        shots = (doc or {}).get("frames") or []
        if proc.returncode != 0 or not shots:
            raise _failure("snapshot", proc, doc)

        def keep(path: str) -> str:
            return str(shutil.move(path, out_abs / Path(path).name))

        stills = [{"time": s.get("time"), "path": keep(s["path"])} for s in shots]
        sheets = [keep(p) for p in doc.get("contactSheets") or []]
    return {"source": str(project), "outdir": str(out_abs), "sheets": sheets, "frames": stills,
            "provider": "hyperframes", "version": version,
            "next": f"videoforge render {_quoted(project)} OUT.mp4 --json"}


def _variables(text: str) -> dict:
    """Template values from inline JSON or a JSON file; one object either way."""
    if text.lstrip().startswith("{"):
        raw = text
    else:
        if not text.strip():
            raise UsageError("--variables is empty; give a JSON file or an inline JSON object")
        media._require_input(Path(text))
        data = Path(text).read_bytes()
        # Windows PowerShell's Out-File and > write UTF-16
        encoding = "utf-16" if data[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig"
        try:
            raw = data.decode(encoding)
        except UnicodeDecodeError:
            raise UsageError(f"{text} is not UTF-8 or UTF-16 text; save it as UTF-8") from None

    def refuse(name: str):
        raise ValueError(f"{name} is not JSON")

    try:
        values = json.loads(raw, parse_constant=refuse)
    except ValueError as exc:
        raise UsageError(f"--variables is not valid JSON: {exc}") from None
    if not isinstance(values, dict):
        raise UsageError('--variables takes one JSON object, e.g. {"title": "Hello"}')
    return values


def _used_by_page(project: Path, out_abs: Path) -> bool:
    """True when the output would replace a file the composition itself is made of."""
    if not (out_abs.is_file() and out_abs.is_relative_to(os.path.abspath(project))):
        return False
    for page in (p for pattern in ("*.html", "*.css", "*.js", "*.json") for p in project.rglob(pattern)):
        if not {"node_modules", ".hyperframes"} & set(page.relative_to(project).parts):
            with contextlib.suppress(OSError):
                if out_abs.name in unquote(page.read_text(encoding="utf-8", errors="replace")):
                    return True
    return False


def render(project: Path, out: Path, quality: str = "standard", *, fps: str | None = None,
           variables: str | None = None, start: float | None = None, end: float | None = None,
           allow_missing: bool = False) -> dict:
    """Render a composition project to MP4, or to MOV/WebM with transparency.

    The project's folder is the working directory, so relative assets resolve as their author wrote
    them. HyperFrames by itself finishes with exit 0 when an image, video or font did not load; here
    that is a failure unless `allow_missing`.
    """
    suffix = out.suffix.lower()
    if suffix not in FORMATS:
        raise UsageError(f"render output must end in {', '.join(FORMATS)}, not {out.name!r}")
    if quality not in QUALITIES:
        raise UsageError(f"quality must be draft, standard or high, not {quality!r}")
    if start is not None and end is not None and end <= start:
        raise UsageError(f"--end ({end:g}) must be after --start ({start:g})")
    args = ["render", "--json", "--format", FORMATS[suffix], "--quality", quality,
            "--best-effort" if allow_missing else "--no-best-effort"]
    if fps is not None:
        args += ["--fps", _fps(fps)]
    for flag, value in (("--start", start), ("--end", end)):
        if value is not None:
            args += [flag, str(value)]
    _project(project)
    values = _variables(variables) if variables is not None else None
    if _used_by_page(project, Path(os.path.abspath(out))):
        raise UsageError(f"{out} is a file this composition uses; choose another output (it would be destroyed)")
    out_abs = media.output_path(out)
    with tempfile.TemporaryDirectory(prefix="videoforge-vars-") as tmp, media._atomic(out_abs) as part:
        if values is not None:  # a file: no argument-length limit, no quoting
            file = Path(tmp) / "variables.json"
            file.write_text(json.dumps(values), encoding="utf-8")
            args += ["--variables-file", str(file), "--strict-variables"]
        proc, doc, version = _run([*args, "--output", str(part)], project, 12 * 3600)
        if proc.returncode != 0:
            exc = _failure("render", proc, doc)
            if "media_load_failed" in str(exc):
                exc.hint = "a file the page names did not load; check names it, --allow-missing renders without it"
                exc.next_cmd = f"videoforge check {_quoted(project)} --json"
            elif "Variable validation" in str(exc):
                exc.hint = ("each name needs a declaration of the same type in index.html: "
                            "data-composition-variables on <html> (compose writes an example)")
            raise exc
    result = {"source": str(project), "path": str(out_abs), "provider": "hyperframes", "version": version,
              "quality": quality, "transparency": suffix != ".mp4", "bytes": out_abs.stat().st_size}
    if values is not None:
        result["variables"] = values
    meta = media.info(providers.ffmpeg_tools()[0], out_abs)
    result.update({k: meta[k] for k in ("width", "height", "fps", "duration", "codec", "pix_fmt")})
    result["next"] = f"videoforge inspect {_quoted(out_abs)} --sheet SHEET.png --json"
    return result
