"""transcripter: transcribe audio/video from the terminal with the Buzz engine (faster-whisper).

Models are taken from the Buzz model cache when it exists, so anything already
downloaded in Buzz works right away and offline.
"""
from __future__ import annotations

import argparse
import ctypes
import glob
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from .i18n import t

SAMPLE_RATE = 16000

MEDIA_EXT = {
    ".mp4", ".mkv", ".mov", ".avi", ".webm", ".flv", ".wmv", ".m4v", ".ts", ".mpg", ".mpeg",
    ".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg", ".opus", ".wma", ".amr", ".aiff",
}

MODEL_ALIASES = {
    "turbo": "mobiuslabsgmbh/faster-whisper-large-v3-turbo",
    "large-v3-turbo": "mobiuslabsgmbh/faster-whisper-large-v3-turbo",
    "large": "Systran/faster-whisper-large-v3",
    "large-v3": "Systran/faster-whisper-large-v3",
    "large-v2": "Systran/faster-whisper-large-v2",
}
FORMATS = ("txt", "srt", "vtt", "json")


def buzz_cache_dir() -> str | None:
    """Model cache of the Buzz desktop app, if it is installed."""
    candidates = []
    if os.environ.get("LOCALAPPDATA"):
        candidates.append(Path(os.environ["LOCALAPPDATA"]) / "Buzz" / "Buzz" / "Cache" / "models")
    candidates += [
        Path.home() / "Library" / "Caches" / "Buzz" / "models",
        Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "Buzz" / "models",
    ]
    for p in candidates:
        if p.is_dir():
            return str(p)
    return None


def setup_cuda_libs() -> None:
    """Make the CUDA libraries from the nvidia-* pip packages visible to ctranslate2."""
    spec = importlib.util.find_spec("nvidia")
    if not spec or not spec.submodule_search_locations:
        return
    for base in spec.submodule_search_locations:
        if sys.platform == "win32":
            for d in glob.glob(os.path.join(base, "*", "bin")):
                try:
                    os.add_dll_directory(d)
                except OSError:
                    pass
                os.environ["PATH"] = d + os.pathsep + os.environ.get("PATH", "")
        else:
            # On Linux LD_LIBRARY_PATH is read at process start, so preload the libraries instead.
            for pattern in ("cublas/lib/libcublasLt.so.*", "cublas/lib/libcublas.so.*", "cudnn/lib/libcudnn*.so.*"):
                for lib in sorted(glob.glob(os.path.join(base, pattern))):
                    try:
                        ctypes.CDLL(lib, mode=ctypes.RTLD_GLOBAL)
                    except OSError:
                        pass


def resolve_model(name: str) -> str:
    if os.path.isdir(name):
        return name
    if name in MODEL_ALIASES:
        return MODEL_ALIASES[name]
    if "/" in name:
        return name
    return f"Systran/faster-whisper-{name}"


