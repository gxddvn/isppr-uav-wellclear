"""
Усі перевірки коду однією командою:

    python check.py          стиль, типи й тести
    python check.py --fast   без тестів, це робить хук перед комітом
    python check.py --fix    спершу виправити стиль і формат
"""

import subprocess
import sys

STYLE = {
    "стиль": ["ruff", "check", "."],
    "формат": ["ruff", "format", "--check", "."],
    "типи": ["mypy"],
}
TESTS = {"тести": ["pytest"]}


def run(checks: dict[str, list[str]]) -> list[str]:
    """Запускає перевірки одночасно, друкує вивід кожної й повертає назви тих, що не пройшли."""
    started = {
        name: subprocess.Popen(
            [sys.executable, "-m", *command], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True
        )
        for name, command in checks.items()
    }
    failed = []
    for name, process in started.items():
        output, _ = process.communicate()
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
    if "--fix" in options:
        subprocess.run([sys.executable, "-m", "ruff", "check", "--fix", "--quiet", "."])
        subprocess.run([sys.executable, "-m", "ruff", "format", "--quiet", "."])

    checks = STYLE if "--fast" in options else STYLE | TESTS
    failed = run(checks)
    if failed:
        print(f"Не пройшло: {', '.join(failed)}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
