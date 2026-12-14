#!/usr/bin/env python3
"""Запуск распознавания через Tesseract в фоне — замена run.sh, status.sh, wait.sh и queue.sh
для Windows и Linux (работает и на macOS). Без caffeinate, nohup и perl.

  python run.py <файл.pdf|папка> <выход.txt> [опции ocr.py: --lang, --size, --to, --force-ocr, --psm]
  python run.py --status                      — все задания: сколько кадров готово и идёт ли процесс
  python run.py --wait                        — ждать конца всех заданий и напечатать итог
  python run.py --queue <файл очереди> [MAX]  — очередь: скачать и распознать по строкам, не больше MAX сразу (3)

Задание отвязано от Claude: переживает перезапуск приложения, а компьютер не засыпает, пока оно идёт
(Windows — SetThreadExecutionState внутри ocr.py, macOS — caffeinate, Linux — systemd-inhibit, если он есть).
Если выходной файл уже есть, распознавание продолжается с последнего кадра (его распознаёт заново:
он мог записаться не полностью).

Строка файла очереди: ссылка|исходник|результат|опции ocr.py  (строки с # пропускаются; ссылку можно
оставить пустой, если исходник уже скачан). Повторный запуск продолжает недокачанное и недораспознанное.

Журналы, pid и задания лежат в папке кэша: Windows %LOCALAPPDATA%\\bulk-ocr, macOS ~/Library/Caches/bulk-ocr,
Linux ~/.cache/bulk-ocr.
"""
import os
import re
import shlex
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
OCR = HERE / "ocr.py"
ENGINE = "tesseract"  # пятая строка файла задания: так status.sh и run.py --status отличают его от заданий run.sh


def cache_dir():
    if os.environ.get("BULK_OCR_CACHE"):
        return Path(os.environ["BULK_OCR_CACHE"])
    if os.name == "nt":
        return Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local")) / "bulk-ocr"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Caches" / "bulk-ocr"
    return Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "bulk-ocr"


JOBS = cache_dir() / "jobs"


def alive(pid):
    if os.name == "nt":
        import ctypes
        k = ctypes.windll.kernel32
        h = k.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return False
        code = ctypes.c_ulong()
        ok = k.GetExitCodeProcess(h, ctypes.byref(code))
        k.CloseHandle(h)
        return bool(ok) and code.value == 259  # STILL_ACTIVE
    try:
        os.kill(pid, 0)  # на Windows так нельзя: os.kill завершил бы процесс
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def pid_alive(pidfile):
    try:
        return alive(int(Path(pidfile).read_text().strip()))
    except (OSError, ValueError):
        return False


def detach(cmd, log, env=None):
    """Запуск, отвязанный от Claude и от окна терминала. Возвращает pid."""
    kw = dict(stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, env=env, cwd=str(HERE))
    if os.name == "nt":
        flags = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW
        try:  # выйти из «задания» Windows, которое закрывает дочерние процессы вместе с родителем
            return subprocess.Popen(cmd, creationflags=flags | 0x01000000, **kw).pid  # CREATE_BREAKAWAY_FROM_JOB
        except OSError:
            return subprocess.Popen(cmd, creationflags=flags, **kw).pid
    return subprocess.Popen(cmd, start_new_session=True, **kw).pid


def awake_prefix():
    if sys.platform == "darwin" and shutil.which("caffeinate"):
        return ["caffeinate", "-i"]
    if sys.platform.startswith("linux") and shutil.which("systemd-inhibit"):
        probe = ["systemd-inhibit", "--what=sleep", "--why=bulk-ocr", "true"]
        try:
            if subprocess.run(probe, capture_output=True, timeout=10).returncode == 0:
                return probe[:3]
        except (OSError, subprocess.TimeoutExpired):
            pass
    return []


def last_frame(path):
    """Номер последнего кадра в файле результатов и номер его строки (с нуля)."""
    last = None
    with open(path, encoding="utf-8", errors="replace") as f:
        for i, line in enumerate(f):
            m = re.match(r"=== frame (\d+)(\s|$)", line)
            if m:
                last = (int(m.group(1)), i)
    return last


