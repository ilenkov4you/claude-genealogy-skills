"""Собирает всё, что проекту уже известно: адреса и домены из файлов проекта, скиллов и каталога.

python3 -I collect_known.py <папка проекта> "<каталог.md>" <рабочая папка>

Пишет в рабочую папку:
- known.txt — список для брифа агентам: домен и где он встречается (каталог / файлы проекта);
- known_domains.txt — домены по одному в строке, его читает merge.py.

Домены ищутся и в полных адресах, и без https:// («db.narb.by/search/4832»): адрес,
записанный в журнале без протокола, поиск по «https://» пропустил бы, и агент принёс бы
его как новый.

Соседние скиллы ищутся рядом с этим скиллом (папка, где лежит его папка), потом в
<папка проекта>/.claude/skills и .agents/skills, потом в .claude/skills папки уровнем
выше. Папки .git пропускаются.
"""
import os
import re
import sys

if len(sys.argv) < 4 or "-h" in sys.argv or "--help" in sys.argv:
    sys.exit(__doc__)
project, catalog, out = sys.argv[1], sys.argv[2], sys.argv[3]
here = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
skills = next(
    (p for p in (here,
                 os.path.join(os.path.abspath(project), ".claude", "skills"),
                 os.path.join(os.path.abspath(project), ".agents", "skills"),
                 os.path.join(os.path.dirname(os.path.abspath(project)), ".claude", "skills"))
     if os.path.isdir(os.path.join(p, "genealogy-db-search"))),
    "",
)

DOM = re.compile(
    r"(?<![\w@.-])(?:https?://)?((?:[a-z0-9-]+\.)+(?:by|ru|org|com|net|su|pl|de|lt|lv|ua|info|gov|eu|edu|io|me|uk|il))(?![\w-])",
    re.I,
)


def domains(path):
    t = open(path, encoding="utf-8", errors="ignore").read()
    return {m.group(1).lower().removeprefix("www.") for m in DOM.finditer(t)}


in_cat = domains(catalog) if os.path.exists(catalog) else set()
in_project = set()
roots = [project] + ([os.path.join(skills, s) for s in ("genealogy-db-search", "archive-request", "bulk-ocr", "archive-transcription")] if skills else [])
for root in roots:
    for r, dirs, fs in os.walk(root):
        dirs[:] = [d for d in dirs if d != ".git"]
        for f in fs:
            p = os.path.join(r, f)
            if f.endswith((".md", ".txt", ".py", ".js")) and os.path.abspath(p) != os.path.abspath(catalog):
                in_project |= domains(p)

# почтовые домены и мусор вроде «file.md» не нужны
junk = re.compile(r"^(mail|gmail|yandex\.ru$|list\.ru|inbox|tut\.by|post\.)|\.(md|py|js|txt)$")
alld = sorted(d for d in in_cat | in_project if not junk.search(d))

with open(os.path.join(out, "known_domains.txt"), "w", encoding="utf-8") as f:
    f.write("\n".join(alld) + "\n")
with open(os.path.join(out, "known.txt"), "w", encoding="utf-8") as f:
    f.write("# Уже известные проекту сайты. Их не включай; конкретный полезный раздел такого сайта — можно, с пометкой «раздел известного сайта».\n\n")
    for d in alld:
        where = "каталог" if d in in_cat else "файлы проекта"
        f.write(f"{d}\t{where}\n")
print(f"доменов: {len(alld)} (в каталоге {len(in_cat)}, только в файлах проекта {len(set(alld) - in_cat)})")
