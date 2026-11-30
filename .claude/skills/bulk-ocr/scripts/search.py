#!/usr/bin/env python3
"""Ищет слова в распознанных текстах с поправкой на ошибки распознавания.

    python3 search.py --terms <файл со словами> [--word X ...] [--min 0.8] [--context 1] <файлы.txt>

Файл со словами: одно слово на строку, # — комментарий. Пишите варианты написания
(Iwanow, Ivanov, Iwanov, Kamenka): нечёткое совпадение ловит ошибки распознавания,
но не транслитерацию. Совпадением считается слово текста, которое содержит искомое
(для искомых от 5 букв) или похоже на него не меньше чем на --min (0.8 по умолчанию;
для искомых до 6 букв — не меньше 0.9).
Вывод: файл, кадр, найденное слово → искомое, строка.
"""
import argparse
import difflib
import re
import sys
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("files", nargs="+")
ap.add_argument("--terms")
ap.add_argument("--word", action="append", default=[])
ap.add_argument("--min", type=float, default=0.8)
ap.add_argument("--context", type=int, default=0)
a = ap.parse_args()

terms = list(a.word)
if a.terms:
    for line in Path(a.terms).read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if line:
            terms.append(line)
terms = sorted({t.lower() for t in terms})
if not terms:
    sys.exit("нет искомых слов: --terms или --word")

cache = {}


def match(token):
    t = token.lower()
    if t in cache:
        return cache[t]
    hit = None
    for term in terms:
        if len(term) >= 5 and term in t:
            hit = term
            break
        # Короткие слова (до 6 букв) похожи на что угодно, поэтому для них допускаем
        # разницу в длине на одну букву и требуем сходства от 0.9.
        short = len(term) <= 6
        if abs(len(t) - len(term)) > (1 if short else 2):
            continue
        need = max(a.min, 0.9) if short else a.min
        sm = difflib.SequenceMatcher(None, t, term)
        if sm.real_quick_ratio() >= need and sm.quick_ratio() >= need and sm.ratio() >= need:
            hit = term
            break
    cache[t] = hit
    return hit


word = re.compile(r"[^\W\d_]{4,}")
total = 0
for f in a.files:
    lines = Path(f).read_text(encoding="utf-8", errors="replace").splitlines()
    frame = "?"
    printed = False
    for i, line in enumerate(lines):
        if line.startswith(("=== frame", "=== page")):
            frame = line.split()[2]
            continue
        hits = [(w, match(w)) for w in word.findall(line)]
        hits = [(w, t) for w, t in hits if t]
        if not hits:
            continue
        if not printed:
            print(f"\n## {Path(f).name}")
            printed = True
        total += 1
        found = ", ".join(f"{w} → {t}" for w, t in hits)
        ctx = lines[max(0, i - a.context): i + a.context + 1]
        text = " / ".join(c.strip() for c in ctx if not c.startswith(("=== frame", "=== page")))
        print(f"кадр {frame}: [{found}] {text}")
print(f"\nвсего строк с совпадениями: {total}", file=sys.stderr)
