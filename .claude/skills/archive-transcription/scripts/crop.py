#!/usr/bin/env python3
"""Увеличенный фрагмент страницы для перечитывания трудного места — версия crop.swift для Windows и Linux.

Использование:
  python crop.py <page_NN.png> <выход.png> <x0> <y0> <x1> <y1> [--contrast 1.4] [--width 1600]

Координаты — доли от 0 до 1 от ширины и высоты страницы, начало — левый верхний угол.
Фрагмент увеличивается или уменьшается до ширины --width (не больше чем втрое).
Берите широкие и невысокие фрагменты (одна-три строки): так буквы видны крупнее всего.
Нужен Pillow: pip install Pillow.
"""
import argparse
import sys

try:
    from PIL import Image
except ImportError:
    sys.exit("Нужен Pillow: pip install Pillow")

Image.MAX_IMAGE_PIXELS = None

USAGE = "Использование: crop <страница.png> <выход.png> <x0> <y0> <x1> <y1> [--contrast 1.4] [--width 1600]"


def contrast_lut(c):
    """Как в prepare.py: контраст вокруг 0,5 в линейном свете, как у CIColorControls в macOS."""
    table = []
    for v in range(256):
        x = v / 255
        x = x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4
        y = min(max((x - 0.5) * c + 0.5, 0.0), 1.0)
        y = 12.92 * y if y <= 0.0031308 else 1.055 * y ** (1 / 2.4) - 0.055
        table.append(round(255 * y))
    return table


def main():
    ap = argparse.ArgumentParser(usage=USAGE)
    ap.add_argument("page")
    ap.add_argument("out")
    ap.add_argument("coords", nargs=4, type=float)
    ap.add_argument("--contrast", type=float, default=1.4)
    ap.add_argument("--width", type=float, default=1600)
    try:
        a = ap.parse_args()
    except SystemExit:
        print(USAGE, file=sys.stderr)
        sys.exit(2)
    x0, y0, x1, y1 = a.coords
    if not (x1 > x0 and y1 > y0):
        print(USAGE, file=sys.stderr)
        sys.exit(2)
    try:
        img = Image.open(a.page)
        img.load()
    except OSError:
        print(f"Не удалось открыть {a.page}")
        sys.exit(1)
    W, H = img.size
    box = (round(x0 * W), round(y0 * H), round(x1 * W), round(y1 * H))
    frag = img.convert("L").crop(box).point(contrast_lut(a.contrast))
    w, h = frag.size
    scale = min(3.0, a.width / w)
    out = frag.resize((max(1, round(w * scale)), max(1, round(h * scale))), Image.LANCZOS)
    out.save(a.out)
    print(f"фрагмент {w}x{h} → {out.width}x{out.height}")


if __name__ == "__main__":
    main()
