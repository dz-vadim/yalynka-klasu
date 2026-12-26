"""Читає завдання із zavdannia.py, перевіряє їх і роздає учням. Змінювати не треба."""
import inspect
import json
import random
import re

LEVELS = {1: [], 2: [], 3: []}
_r = random.Random(7)
TESTS = [[_r.randint(1, 20) for _ in range(_r.randint(2, 8))] for _ in range(60)]


class Bad(Exception):
    pass


def riven(number):
    def add(f):
        if number not in LEVELS:
            raise Bad(f"Завдання {f.__name__}: рівень має бути 1, 2 або 3, а не {number}.")
        if any(g.__name__ == f.__name__ for tasks in LEVELS.values() for g in tasks):
            raise Bad(f"Дві функції мають однакову назву {f.__name__}. Перейменуй одну.")
        LEVELS[number].append(f)
        return f
    return add


def call(f, gifts, n):
    return f(list(gifts), n) if len(inspect.signature(f).parameters) > 1 else f(list(gifts))


def load():
    """Повертає попередження. Якщо завдання не працює, кидає Bad зі зрозумілим поясненням."""
    try:
        import zavdannia  # noqa: F401
    except SyntaxError as e:
        raise Bad(f"Рядок {e.lineno}: Python не розуміє цей рядок ({e.msg}).")
    except Bad:
        raise
    except Exception as e:
        raise Bad(f"{type(e).__name__}: {e}")
    notes = []
    for level, tasks in LEVELS.items():
        if not tasks:
            raise Bad(f"На рівні {level} немає жодного завдання. Додай хоча б одне.")
        seen = {}
        for f in tasks:
            where = f"Завдання {f.__name__} (рівень {level})"
            for n in (6, 10, 14):
                for gifts in TESTS:
                    try:
                        got = call(f, gifts, n)
                    except Exception as e:
                        raise Bad(f"{where} не працює для {gifts}: {type(e).__name__}: {e}")
                    if not isinstance(got, list) or not all(type(x) in (int, float) for x in got):
                        raise Bad(f"{where} має повертати список чисел, а для {gifts} повернуло {got!r}. Може, забуто return?")
                    if got != call(f, gifts, n):
                        raise Bad(f"{where} щоразу дає різну відповідь для {gifts}. Не використовуй random.")
            answers = json.dumps([call(f, g, 10) for g in TESTS])
            if answers == json.dumps(TESTS):
                raise Bad(f"{where} нічого не змінює: кулька загориться без жодного коду.")
            if answers in seen:
                notes.append(f"{where} дає ті самі відповіді, що й {seen[answers]}.")
            seen[answers] = f.__name__
    return notes


def title(f):
    return (inspect.getdoc(f) or f.__name__).strip().splitlines()[0]


class Book:
    """Хто яке завдання отримав. Зберігається у файлі, тож після перезапуску нічого не змінюється."""

    def __init__(self, path):
        self.path = path
        self.data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}

    def get(self, name, level):
        mine = self.data.setdefault(name, {})
        got = mine.get(str(level))
        f = next((f for f in LEVELS[level] if got and f.__name__ == got["task"]), None)
        if not f:  # вибираємо завдання, яке досі випадало найрідше
            used = [d[str(level)]["task"] for who, d in self.data.items() if who != name and str(level) in d]
            least = min(used.count(f.__name__) for f in LEVELS[level])
            f = random.choice([f for f in LEVELS[level] if used.count(f.__name__) == least])
            got = mine[str(level)] = {"task": f.__name__, "n": random.randint(6, 14)}
            self.path.write_text(json.dumps(self.data, ensure_ascii=False, indent=1), encoding="utf-8")
        n = got["n"]
        return re.sub(r"\bn\b", str(n), title(f)), lambda g: call(f, g, n), self.code(f, n, level)

    @staticmethod
    def code(f, n, level):
        """Розв'язок для сторінки вчителя: та сама функція, але з числом учня."""
        lines = inspect.getsource(f).splitlines()
        body = "\n".join(lines[next(i for i, x in enumerate(lines) if x.startswith("def ")) + 1:])
        body = re.sub(r'^\s*("""|\'\'\')(.|\n)*?\1\s*?\n', "", body)
        if len(inspect.signature(f).parameters) > 1:
            body = re.sub(rf"\b{list(inspect.signature(f).parameters)[1]}\b", str(n), body)
        return f"def santa{level}({list(inspect.signature(f).parameters)[0]}):\n{body}"
