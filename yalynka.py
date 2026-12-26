"""Ялинка класу: git-сервер, Санта з таємними правилами і живий екран.

Потрібні лише Python 3.9+ і Git. Запуск:  python yalynka.py
  --new             почати з порожньої ялинки (стара зберігається поруч)
  --check           лише перевірити завдання із zavdannia.py
  --course "NAME"   підпис у шапці екрана, наприклад --course "PYTHON START"
  --port 8080       інший порт, якщо цей зайнятий
  --ip 192.168.1.5  адреса вручну, якщо програма вибрала не ту
"""
import argparse
import ast
import html
import json
import os
import re
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.dont_write_bytecode = True
FROZEN = getattr(sys, "frozen", False)  # True, якщо запущено Yalynka.exe
HERE = Path(sys.executable if FROZEN else __file__).resolve().parent  # тут лежать завдання й іграшки
RES = Path(getattr(sys, "_MEIPASS", HERE))  # тут екран і зразок для учнів
sys.path.insert(0, str(HERE))
import pravyla
from pravyla import TESTS

DATA = HERE / "dani"
BARE = DATA / "yalynka.git"
BOOK = None  # хто яке завдання отримав
KEY = secrets.token_hex(4)  # таємна частина адреси сторінки вчителя, нова після кожного запуску
OPT = argparse.Namespace(course="PYTHON", url="")


def git(*args, cwd=None):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, encoding="utf-8", errors="replace").stdout


def seed():
    """Створює спільний репозиторій зі зразком іграшки."""
    if BARE.exists():
        return
    DATA.mkdir(parents=True, exist_ok=True)
    git("init", "--bare", str(BARE))
    git("symbolic-ref", "HEAD", "refs/heads/main", cwd=BARE)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) if sys.version_info >= (3, 10) else tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "w"
        shutil.copytree(RES / "repo", work)
        git("init", cwd=work)
        git("symbolic-ref", "HEAD", "refs/heads/main", cwd=work)
        git("add", ".", cwd=work)
        git("-c", "user.name=Вчитель", "-c", "user.email=teacher@example.com", "-c", "commit.gpgsign=false", "commit", "-m", "Початок", cwd=work)
        git("push", str(BARE), "main", cwd=work)


# ---------------------------------------------------------------- перевірка коду учнів
SAFE = ("abs all any bool dict divmod enumerate filter float int isinstance len list map max min print range "
        "reversed round set sorted str sum tuple zip True False None ValueError IndexError TypeError Exception").split()
RUN = """
import sys, json, builtins
d = json.loads(sys.stdin.buffer.read().decode("utf-8")); out = {}
s = {"__name__": "toy", "__builtins__": {k: getattr(builtins, k) for k in d["safe"] if hasattr(builtins, k)}}
try:
    exec(compile(d["code"], "toy.py", "exec"), s)
except BaseException as e:
    out = {str(k): type(e).__name__ for k in (1, 2, 3)}
for k in (1, 2, 3):
    if str(k) in out or k != d["level"]:
        continue
    try:
        out[str(k)] = [s["santa%d" % k](list(x)) for x in d["tests"]]
    except KeyError as e:
        out[str(k)] = "немає функції santa%d" % k if str(e) == "'santa%d'" % k else "KeyError"
    except BaseException as e:
        out[str(k)] = type(e).__name__
try:
    line = json.dumps(out[str(d["level"])])
except Exception:
    line = json.dumps("незрозуміла відповідь")
sys.stdout.flush(); print(); print("@@" + line)
"""


def forbidden(code):
    """Чужий код запускається на ноутбуці вчителя, тож import, файли й службові імена не дозволено."""
    try:
        tree = ast.parse(code)
    except (SyntaxError, ValueError) as e:
        return f"{type(e).__name__}, рядок {getattr(e, 'lineno', '?')}"
    for x in ast.walk(tree):
        if isinstance(x, (ast.Import, ast.ImportFrom)):
            return f"import не дозволено, рядок {x.lineno}"
        name = x.attr if isinstance(x, ast.Attribute) else x.id if isinstance(x, ast.Name) else ""
        if name.startswith("_") and name.strip("_") or name in ("format", "format_map", "gi_frame", "gi_code", "f_globals", "f_builtins", "f_back", "tb_frame", "cr_frame", "ag_frame"):
            return f"ім’я {name} не дозволено, рядок {x.lineno}"
    return ""


