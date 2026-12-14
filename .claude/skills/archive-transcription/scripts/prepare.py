#!/usr/bin/env python3
"""Подготовка скана к чтению — версия prepare.swift для Windows и Linux (работает и на macOS).

Каждая страница → PNG в правильной ориентации, уменьшенный обзор и горизонтальные полосы с перекрытием.

Использование:
  python prepare.py <файл: pdf|tif|tiff|jpg|jpeg|png|heic> <папка> [--dpi 300] [--strips 8] [--contrast 1.3] [--preview 900]

На выходе для каждой страницы NN:
  page_NN.png             — полная страница (для crop)
  page_NN_preview.png     — обзор, длинная сторона --preview px (по умолчанию 900)
  page_NN_strip_KK.png    — полосы во всю ширину, ширина ≤ 1600 px, серые, с контрастом

Нужны Pillow и PyMuPDF: pip install Pillow PyMuPDF. HEIC (снимки iPhone) — ещё pillow-heif.
Контраст считается так же, как в macOS (CIColorControls в линейном свете), поэтому полосы
выходят такими же, как у prepare.swift.
"""
import argparse
import sys
from pathlib import Path

try:
    from PIL import Image, ImageOps, ImageSequence
except ImportError:
    sys.exit("Нужен Pillow: pip install Pillow PyMuPDF")

Image.MAX_IMAGE_PIXELS = None  # большой скан архива — не «бомба», а обычный TIFF

STRIP_WIDTH = 1600


def contrast_lut(c):
    """Таблица «серый → серый с контрастом» как у CIColorControls: контраст вокруг 0,5 в линейном свете."""
    table = []
    for v in range(256):
        x = v / 255
        x = x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4
        y = min(max((x - 0.5) * c + 0.5, 0.0), 1.0)
        y = 12.92 * y if y <= 0.0031308 else 1.055 * y ** (1 / 2.4) - 0.055
        table.append(round(255 * y))
    return table


def to_rgb(img):
    """Любой режим Pillow → RGB на белом фоне (16-битные TIFF и прозрачность тоже)."""
    if img.mode in ("I;16", "I;16B", "I;16L", "I"):
        img = img.convert("I").point(lambda v: v * (1 / 256)).convert("L")
    if img.mode in ("RGBA", "LA", "PA") or (img.mode == "P" and "transparency" in img.info):
        img = img.convert("RGBA")
        bg = Image.new("RGB", img.size, "white")
        bg.paste(img, mask=img.getchannel("A"))
        return bg
    return img.convert("RGB")


def open_pages(path, dpi):
    """(число страниц, генератор страниц). Страницы отдаются по одной, чтобы толстый PDF не занял всю память."""
    if path.suffix.lower() == ".pdf":
        try:
            import fitz  # PyMuPDF
        except ImportError:
            sys.exit("Для PDF нужен PyMuPDF: pip install PyMuPDF")
        doc = fitz.open(path)

        def pdf_pages():
            with doc:
                for page in doc:
                    # Поворот страницы PyMuPDF применяет сам; alpha=False — белый фон.
                    pix = page.get_pixmap(dpi=int(dpi), alpha=False, colorspace=fitz.csRGB)
                    yield Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
        return doc.page_count, pdf_pages()
    if path.suffix.lower() in (".heic", ".heif"):
        try:
            from pillow_heif import register_heif_opener
            register_heif_opener()
        except ImportError:
            sys.exit("Для HEIC нужен pillow-heif: pip install pillow-heif")
    im = Image.open(path)

    def image_pages():
        with im:
            # Многостраничный TIFF — по кадрам. EXIF-поворот применяется сразу к пикселям,
            # чтобы у PNG на выходе не было тега ориентации и картинка не переворачивалась при показе.
            for frame in ImageSequence.Iterator(im):
                yield to_rgb(ImageOps.exif_transpose(frame.copy()))
    return getattr(im, "n_frames", 1), image_pages()


def fit_width(img, max_width):
    if img.width <= max_width:
        return img
    h = max(1, round(img.height * max_width / img.width))
    return img.resize((int(max_width), h), Image.LANCZOS)


def main():
    ap = argparse.ArgumentParser(description="Страницы, обзор и полосы для чтения скана")
    ap.add_argument("input")
    ap.add_argument("outdir")
    ap.add_argument("--dpi", type=float, default=300)
    ap.add_argument("--strips", type=float, default=8)
    ap.add_argument("--contrast", type=float, default=1.3)
    ap.add_argument("--preview", type=float, default=900)
    a = ap.parse_args()

    src, out = Path(a.input), Path(a.outdir)
    out.mkdir(parents=True, exist_ok=True)
    lut = contrast_lut(a.contrast)
    k = max(1, int(a.strips))
    try:
        count, pages = open_pages(src, a.dpi)
    except (OSError, RuntimeError, ValueError):
        count = 0
    if not count:
        print(f"Не удалось открыть {src}")
        sys.exit(1)
    print(f"страниц: {count}")
    for i, page in enumerate(pages, 1):
        n = f"{i:02d}"
        W, H = page.size
        page.save(out / f"page_{n}.png")
        pv = min(1.0, a.preview / max(W, H))
        fit_width(page, W * pv).save(out / f"page_{n}_preview.png")
        gray = page.convert("L").point(lut)
        # Полосы сверху вниз с перекрытием 15 %, чтобы строка на границе целиком попала хотя бы в одну.
        step = H / k
        overlap = step * 0.15
        for j in range(k):
            top = max(0.0, j * step - overlap)
            bottom = min(float(H), (j + 1) * step + overlap)
            strip = gray.crop((0, round(top), W, round(bottom)))
            fit_width(strip, STRIP_WIDTH).save(out / f"page_{n}_strip_{j + 1:02d}.png")
        print(f"page_{n}: {W}x{H}, полос: {k}")


if __name__ == "__main__":
    main()
