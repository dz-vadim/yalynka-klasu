"""Грає весь урок: python perevirka/test.py ТЕКА команда... (сервер запускається в копії теки)."""
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.dont_write_bytecode = True
folder, command, port = Path(sys.argv[1]).resolve(), sys.argv[2:], "8095"
url, work = f"http://127.0.0.1:{port}", Path(tempfile.mkdtemp()) / "yalynka"
git = ["git", "-c", "user.name=Оля", "-c", "user.email=a@example.com", "-c", "commit.gpgsign=false"]
SAMPLE = "".join(f"def santa{k}(gifts):\n    return gifts\n" for k in (1, 2, 3))


def run(*a, ok=True):
    p = subprocess.run(a, cwd=work if work.exists() else None, capture_output=True, encoding="utf-8", errors="replace", timeout=60)
    assert p.returncode == 0 or not ok, (a, p.stdout, p.stderr)
    return p.stdout


def toys():
    return {t["file"]: t for t in json.load(urllib.request.urlopen(url + "/api/state", timeout=5))["toys"]}


def wait(what, check, seconds=60):
    end = time.time() + seconds
    while time.time() < end:
        try:
            if check():
                return print("ok:", what, flush=True)
        except (OSError, KeyError):
            pass
        time.sleep(0.5)
    raise SystemExit(f"НЕ ДОЧЕКАЛИСЬ: {what}\n{log.read_text(encoding='utf-8', errors='replace')}\n{toys()}")


def push(message):
    run("git", "add", ".")
    run(*git, "commit", "-m", message)
    run("git", "push")


def toy(name, code):
    (work / "toys" / f"{name}.py").write_text(f'NAME = "{name}"\nTOY = "⭐"\n{code}', encoding="utf-8")


log = folder / "log.txt"
server = subprocess.Popen([*command, "--port", port, "--ip", "127.0.0.1", "--no-browser"], cwd=folder,
                          stdin=subprocess.DEVNULL, stdout=open(log, "wb"), stderr=subprocess.STDOUT)
try:
    wait("сервер запустився", lambda: "Для дітей" in log.read_text(encoding="utf-8", errors="replace") and toys() == {}, 40)
    assert "ROBOCODE" in urllib.request.urlopen(url).read().decode("utf-8").upper()
    run("git", "clone", url + "/yalynka.git", str(work))
    names = ["olia", "petro", "ivan", "maria", "Андрій"]
    for n in names:
        toy(n, SAMPLE)
    toy("loop", "def santa1(g):\n    while True: pass\n")
    toy("imp", "import os\n" + SAMPLE)
    push("Іграшки")
    wait("усі іграшки на ялинці", lambda: len(toys()) == 7)
    assert not any(any(t["levels"]) for t in toys().values())
    assert "нескінченний" in toys()["loop"]["notes"][0] and "import" in toys()["imp"]["notes"][0], toys()

    answer = run(sys.executable, "santa1.py", "petro", "7", "4", "1", "6", "12", "15")
    print(answer.strip())
    assert "→" in answer
    assert "закрита" in run(sys.executable, "santa2.py", "petro", "7", "4")

    sys.path.insert(0, str(folder))
    sys.path.append(str(Path(__file__).resolve().parent.parent))
    import pravyla
    pravyla.load()
    book = pravyla.Book(folder / "dani" / "pravyla.json")
    for n in names:
        toy(n, "\n".join(book.get(n.lower(), k)[2] for k in (1, 2, 3)))
    push("Розв'язки")
    wait("правильний код запалив іграшки", lambda: sum(all(t["levels"]) for t in toys().values()) == len(names))
    key = re.search(r"vchytel-\w+", log.read_text(encoding="utf-8", errors="replace")).group()
    assert "def santa3" in urllib.request.urlopen(f"{url}/{key}").read().decode("utf-8")
    print("ВСЕ ПРАЦЮЄ")
finally:
    server.kill() if os.name != "nt" else subprocess.run(["taskkill", "/F", "/T", "/PID", str(server.pid)], capture_output=True)