def solved(code, name, level):
    bad = forbidden(code)
    if bad:
        return False, bad
    env = {k: v for k, v in os.environ.items() if k.upper() in ("PATH", "SYSTEMROOT", "TEMP", "TMP") or k.startswith("_PYI")}
    try:
        p = subprocess.run([sys.executable, "--child"] if FROZEN else [sys.executable, "-I", "-X", "utf8", "-c", RUN], capture_output=True, timeout=4, cwd=tempfile.gettempdir(), env=env,
                           input=json.dumps({"code": code, "level": level, "tests": TESTS, "safe": SAFE}).encode())
        got = json.loads(p.stdout.decode("utf-8", "replace").rsplit("@@", 1)[1])
    except subprocess.TimeoutExpired:
        return False, "нескінченний цикл"
    except Exception:
        return False, "помилка"
    if isinstance(got, str):
        return False, got
    f = BOOK.get(name, level)[1]
    good = sum(a == f(t) for a, t in zip(got, TESTS))
    return good == len(TESTS), f"{good} з {len(TESTS)}"


def const(code, key, default):
    m = re.search(rf"^{key}\s*=\s*([\"'])(.*?)\1", code, re.M)
    return (m.group(2).strip() if m else "")[:24] or default


ASKS, CACHE, TOYS = {}, {}, []


def look(row):
    blob, path = row.split()[2], row.split("\t", 1)[1]
    name = Path(path).stem.lower()
    if (name, blob) not in CACHE:
        code = git("show", blob, cwd=BARE).lstrip("\ufeff")
        levels = [solved(code, name, k) for k in (1, 2, 3)]
        CACHE[name, blob] = {"file": name, "name": const(code, "NAME", name), "toy": const(code, "TOY", "🎁")[:8],
                             "levels": [a for a, _ in levels], "notes": [b for _, b in levels], "code": code}
    return CACHE[name, blob]


def judge():
    """Раз на секунду дивиться в main і перевіряє нові та змінені іграшки."""
    global TOYS
    with ThreadPoolExecutor(4) as pool:
        while True:
            try:
                rows = [x for x in git("ls-tree", "-z", "main", "toys/", cwd=BARE).split("\0") if x.endswith(".py") and not x.endswith("/zrazok.py")]
                for row in rows:
                    for k in (1, 2, 3):
                        BOOK.get(Path(row.split("\t", 1)[1]).stem.lower(), k)
                TOYS = list(pool.map(look, rows))
            except Exception as e:
                print("Перевірка іграшок:", e, flush=True)
            time.sleep(1)


def ask(query):
    q = {k: v[0] for k, v in urllib.parse.parse_qs(query).items()}
    name = re.sub(r"\.py$", "", q.get("name", "").strip().lower())
    try:
        level, gifts = int(q.get("level", "")), [int(x) for x in q.get("gifts", "").replace(",", " ").split()]
    except ValueError:
        return {"error": "Після назви файлу мають бути лише числа. Приклад: python santa1.py petro 7 4 1 6 12 15"}
    if level not in (1, 2, 3) or len(name) > 60:
        return {"error": "Спершу назва твого файлу, потім числа. Приклад: python santa1.py petro 7 4 1 6 12 15"}
    if not 2 <= len(gifts) <= 8 or not all(1 <= x <= 20 for x in gifts):
        return {"error": "Санті потрібно від 2 до 8 чисел, кожне від 1 до 20."}
    toy = next((t for t in TOYS if t["file"] == name), None)
    if not toy:
        return {"error": f"На ялинці немає іграшки {name}. Перевір назву свого файлу або спершу зроби push."}
    if not all(toy["levels"][:level - 1]):
        return {"error": f"santa{level} ще закрита. Спершу розв’яжи santa{level - 1} і зроби push."}
    ASKS[name] = ASKS.get(name, 0) + 1
    return {"gifts": gifts, "answer": BOOK.get(name, level)[1](gifts)}


def state():
    log = git("log", "main", "-n", "9", "--date=format-local:%H:%M", "--format=%an\x1f%ad\x1f%s", cwd=BARE)
    return {"url": OPT.url, "course": OPT.course, "toys": [{k: v for k, v in t.items() if k != "code"} for t in TOYS],
            "log": [dict(zip(("who", "time", "msg"), x.split("\x1f"))) for x in log.splitlines()]}


