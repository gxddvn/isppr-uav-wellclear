# Як працювати з кодом

## Підготувати середовище

Потрібен Python 3.12.

```bash
python3.12 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
git config core.hooksPath .githooks
```

Якщо є [uv](https://docs.astral.sh/uv/), перші два рядки замінюють `uv venv` і `uv pip install -r requirements-dev.txt`.

## Перевірити зміни

```bash
.venv/bin/python check.py
```

Команда перевіряє стиль і формат (ruff), типи в `core` і `ml` (mypy) і запускає тести (pytest). `check.py --fix` сама виправляє стиль. Хук перед комітом робить те саме без тестів.

Ту саму команду на кожен пуш запускає GitHub Actions (`.github/workflows/ci.yml`).

## Правила

- Коментарі й докстрінги — українською, назви в коді — англійською.
- Розрахунки живуть у `core` і не знають про PyQt та OpenGL. `app` показує їх і передає дії користувача.
- Текст, який бачить користувач, живе лише в `app/texts.py`.
- Пороги, радіуси й швидкості — лише в `core/config.py`, з одиницею виміру.
- Шляхи до файлів — лише в `core/paths.py`, від місця коду, а не від поточної теки.
- Версії пакетів записано точно: прямі — в `requirements*.txt`, решта — в `constraints.txt`.

## Тести

- `tests/scenarios/*.json` і `tests/risk_cases.json` — знімок того, як програма поводиться зараз. Якщо логіку змінено навмисно, перезапиши його командою `python -m tests.golden` і переглянь різницю в git.
- `tests/test_known_bugs.py` — правильна поведінка, якої ще немає. Коли помилку виправлено, прибери з тесту позначку `known_bug`.
- Тести логіки бачать програму через `tests/world.py`, тести вікна й сцени — через `tests/ui.py`.