def start(args):
    if len(args) < 2 or not args[1]:
        sys.exit(__doc__)
    src, out, opts = args[0], args[1], args[2:]
    if not Path(src).exists():
        sys.exit(f"нет входного файла: {src}")
    JOBS.mkdir(parents=True, exist_ok=True)
    name = Path(out).stem
    pidfile = JOBS / f"{name}.pid"
    if pid_alive(pidfile):
        print(f"уже идёт: {name} (pid {pidfile.read_text().strip()})")
        return
    Path(out).parent.mkdir(parents=True, exist_ok=True)

    frm = 1
    if Path(out).exists() and Path(out).stat().st_size > 0:
        found = last_frame(out)
        if found:
            frm, line_no = found
            with open(out, encoding="utf-8", errors="replace") as f:
                keep = [line for i, line in enumerate(f) if i < line_no]
            with open(out, "w", encoding="utf-8", newline="") as f:
                f.writelines(keep)
    r = subprocess.run([sys.executable, str(OCR), "--count", src], capture_output=True, text=True,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if r.returncode != 0:
        sys.exit(r.stderr.strip() or f"не удалось сосчитать кадры: {src}")
    total = int(r.stdout.strip())
    if "--to" in opts:
        i = opts.index("--to")
        if i + 1 < len(opts) and opts[i + 1].isdigit():
            total = min(total, int(opts[i + 1]))
    if frm > total:
        print(f"готово: {name} ({total} кадров)")
        return

    (JOBS / f"{name}.job").write_text("\n".join([src, out, str(total), " ".join(opts), ENGINE]) + "\n", encoding="utf-8")
    cmd = awake_prefix() + [sys.executable, str(OCR), src, out, "--from", str(frm)] + opts
    with open(JOBS / f"{name}.log", "w", encoding="utf-8") as log:
        pid = detach(cmd, log)
    pidfile.write_text(str(pid))
    print(f"запущено: {name}, кадры {frm}–{total} (pid {pid})")


def status():
    if not JOBS.is_dir():
        print("заданий нет")
        return
    qlog = JOBS / "queue.log"
    if pid_alive(JOBS / "queue.pid"):
        lines = qlog.read_text(encoding="utf-8", errors="replace").splitlines() if qlog.exists() else []
        print(f"очередь идёт, последнее: {lines[-1] if lines else ''}")
    for job in sorted(JOBS.glob("*.job")):
        lines = job.read_text(encoding="utf-8").splitlines() + ["", "", "", "", ""]
        src, out, total, opts, engine = lines[:5]
        found = last_frame(out) if Path(out).exists() else None
        done = found[0] if found else 0
        if pid_alive(JOBS / f"{job.stem}.pid"):
            state = "идёт"
        elif total.isdigit() and done >= int(total):
            state = "готово"
        elif engine == ENGINE:
            state = f'остановлено, продолжить: python "{Path(__file__).resolve()}" "{src}" "{out}" {opts}'.rstrip()
        else:
            state = f'остановлено, продолжить: sh run.sh "{src}" "{out}" {opts}'.rstrip()
        print(f"{job.stem}: {done}/{total} — {state}")


def wait():
    while any(pid_alive(p) for p in JOBS.glob("*.pid")):
        time.sleep(30)
    status()


def download(url, dst):
    """Скачивает с продолжением (как curl -C -). Возвращает размер файла на сервере или None."""
    head = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(head, timeout=60) as r:
            size = int(r.headers.get("Content-Length") or 0) or None
    except (OSError, ValueError):
        size = None
    for _ in range(5):
        have = dst.stat().st_size if dst.exists() else 0
        if size and have == size:
            break
        headers = {"User-Agent": "Mozilla/5.0"}
        if have and size:
            headers["Range"] = f"bytes={have}-"
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=120) as r:
                append = have and r.status == 206
                with open(dst, "ab" if append else "wb") as f:
                    shutil.copyfileobj(r, f, 1 << 20)
            if not size:
                break
        except OSError as e:
            print(f"{time.strftime('%H:%M')} ошибка скачивания {url}: {e}", flush=True)
            time.sleep(10)
    return size


def running():
    return sum(1 for p in JOBS.glob("*.pid") if p.name != "queue.pid" and pid_alive(p))


def queue(args):
    if not args:
        sys.exit(__doc__)
    JOBS.mkdir(parents=True, exist_ok=True)
    if os.environ.get("QUEUE_DETACHED") != "1":
        env = dict(os.environ, QUEUE_DETACHED="1")
        with open(JOBS / "queue.log", "w", encoding="utf-8") as log:
            pid = detach([sys.executable, str(Path(__file__).resolve()), "--queue"] + args, log, env)
        (JOBS / "queue.pid").write_text(str(pid))
        print(f"очередь запущена (pid {pid}), журнал: {JOBS / 'queue.log'}")
        return
    mx = int(args[1]) if len(args) > 1 else 3
    for line in Path(args[0]).read_text(encoding="utf-8").splitlines():
        if line.startswith("#") or not line.strip():
            continue
        url, src, out, opts = (line.split("|", 3) + ["", "", "", ""])[:4]
        if not src:
            continue
        if url:
            dst = Path(src).expanduser()
            dst.parent.mkdir(parents=True, exist_ok=True)
            size = download(url, dst)
            print(f"{time.strftime('%H:%M')} скачано: {src} ({dst.stat().st_size if dst.exists() else 0} из {size or '?'})", flush=True)
        if not out:  # строка только для скачивания
            continue
        while running() >= mx:
            time.sleep(60)
        # Отдельный процесс run.py: он сразу выходит, и задание не остаётся дочерним у очереди.
        subprocess.run([sys.executable, str(Path(__file__).resolve()), src, out] + shlex.split(opts),
                       stdin=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        sys.stdout.flush()
        time.sleep(5)
    print(f"{time.strftime('%H:%M')} очередь пройдена", flush=True)
    (JOBS / "queue.pid").unlink(missing_ok=True)


def main():
    args = sys.argv[1:]
    if args[:1] == ["--status"]:
        status()
    elif args[:1] == ["--wait"]:
        wait()
    elif args[:1] == ["--queue"]:
        queue(args[1:])
    else:
        start(args)


if __name__ == "__main__":
    main()
