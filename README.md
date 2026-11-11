# transcripter-cli-terminal-version

Transcribe audio and video straight from the terminal, without waiting for a GUI to start.

`transcripter` uses the same engine as the [Buzz](https://github.com/chidiwilliams/buzz)
desktop app ([faster-whisper](https://github.com/SYSTRAN/faster-whisper), Whisper large-v3-turbo
by default) and **reuses the models Buzz has already downloaded**, so if you have Buzz, it works
instantly and offline. No Buzz? Models are downloaded from Hugging Face on first run.

```
$ transcripter interview.mp4
» model mobiuslabsgmbh/faster-whisper-large-v3-turbo on GPU 0 (float16)
» language: en (99%), duration 01:34
  [ 12%] [00:00] So today we're going to talk about...
  ...
✓ 01:34 in 5.5 s (x17) -> interview.txt
```

On an RTX 3060 a 1.5-minute clip takes about 5 seconds.

## Features

- Files, whole folders (`-r` for subfolders), globs and **links** (YouTube, TikTok and everything else
  [yt-dlp](https://github.com/yt-dlp/yt-dlp) supports)
- Output formats: `txt` (plain text plus a timestamped block), `srt`, `vtt`, `json` (with optional word timestamps)
- Live progress: the text is printed as it is recognized
- GPU (CUDA) with automatic CPU fallback, choice of GPU on multi-GPU machines
- Language auto-detection, translation to English, custom prompt for names and terms
- Already transcribed files are skipped, so re-running on a folder is cheap
- Windows drag-and-drop: drop files onto a desktop shortcut, get the transcript opened in Notepad
- Interface in English, or in Russian on Russian systems (`TRANSCRIPTER_LANG=en|ru` to override)

## Install

Requirements: Python 3.10+, [ffmpeg](https://ffmpeg.org/download.html) in PATH, and
[uv](https://docs.astral.sh/uv/) (or pipx). For links you also need `yt-dlp`.

```bash
git clone https://github.com/volobado/transcripter-cli-terminal-version
cd transcripter-cli-terminal-version
uv tool install .
```

This puts the `transcripter` command on your PATH. On Windows and Linux the CUDA libraries
(cuBLAS, cuDNN 9) are installed as pip packages, you only need an NVIDIA driver.

### Drag-and-drop shortcut (Windows)

```powershell
powershell -ExecutionPolicy Bypass -File install-shortcut.ps1
```

Creates a **Transcripter** shortcut on the Desktop. Drop one or more audio/video files onto it:
the `.txt` appears next to each file and opens in Notepad. The window closes by itself on success
and stays open if something went wrong.

## Usage

```bash
transcripter video.mp4                      # video.txt next to the file
transcripter video.mp4 -d                   # save to the Desktop
transcripter video.mp4 -f srt,txt           # subtitles + text
transcripter D:/recordings -r -f all        # whole folder with subfolders, all formats
transcripter "https://www.tiktok.com/..."   # download and transcribe (saved to the Desktop)
transcripter lecture.mp3 -l de --translate  # translate German speech into English
transcripter a.mp4 --stdout -q > text.txt   # just the text, for pipes
```

| Option | Meaning |
|---|---|
| `-m, --model` | `turbo` (default), `large-v3`, `medium`, `small`, `base`, `tiny`, any faster-whisper repo on Hugging Face, or a local folder |
| `-l, --lang` | spoken language (`en`, `de`, `ru`...), auto-detected by default |
| `-f, --format` | `txt`, `srt`, `vtt`, `json`, comma-separated, or `all` |
| `-o, --out` / `-d, --desktop` | output folder / save to the Desktop (default: next to the source) |
| `-r, --recursive` | descend into subfolders |
| `--plain` | txt without the timestamped block |
| `--translate` | translate speech into English |
| `--prompt` | hint for the model: names, terms, punctuation style |
| `--words` | word-level timestamps (in json) |
| `--beam` | beam size, default 5 (1 is faster) |
| `--no-vad` | keep silence (use if quiet parts get lost) |
| `--device`, `--gpu`, `--compute` | `auto`/`cuda`/`cpu`, GPU index, compute type (`float16`, `int8`...) |
| `--force` | overwrite existing results |
| `--open` | open the finished txt |
| `-q, --quiet`, `--stdout` | no live text / print the result to stdout |

## Where models come from

If Buzz is installed, `transcripter` loads models from its cache:

- Windows: `%LOCALAPPDATA%\Buzz\Buzz\Cache\models`
- macOS: `~/Library/Caches/Buzz/models`
- Linux: `~/.cache/Buzz/models`

Otherwise the normal Hugging Face cache is used.

## Status

Developed and tested on Windows 11 with NVIDIA GPUs. Linux and macOS should work (CPU on macOS)
but have not been tested yet; reports are welcome.

This is an independent project, not affiliated with Buzz. Thanks to the Buzz and faster-whisper authors.

## License

MIT