def teacher_page():
    e, rows, same = html.escape, [], {}

    def body(code):  # код без порожніх рядків і коментарів, щоб знайти однакові розв'язки
        return re.sub(r"(?m)^\s*(#.*)?$\n?", "", code[max(code.find("def santa1"), 0):]).strip()

    sample = body((RES / "repo/toys/zrazok.py").read_text(encoding="utf-8"))
    for t in TOYS:
        same.setdefault(body(t["code"]), []).append(t["file"])
    for t in TOYS:
        twins = [x for x in same[body(t["code"])] if x != t["file"] and body(t["code"]) != sample]
        cells = ""
        for k in (1, 2, 3):
            title, _, code = BOOK.get(t["file"], k)
            cells += f'<td class="{"ok" if t["levels"][k - 1] else ""}"><b>{"✅ " if t["levels"][k - 1] else ""}{e(title)}</b><small>{e(t["notes"][k - 1])}</small><details><summary>Розв’язок</summary><pre>{e(code)}</pre></details></td>'
        note = f'<small class="w">Такий самий код: {e(", ".join(twins))}</small>' if twins else ""
        rows.append(f'<tr><th>{e(t["toy"])} {e(t["name"])}<small>{e(t["file"])}.py, питань: {ASKS.get(t["file"], 0)}</small>{note}<details><summary>Код учня</summary><pre>{e(t["code"])}</pre></details></th>{cells}</tr>')
    return ('<!doctype html><html lang="uk"><meta charset="utf-8"><title>Для вчителя</title><style>body{font:16px/1.45 system-ui,sans-serif;margin:20px;background:#e6f0f0;color:#14141e}table{border-collapse:collapse;width:100%;background:#fff}td,th{border:1px solid #c9d6d8;padding:10px;vertical-align:top;text-align:left;width:25%}thead th{background:#1573ff;color:#fff}small{display:block;color:#4d5361;font-weight:400}.w{color:#b3132a;font-weight:700}.ok{background:#e3fbea}pre{background:#1f1f1f;color:#eee;padding:10px;border-radius:8px;overflow:auto;font-weight:400;font-size:14px}summary{cursor:pointer;color:#0e4fb8;font-weight:400}</style>'
            '<h1>Відповіді для вчителя</h1><p><b>Не показуй цю сторінку на проєкторі.</b> Щоб побачити зміни, натисни F5. «60 з 60» означає, що рівень зараховано.</p>'
            f'<table><thead><tr><th>Учень<th>Рівень 1<th>Рівень 2<th>Рівень 3</thead>{"".join(rows) or "<tr><td colspan=4>Іграшок ще немає"}</table>')


# ---------------------------------------------------------------- сервер
GIT_PATH = re.compile(r"^/yalynka\.git/(info/refs|git-upload-pack|git-receive-pack)(\?|$)")


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def read_body(self):
        if self.headers.get("Transfer-Encoding", "").lower() == "chunked":
            data = b""
            while True:
                size = int(self.rfile.readline().split(b";")[0].strip(), 16)
                if size == 0:
                    self.rfile.readline()
                    return data
                data += self.rfile.read(size)
                self.rfile.readline()
        return self.rfile.read(int(self.headers.get("Content-Length") or 0))

    def git_backend(self):
        path, _, query = self.path.partition("?")
        body = self.read_body() if self.command == "POST" else b""
        env = dict(os.environ, GIT_PROJECT_ROOT=DATA.as_posix(), GIT_HTTP_EXPORT_ALL="1", REQUEST_METHOD=self.command,
                   PATH_INFO=path, QUERY_STRING=query, CONTENT_TYPE=self.headers.get("Content-Type", ""),
                   CONTENT_LENGTH=str(len(body)), REMOTE_ADDR=self.client_address[0],
                   HTTP_CONTENT_ENCODING=self.headers.get("Content-Encoding", ""), GIT_PROTOCOL=self.headers.get("Git-Protocol", ""))
        out = subprocess.run(["git", "http-backend"], input=body, env=env, capture_output=True).stdout
        head, sep, payload = out.partition(b"\r\n\r\n")
        if not sep:
            head, sep, payload = out.partition(b"\n\n")
        status, headers = 200 if sep else 500, []
        for line in head.decode("latin-1").splitlines() if sep else []:
            key, _, value = line.partition(":")
            if key.lower() == "status":
                status = int(value.split()[0])
            elif key:
                headers.append((key, value.strip()))
        self.reply(payload, status, headers)

    def reply(self, body, status=200, headers=()):
        self.send_response(status)
        for key, value in headers:
            self.send_header(key, value)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        if GIT_PATH.match(self.path):
            return self.git_backend()
        self.send_error(404)

    def do_GET(self):
        path = self.path.partition("?")[0]
        if GIT_PATH.match(self.path):
            return self.git_backend()
        kind = "text/html"
        if path == "/ask":
            text, kind = json.dumps(ask(self.path.partition("?")[2]), ensure_ascii=False), "application/json"
        elif path == "/api/state":
            text, kind = json.dumps(state(), ensure_ascii=False), "application/json"
        elif path == f"/vchytel-{KEY}":
            text = teacher_page()
        elif path == "/":
            text = (RES / "screen.html").read_text(encoding="utf-8")
        else:
            return self.send_error(404)
        self.reply(text.encode("utf-8"), headers=[("Content-Type", kind + "; charset=utf-8"), ("Cache-Control", "no-store")])

    def log_message(self, *args):
        pass


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = os.name != "nt"

    def handle_error(self, request, client_address):
        if not isinstance(sys.exc_info()[1], ConnectionError):
            super().handle_error(request, client_address)


