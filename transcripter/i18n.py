"""Tiny message catalog: English by default, Russian on Russian systems.

Override with the environment variable TRANSCRIPTER_LANG=en|ru.
"""
from __future__ import annotations

import locale
import os
import sys

EN = {
    "desc": "Transcribe audio and video from the terminal with the Buzz engine (faster-whisper). "
            "Accepts files, folders, globs and links (YouTube, TikTok, etc. via yt-dlp).",
    "epilog": """examples:
  transcripter video.mp4                     -> video.txt next to the file
  transcripter video.mp4 -f srt,txt          -> subtitles and text
  transcripter video.mp4 -d                  -> save the result to the Desktop
  transcripter D:/recordings -r -f all       -> whole folder with subfolders, all formats
  transcripter "https://www.tiktok.com/..."  -> download and transcribe (saved to the Desktop)
  transcripter lecture.mp3 -l de --translate -> translate the speech into English
""",
    "h_inputs": "files, folders, globs (*.mp4) or links",
    "h_model": "model: turbo (default), large-v3, medium, small, base, tiny, a Hugging Face repo or a local folder",
    "h_lang": "spoken language (en, ru, uk, pl...); detected automatically by default",
    "h_format": "comma-separated formats: txt, srt, vtt, json or all (default: txt)",
    "h_out": "output folder (default: next to the source file)",
    "h_desktop": "save to the Desktop",
    "h_recursive": "descend into subfolders",
    "h_plain": "plain text only in txt, without the timestamped block",
    "h_translate": "translate the speech into English",
    "h_prompt": "hint for the model: names, terms, punctuation style",
    "h_words": "word-level timestamps (written to json)",
    "h_beam": "beam size (default 5; 1 is faster)",
    "h_no_vad": "do not cut silence (use if quiet parts get lost)",
    "h_device": "where to run: auto (GPU if available), cuda or cpu",
    "h_gpu": "GPU index (0, 1...)",
    "h_compute": "compute_type: float16, int8_float16, int8...",
    "h_force": "overwrite results that already exist",
    "h_open": "open the finished txt when done",
    "h_quiet": "do not print the text while transcribing",
    "h_stdout": "print the final text to stdout (for pipes)",
    "no_ffmpeg": "! ffmpeg not found in PATH",
    "bad_format": "! unknown format: {bad} (available: {ok}, all)",
    "nothing": "! nothing to transcribe",
    "not_found": "! not found: {item}",
    "ffmpeg_failed": "ffmpeg could not read the file: {err}",
    "no_audio": "the file has no audio track",
    "need_ytdlp": "links need yt-dlp (pip install yt-dlp)",
    "ytdlp_error": "error",
    "loading": "» model {repo} on {where} ({compute})",
    "gpu_failed": "! GPU did not start ({err}), falling back to CPU",
    "gpu_error": "! GPU error ({err}), retrying on CPU",
    "detected": "» language: {lang} ({prob:.0%}), duration {dur}",
    "skip": "  already done, skipping (--force to redo): {path}",
    "done_one": "✓ {dur} in {took:.1f} s (x{speed:.0f}) -> {paths}",
    "interrupted": "\n! interrupted",
    "done_all": "\ndone: {ok} of {total}",
    "timestamps": "---- With timestamps ----",
}

RU = {
    "desc": "Транскрипция аудио и видео из терминала на движке Buzz (faster-whisper). "
            "Принимает файлы, папки, маски и ссылки (YouTube, TikTok и т.д. через yt-dlp).",
    "epilog": """примеры:
  transcripter video.mp4                     -> video.txt рядом с файлом
  transcripter video.mp4 -f srt,txt          -> субтитры и текст
  transcripter video.mp4 -d                  -> результат на рабочий стол
  transcripter D:/записи -r -f all           -> вся папка с подпапками, все форматы
  transcripter "https://www.tiktok.com/..."  -> скачать и расшифровать (сохранит на рабочий стол)
  transcripter lecture.mp3 -l en --translate -> перевод на английский
""",
    "h_inputs": "файлы, папки, маски (*.mp4) или ссылки",
    "h_model": "модель: turbo (по умолчанию), large-v3, medium, small, base, tiny, репозиторий Hugging Face или папка",
    "h_lang": "язык речи (ru, uk, en, pl...); по умолчанию определяется сам",
    "h_format": "форматы через запятую: txt, srt, vtt, json или all (по умолчанию txt)",
    "h_out": "папка для результатов (по умолчанию рядом с исходником)",
    "h_desktop": "сохранить на рабочий стол",
    "h_recursive": "заходить в подпапки",
    "h_plain": "в txt только сплошной текст, без блока с таймкодами",
    "h_translate": "перевести речь на английский",
    "h_prompt": "подсказка модели: имена, термины, стиль пунктуации",
    "h_words": "таймкоды по словам (попадут в json)",
    "h_beam": "beam size (по умолчанию 5; 1 быстрее)",
    "h_no_vad": "не вырезать тишину (если теряются тихие куски)",
    "h_device": "где считать: auto (видеокарта, если есть), cuda или cpu",
    "h_gpu": "номер видеокарты (0, 1...)",
    "h_compute": "compute_type: float16, int8_float16, int8...",
    "h_force": "перезаписывать уже готовые результаты",
    "h_open": "открыть готовый txt после окончания",
    "h_quiet": "не печатать текст по ходу",
    "h_stdout": "напечатать итоговый текст в stdout (для конвейеров)",
    "no_ffmpeg": "! не найден ffmpeg в PATH",
    "bad_format": "! неизвестный формат: {bad} (есть: {ok}, all)",
    "nothing": "! нечего расшифровывать",
    "not_found": "! не найдено: {item}",
    "ffmpeg_failed": "ffmpeg не смог прочитать файл: {err}",
    "no_audio": "в файле нет звуковой дорожки",
    "need_ytdlp": "для ссылок нужен yt-dlp (pip install yt-dlp)",
    "ytdlp_error": "ошибка",
    "loading": "» модель {repo} на {where} ({compute})",
    "gpu_failed": "! GPU не завёлся ({err}), перехожу на CPU",
    "gpu_error": "! ошибка GPU ({err}), повторяю на CPU",
    "detected": "» язык: {lang} ({prob:.0%}), длительность {dur}",
    "skip": "  уже готово, пропускаю (--force чтобы переделать): {path}",
    "done_one": "✓ {dur} за {took:.1f} с (x{speed:.0f}) -> {paths}",
    "interrupted": "\n! прервано",
    "done_all": "\nготово: {ok} из {total}",
    "timestamps": "---- С таймкодами ----",
}


def _detect() -> str:
    env = os.environ.get("TRANSCRIPTER_LANG", "").lower()
    if env in ("en", "ru"):
        return env
    if sys.platform == "win32":
        try:
            import ctypes
            if ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF == 0x19:
                return "ru"
        except Exception:
            pass
    for value in (os.environ.get("LC_ALL"), os.environ.get("LANG"), (locale.getlocale()[0] or "")):
        if value and value.lower().startswith(("ru", "russian")):
            return "ru"
    return "en"


_TABLE = RU if _detect() == "ru" else EN


def t(key: str, **kw) -> str:
    msg = _TABLE.get(key, EN[key])
    return msg.format(**kw) if kw else msg
