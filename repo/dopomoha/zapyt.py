"""Надсилає запитання Санті. Цей файл змінювати не треба."""
import json
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request


def zapytay(level):
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) < 4:
        return print(f"Приклад: python santa{level}.py petro 7 4 1 6 12 15\npetro - назва твого файлу, далі від 2 до 8 чисел від 1 до 20.")
    url = subprocess.run(["git", "remote", "get-url", "origin"], capture_output=True, text=True).stdout.strip()
    query = urllib.parse.urlencode({"name": sys.argv[1], "level": level, "gifts": " ".join(sys.argv[2:])})
    try:
        with urllib.request.urlopen(f"{url.rsplit('/', 1)[0]}/ask?{query}", timeout=10) as r:
            answer = json.load(r)
    except (urllib.error.URLError, OSError, ValueError):
        return print("Санта не відповідає. Перевір Wi-Fi і чи запущена ялинка у викладача.")
    print(answer.get("error") or f"🎅 {answer['gifts']} → {answer['answer']}")
