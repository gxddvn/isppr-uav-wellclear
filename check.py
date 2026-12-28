"""
Усі перевірки коду однією командою, для Python і для сторінки:

    uv run python check.py          стиль, типи й тести
    uv run python check.py --fast   без тестів, це робить хук перед комітом
    uv run python check.py --fix    спершу виправити стиль і оновити файли, створені з Python
"""

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent
PAGE = ROOT / "ui"

PYTHON = [sys.executable, "-m"]
NPM = [shutil.which("npm") or "npm", "run", "--silent"]  # у Windows це npm.cmd, його знаходить лише which

STYLE = {
    "Python: стиль": (ROOT, [*PYTHON, "ruff", "check", "."]),
    "Python: формат": (ROOT, [*PYTHON, "ruff", "format", "--check", "."]),
    "Python: типи": (ROOT, [*PYTHON, "mypy"]),
    "Сторінка: стиль": (PAGE, [*NPM, "style"]),
    "Сторінка: типи": (PAGE, [*NPM, "types"]),
}
PYTHON_TESTS = [str(file) for file in sorted((ROOT / "tests").glob("test_*.py"))]
PARTS = 4  # тести Python ідуть кількома частинами одночасно: так швидше
TESTS = {
    **{f"Python: тести, {part + 1}": (ROOT, [*PYTHON, "pytest", *PYTHON_TESTS[part::PARTS]]) for part in range(PARTS)},
    "Сторінка: тести": (PAGE, [*NPM, "test"]),
    "Прев'ю: збірка": (PAGE, [*NPM, "build:site"]),
}
FIXES = [
    (ROOT, [*PYTHON, "ruff", "check", "--fix", "--quiet", "."]),
    (ROOT, [*PYTHON, "ruff", "format", "--quiet", "."]),
    (ROOT, [*PYTHON, "omyn.contract"]),
    (PAGE, [*NPM, "fix"]),
]


def run(checks: dict[str, tuple[Path, list[str]]]) -> list[str]:
    """Запускає перевірки одночасно, друкує вивід кожної, що не пройшла, і повертає їхні назви."""
    started = {
        name: subprocess.Popen(command, cwd=folder, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        for name, (folder, command) in checks.items()
    }
    failed = []
    for name, process in started.items():
        output = process.communicate()[0].decode(errors="replace")
        print(f"{'✗' if process.returncode else '✓'} {name}")
        if process.returncode:
            failed.append(name)
            print(output)
    return failed


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")  # консоль Windows інакше не покаже ✓ і ✗
    options = set(sys.argv[1:])
    unknown = options - {"--fast", "--fix"}
    if unknown:
        print(f"Невідомі параметри: {', '.join(sorted(unknown))}\n{__doc__}")
        return 2
    if not shutil.which("npm") or not (PAGE / "node_modules").is_dir():
        print("Немає бібліотек сторінки. Постав Node.js 22.12 або новіший і виконай: npm --prefix ui ci")
        return 1
    if "--fix" in options:
        for folder, command in FIXES:
            subprocess.run(command, cwd=folder)

    failed = run(STYLE)
    if "--fast" not in options:
        failed += run(TESTS)
    if failed:
        print(f"Не пройшло: {', '.join(failed)}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