def my_ip():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("192.0.2.1", 9))  # нічого не надсилає, лише показує, яка мережа активна
            return s.getsockname()[0]
        except OSError:
            return "127.0.0.1"


def find_git():
    if not shutil.which("git") and os.name == "nt":  # Git щойно встановили або його немає в PATH
        for root in ("ProgramFiles", "ProgramW6432", "LOCALAPPDATA"):
            for folder in ("Git/cmd", "Programs/Git/cmd"):
                path = Path(os.environ.get(root, "C:/")) / folder
                if (path / "git.exe").exists():
                    os.environ["PATH"] += os.pathsep + str(path)
                    return True
    return bool(shutil.which("git"))


def prepare_exe():
    """Кладе поруч з exe файл із завданнями, який можна змінювати."""
    if os.name == "nt":
        import ctypes
        ctypes.windll.kernel32.SetDllDirectoryW(None)  # щоб git не брав бібліотеки з exe
    if not (HERE / "zavdannia.py").exists():
        try:
            shutil.copy(RES / "zavdannia.py", HERE / "zavdannia.py")
        except OSError:
            sys.exit(f"Не можу записати файли в теку {HERE}. Перенеси Yalynka.exe в іншу теку, наприклад у Документи.")


def main():
    global BOOK
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--check", action="store_true")
    p.add_argument("--new", action="store_true")
    p.add_argument("--course", default="PYTHON")
    p.add_argument("--port", type=int, default=8080)
    p.add_argument("--ip", default="")
    p.add_argument("--no-browser", action="store_true")
    a = p.parse_args()
    if FROZEN:
        prepare_exe()
    try:
        for note in pravyla.load():
            print("⚠️ ", note)
    except pravyla.Bad as e:
        sys.exit(f"❌ Файл zavdannia.py: {e}\nВиправ, збережи і запусти знову.")
    if a.check:
        for level, tasks in pravyla.LEVELS.items():
            print(f"Рівень {level}:", *(f"\n  - {pravyla.title(f)}" for f in tasks))
        return print("✅ Завдання працюють.")
    if not find_git():
        if not a.no_browser:
            webbrowser.open("https://git-scm.com/downloads")
        sys.exit("Не знайдено Git. Встанови його з https://git-scm.com/downloads і запусти ялинку знову.")
    if not list(Path(git("--exec-path").strip()).glob("git-http-backend*")):
        sys.exit("У цій версії Git немає git-http-backend. Встанови повний Git з https://git-scm.com/downloads")
    try:
        server = Server(("0.0.0.0", a.port), Handler)
    except OSError:
        sys.exit(f"Порт {a.port} зайнятий. Можливо, ялинка вже запущена в іншому вікні. Або спробуй: python yalynka.py --port {a.port + 1}")
    if len(sys.argv) == 1 and DATA.exists() and sys.stdin and sys.stdin.isatty():
        a.new = input("Є ялинка з минулого разу. Enter - продовжити її, 1 - почати нову: ").strip() == "1"
    if a.new and DATA.exists():
        old = HERE / time.strftime("dani-%Y-%m-%d-%H%M%S")
        DATA.rename(old)
        print("Стару ялинку збережено в теці", old.name)
    seed()
    if not git("rev-parse", "main", cwd=BARE).strip():
        sys.exit("Не вдалося створити репозиторій. Видали теку dani і перевір, що в терміналі працює команда git.")
    for key, value in (("http.receivepack", "true"), ("receive.denyNonFastForwards", "true"), ("receive.denyDeletes", "true")):
        git("config", key, value, cwd=BARE)
    BOOK = pravyla.Book(DATA / "pravyla.json")
    OPT.course, OPT.url = a.course, f"http://{a.ip or my_ip()}:{a.port}"
    threading.Thread(target=judge, daemon=True).start()
    print(f"\n🎄 Ялинка працює. Не закривай це вікно до кінця уроку.\n\nЕкран для проєктора:   {OPT.url}\nВідповіді, лише для тебе: http://localhost:{a.port}/vchytel-{KEY}\nДля дітей:             git clone {OPT.url}/yalynka.git\n\nЗупинити: Ctrl+C", flush=True)
    if not a.no_browser:
        webbrowser.open(OPT.url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nЗупинено. Іграшки збережено, наступний запуск їх покаже.")


if __name__ == "__main__":
    if sys.argv[1:] == ["--child"]:  # exe запускає сам себе, щоб перевірити код учня
        exec(RUN)
        sys.exit()
    try:
        main()
    except SystemExit as e:
        if FROZEN and e.code and sys.stdin and sys.stdin.isatty():  # щоб вікно не зникло разом із поясненням
            print(e.code)
            input("\nНатисни Enter, щоб закрити.")
            sys.exit(1)
        raise
