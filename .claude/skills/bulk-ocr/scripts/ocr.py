#!/usr/bin/env python3
r"""Распознаёт PDF или папку с изображениями через Tesseract и дописывает текст в файл —
версия ocr.swift для Windows и Linux (работает и на macOS).

Формат вывода тот же, что у ocr.swift: каждый кадр начинается строкой "=== frame N"
(для папки — "=== frame N  имя_файла"). Кадр пишется в файл целиком сразу после распознавания,
поэтому обрыв теряет не больше одного кадра.

  python ocr.py <файл.pdf|папка> <выход.txt> [--from N] [--to N] [--lang rus,deu] [--size 2000] [--force-ocr] [--psm 3]
  python ocr.py --count <файл.pdf|папка>
  python ocr.py <файл.pdf> --render <кадр.png> --from N [--size 3000]   — кадр N картинкой, чтобы проверить находку глазами

Если у страницы PDF есть текстовый слой (от 100 знаков), берётся он, без распознавания:
так быстрее и точнее. --force-ocr распознаёт всё заново.

--lang: коды Tesseract (rus, bel, ukr, deu, pol, eng) или коды macOS Vision (ru-RU, de-DE),
через запятую или плюс; по умолчанию deu, как de-DE у ocr.swift. Белорусский (bel) у Tesseract есть.
Нужны Pillow, PyMuPDF (pip install Pillow PyMuPDF) и программа Tesseract с нужными языками.
Tesseract ищется в переменной TESSERACT, в PATH, на Windows ещё в C:\Program Files\Tesseract-OCR.
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

try:
    from PIL import Image, ImageOps
except ImportError:
    sys.exit("Нужен Pillow: pip install Pillow PyMuPDF")

Image.MAX_IMAGE_PIXELS = None
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".heic", ".bmp", ".gif"}
VISION_TO_TESS = {"ru": "rus", "de": "deu", "uk": "ukr", "be": "bel", "pl": "pol", "en": "eng",
                  "fr": "fra", "lt": "lit", "lv": "lav", "he": "heb", "yi": "yid", "cs": "ces"}
# На Windows консольная программа, запущенная из фонового процесса, открыла бы окно на каждый кадр.
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def tess_langs(arg):
    out = []
    for code in re.split(r"[,+]", arg):
        code = code.strip()
        if not code:
            continue
        base = code.split("-")[0].split("_")[0].lower()
        out.append(VISION_TO_TESS.get(base, code) if len(base) == 2 else code)
    return "+".join(dict.fromkeys(out))


def find_tesseract():
    env = os.environ.get("TESSERACT")
    if env and Path(env).exists():
        return env
    found = shutil.which("tesseract")
    if found:
        return found
    if os.name == "nt":
        for base in (os.environ.get("ProgramFiles", r"C:\Program Files"),
                     os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"),
                     os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs")):
            exe = Path(base) / "Tesseract-OCR" / "tesseract.exe"
            if exe.exists():
                return str(exe)
    return None


def check_tesseract(exe, langs):
    if not exe:
        sys.exit("Не найден Tesseract. Windows: установщик https://github.com/UB-Mannheim/tesseract/wiki "
                 "(отметьте нужные языки); Linux: sudo apt install tesseract-ocr tesseract-ocr-rus "
                 "tesseract-ocr-deu; macOS: brew install tesseract tesseract-lang. "
                 "Или укажите путь в переменной TESSERACT.")
    r = subprocess.run([exe, "--list-langs"], capture_output=True, text=True, creationflags=NO_WINDOW)
    have = set((r.stdout + r.stderr).split())
    missing = [l for l in langs.split("+") if l not in have]
    if missing:
        sys.exit(f"У Tesseract нет языков: {', '.join(missing)}. Поставьте их (Windows — установщиком, "
                 "Linux — пакеты tesseract-ocr-<код>, macOS — brew install tesseract-lang) или положите "
                 "<код>.traineddata из https://github.com/tesseract-ocr/tessdata в папку tessdata.")


def natural_key(name):
    return [int(p) if p.isdigit() else p.casefold() for p in re.split(r"(\d+)", name)]


def render(page, size):
    import fitz
    scale = size / max(page.rect.width, page.rect.height)
    pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), colorspace=fitz.csGRAY, alpha=False)
    return Image.frombytes("L", (pix.width, pix.height), pix.samples)


def load_image(path):
    if path.suffix.lower() in (".heic", ".heif"):
        from pillow_heif import register_heif_opener
        register_heif_opener()
    with Image.open(path) as im:
        return ImageOps.exif_transpose(im).convert("L")


def recognize(exe, img, langs, psm, tmpdir):
    src = os.path.join(tmpdir, "frame.png")
    img.save(src)
    r = subprocess.run([exe, src, "stdout", "-l", langs, "--psm", str(psm)],
                       capture_output=True, creationflags=NO_WINDOW)
    if r.returncode != 0:
        print(r.stderr.decode("utf-8", "replace").strip(), file=sys.stderr)
    text = r.stdout.decode("utf-8", "replace").replace("\f", "")
    return "\n".join(line.rstrip() for line in text.splitlines() if line.strip())


def keep_awake():
    """Windows: не давать компьютеру уснуть, пока идёт распознавание (как caffeinate на Mac)."""
    if os.name == "nt":
        import ctypes
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001)  # ES_CONTINUOUS | ES_SYSTEM_REQUIRED


def main():
    ap = argparse.ArgumentParser(description="Распознавание PDF или папки сканов через Tesseract")
    ap.add_argument("input")
    ap.add_argument("output", nargs="?")
    ap.add_argument("--count", action="store_true")
    ap.add_argument("--render")
    ap.add_argument("--force-ocr", action="store_true")
    ap.add_argument("--from", dest="start", type=int, default=1)
    ap.add_argument("--to", type=int)
    ap.add_argument("--lang", default="deu")
    ap.add_argument("--size", type=float, default=2000)
    ap.add_argument("--psm", type=int, default=3, help="режим разметки страницы Tesseract (3 — авто, 4 — колонка, 6 — один блок)")
    a = ap.parse_args()

    src = Path(a.input)
    pdf, images = None, []
    if src.is_dir():
        images = sorted((p.name for p in src.iterdir() if p.suffix.lower() in IMAGE_EXT), key=natural_key)
    elif src.suffix.lower() == ".pdf":
        try:
            import fitz  # PyMuPDF
        except ImportError:
            sys.exit("Для PDF нужен PyMuPDF: pip install PyMuPDF")
        pdf = fitz.open(src)
    elif src.exists():
        images = [src.name]
    else:
        sys.exit(f"нет входного файла: {src}")
    total = pdf.page_count if pdf is not None else len(images)

    if a.count:
        print(total)
        return
    if a.render:
        if pdf is None or not 1 <= a.start <= total:
            sys.exit(1)
        render(pdf[a.start - 1], a.size).save(a.render)
        return
    if not a.output:
        sys.exit("нет выходного файла")

    langs = tess_langs(a.lang)
    exe = find_tesseract()
    checked = []

    def ocr(img, tmp):
        if not checked:  # Tesseract проверяется при первом кадре без текстового слоя
            check_tesseract(exe, langs)
            checked.append(True)
        return recognize(exe, img, langs, a.psm, tmp)

    keep_awake()

    last = min(a.to or total, total)
    with open(a.output, "a", encoding="utf-8", newline="\n") as out, tempfile.TemporaryDirectory() as tmp:
        for n in range(a.start, last + 1):
            header = f"=== frame {n}"
            text = ""
            try:
                if pdf is not None:
                    page = pdf[n - 1]
                    layer = page.get_text()
                    if not a.force_ocr and len(layer.strip()) >= 100:
                        text = layer.rstrip("\n")
                    else:
                        text = ocr(render(page, a.size), tmp)
                else:
                    name = images[n - 1]
                    header += f"  {name}"
                    path = src / name if src.is_dir() else src
                    text = ocr(load_image(path), tmp)
            except Exception as e:  # кадр, который не открылся, пишется пустым, как у ocr.swift
                print(f"кадр {n}: {e}", file=sys.stderr)
            out.write(header + "\n" + text + "\n")
            out.flush()


if __name__ == "__main__":
    main()