def ts(sec: float, sep: str = ",") -> str:
    ms = int(round(sec * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}{sep}{ms:03d}"


def short_ts(sec: float) -> str:
    m, s = divmod(int(sec), 60)
    h, m = divmod(m, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


def decode_audio(path: str):
    """Decode any media file to 16 kHz mono float32 with ffmpeg (avoids PyAV version issues)."""
    import numpy as np

    cmd = ["ffmpeg", "-nostdin", "-loglevel", "error", "-i", path,
           "-vn", "-ac", "1", "-ar", str(SAMPLE_RATE), "-f", "s16le", "-"]
    res = subprocess.run(cmd, capture_output=True)
    if res.returncode != 0:
        raise RuntimeError(t("ffmpeg_failed", err=res.stderr.decode(errors="replace").strip()))
    if not res.stdout:
        raise RuntimeError(t("no_audio"))
    return np.frombuffer(res.stdout, dtype=np.int16).astype(np.float32) / 32768.0


def download_url(url: str, tmp: str) -> tuple[str, str]:
    """Download the audio of a link with yt-dlp. Returns (file path, title)."""
    ytdlp = shutil.which("yt-dlp")
    if not ytdlp:
        raise RuntimeError(t("need_ytdlp"))
    out_tpl = os.path.join(tmp, "%(id)s.%(ext)s")
    cmd = [ytdlp, "-f", "bestaudio/best", "--no-playlist", "--restrict-filenames",
           "-o", out_tpl, "--print", "after_move:%(filepath)s\t%(title)s", url]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if res.returncode != 0:
        err = res.stderr.strip().splitlines()[-1] if res.stderr.strip() else t("ytdlp_error")
        raise RuntimeError(f"yt-dlp: {err}")
    line = [ln for ln in res.stdout.strip().splitlines() if "\t" in ln][-1]
    path, title = line.split("\t", 1)
    return path, title


def safe_name(name: str) -> str:
    bad = '<>:"/\\|?*'
    name = "".join("_" if c in bad or ord(c) < 32 else c for c in name).strip(" .")
    return name[:150] or "transcript"


def collect_inputs(items: list[str], recursive: bool) -> list[str]:
    out: list[str] = []
    for it in items:
        if it.startswith(("http://", "https://")):
            out.append(it)
        elif os.path.isdir(it):
            pattern = "**/*" if recursive else "*"
            for p in sorted(Path(it).glob(pattern)):
                if p.is_file() and p.suffix.lower() in MEDIA_EXT:
                    out.append(str(p))
        elif os.path.isfile(it):
            out.append(it)
        else:
            matched = sorted(glob.glob(it, recursive=recursive))
            if matched:
                out.extend(m for m in matched if os.path.isfile(m))
            else:
                print(t("not_found", item=it), file=sys.stderr)
    return out


# ---------- writers ----------

def write_txt(path: Path, segs: list[dict], plain: bool) -> None:
    text = " ".join(s["text"] for s in segs).strip()
    with open(path, "w", encoding="utf-8") as f:
        f.write(text + "\n")
        if not plain:
            f.write("\n" + t("timestamps") + "\n")
            for s in segs:
                f.write(f"[{short_ts(s['start'])} - {short_ts(s['end'])}] {s['text']}\n")


def write_srt(path: Path, segs: list[dict]) -> None:
    with open(path, "w", encoding="utf-8") as f:
        for i, s in enumerate(segs, 1):
            f.write(f"{i}\n{ts(s['start'])} --> {ts(s['end'])}\n{s['text']}\n\n")


def write_vtt(path: Path, segs: list[dict]) -> None:
    with open(path, "w", encoding="utf-8") as f:
        f.write("WEBVTT\n\n")
        for s in segs:
            f.write(f"{ts(s['start'], '.')} --> {ts(s['end'], '.')}\n{s['text']}\n\n")


def write_json(path: Path, segs: list[dict], meta: dict) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump({**meta, "text": " ".join(s["text"] for s in segs).strip(), "segments": segs},
                  f, ensure_ascii=False, indent=2)


# ---------- engine ----------

class Engine:
    def __init__(self, args: argparse.Namespace):
        self.args = args
        self.model = None
        self.device = None

    def load(self, device: str) -> None:
        from faster_whisper import WhisperModel

        repo = resolve_model(self.args.model)
        compute = self.args.compute or ("float16" if device == "cuda" else "int8")
        kw = {"device": device, "compute_type": compute}
        if device == "cuda":
            kw["device_index"] = self.args.gpu
        cache = buzz_cache_dir()
        if cache and not os.path.isdir(repo):
            kw["download_root"] = cache
        if not self.args.quiet:
            where = f"GPU {self.args.gpu}" if device == "cuda" else "CPU"
            print(t("loading", repo=repo, where=where, compute=compute), file=sys.stderr)
        self.model = WhisperModel(repo, **kw)
        self.device = device

    def ensure(self) -> None:
        if self.model is not None:
            return
        dev = self.args.device
        if dev == "auto":
            try:
                import ctranslate2
                dev = "cuda" if ctranslate2.get_cuda_device_count() > 0 else "cpu"
            except Exception:
                dev = "cpu"
        try:
            self.load(dev)
        except Exception as e:
            if dev != "cuda" or self.args.device == "cuda":
                raise
            print(t("gpu_failed", err=e), file=sys.stderr)
            self.load("cpu")

    def transcribe(self, audio, duration: float):
        self.ensure()
        try:
            return self._run(audio, duration)
        except RuntimeError as e:
            msg = str(e).lower()
            if self.device == "cuda" and self.args.device == "auto" and any(
                    k in msg for k in ("cublas", "cudnn", "cuda", "out of memory")):
                print(t("gpu_error", err=e), file=sys.stderr)
                self.model = None
                self.load("cpu")
                return self._run(audio, duration)
            raise

    def _run(self, audio, duration: float):
        a = self.args
        segments, info = self.model.transcribe(
            audio,
            language=a.lang,
            task="translate" if a.translate else "transcribe",
            beam_size=a.beam,
            vad_filter=not a.no_vad,
            initial_prompt=a.prompt,
            word_timestamps=a.words,
        )
        if not a.quiet:
            print(t("detected", lang=info.language, prob=info.language_probability, dur=short_ts(duration)),
                  file=sys.stderr)
        out = []
        for s in segments:
            item = {"start": round(s.start, 3), "end": round(s.end, 3), "text": s.text.strip()}
            if a.words and s.words:
                item["words"] = [{"start": round(w.start, 3), "end": round(w.end, 3), "word": w.word}
                                 for w in s.words]
            out.append(item)
            if not a.quiet:
                pct = min(100, int(s.end / duration * 100)) if duration else 0
                print(f"  [{pct:3d}%] [{short_ts(s.start)}] {item['text']}", file=sys.stderr)
        return out, info


# ---------- main ----------

def parse_args(argv=None) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="transcripter", description=t("desc"), epilog=t("epilog"),
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("inputs", nargs="+", help=t("h_inputs"))
    p.add_argument("-m", "--model", default="turbo", help=t("h_model"))
    p.add_argument("-l", "--lang", default=None, help=t("h_lang"))
    p.add_argument("-f", "--format", default="txt", help=t("h_format"))
    p.add_argument("-o", "--out", default=None, help=t("h_out"))
    p.add_argument("-d", "--desktop", action="store_true", help=t("h_desktop"))
    p.add_argument("-r", "--recursive", action="store_true", help=t("h_recursive"))
    p.add_argument("--plain", action="store_true", help=t("h_plain"))
    p.add_argument("--translate", action="store_true", help=t("h_translate"))
    p.add_argument("--prompt", default=None, help=t("h_prompt"))
    p.add_argument("--words", action="store_true", help=t("h_words"))
    p.add_argument("--beam", type=int, default=5, help=t("h_beam"))
    p.add_argument("--no-vad", action="store_true", help=t("h_no_vad"))
    p.add_argument("--device", choices=("auto", "cuda", "cpu"), default="auto", help=t("h_device"))
    p.add_argument("--gpu", type=int, default=0, help=t("h_gpu"))
    p.add_argument("--compute", default=None, help=t("h_compute"))
    p.add_argument("--force", action="store_true", help=t("h_force"))
    p.add_argument("--open", action="store_true", help=t("h_open"))
    p.add_argument("-q", "--quiet", action="store_true", help=t("h_quiet"))
    p.add_argument("--stdout", action="store_true", help=t("h_stdout"))
    p.add_argument("-V", "--version", action="version", version=f"%(prog)s {__import__('transcripter').__version__}")
    return p.parse_args(argv)


def desktop_dir() -> Path:
    candidates = [Path(os.environ.get("USERPROFILE", str(Path.home()))) / "Desktop"]
    if os.environ.get("OneDrive"):
        candidates.append(Path(os.environ["OneDrive"]) / "Desktop")
    candidates.append(Path.home() / "Desktop")
    for cand in candidates:
        if cand.is_dir():
            return cand
    return Path.home()


def open_file(path: Path) -> None:
    if sys.platform == "win32":
        os.startfile(str(path))
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(path)])
    elif shutil.which("xdg-open"):
        subprocess.Popen(["xdg-open", str(path)])


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except Exception:
            pass
    args = parse_args(argv)

    if not shutil.which("ffmpeg"):
        print(t("no_ffmpeg"), file=sys.stderr)
        return 2

    fmts = list(FORMATS) if args.format.strip().lower() == "all" else \
        [f.strip().lower() for f in args.format.split(",") if f.strip()]
    bad = [f for f in fmts if f not in FORMATS]
    if bad:
        print(t("bad_format", bad=", ".join(bad), ok=", ".join(FORMATS)), file=sys.stderr)
        return 2

    inputs = collect_inputs(args.inputs, args.recursive)
    if not inputs:
        print(t("nothing"), file=sys.stderr)
        return 1

    setup_cuda_libs()
    engine = Engine(args)
    fixed_out = desktop_dir() if args.desktop else (Path(args.out) if args.out else None)
    if fixed_out:
        fixed_out.mkdir(parents=True, exist_ok=True)

    failed = 0
    done_txt: list[Path] = []
    for n, item in enumerate(inputs, 1):
        is_url = item.startswith(("http://", "https://"))
        tmp = tempfile.mkdtemp(prefix="transcripter_") if is_url else None
        try:
            if not args.quiet:
                print(f"\n[{n}/{len(inputs)}] {item}", file=sys.stderr)
            if is_url:
                src, title = download_url(item, tmp)
                stem = safe_name(title)
                out_dir = fixed_out or desktop_dir()
            else:
                src, stem = item, Path(item).stem
                out_dir = fixed_out or Path(item).resolve().parent

            targets = {f: out_dir / f"{stem}.{f}" for f in fmts}
            if not args.force and all(p.exists() for p in targets.values()):
                print(t("skip", path=targets[fmts[0]]), file=sys.stderr)
                continue

            t0 = time.time()
            audio = decode_audio(src)
            duration = len(audio) / SAMPLE_RATE
            segs, info = engine.transcribe(audio, duration)
            took = time.time() - t0

            meta = {"source": item, "language": info.language, "duration": round(duration, 2),
                    "model": resolve_model(args.model)}
            for f, path in targets.items():
                if f == "txt":
                    write_txt(path, segs, args.plain)
                    done_txt.append(path)
                elif f == "srt":
                    write_srt(path, segs)
                elif f == "vtt":
                    write_vtt(path, segs)
                elif f == "json":
                    write_json(path, segs, meta)
            speed = duration / took if took else 0
            print(t("done_one", dur=short_ts(duration), took=took, speed=speed,
                    paths=", ".join(str(p) for p in targets.values())), file=sys.stderr)
            if args.stdout:
                print(" ".join(s["text"] for s in segs).strip())
        except KeyboardInterrupt:
            print(t("interrupted"), file=sys.stderr)
            return 130
        except Exception as e:
            failed += 1
            print(f"✗ {item}: {e}", file=sys.stderr)
        finally:
            if tmp:
                shutil.rmtree(tmp, ignore_errors=True)

    if args.open and done_txt:
        open_file(done_txt[-1])
    if len(inputs) > 1:
        print(t("done_all", ok=len(inputs) - failed, total=len(inputs)), file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
