"""Запис файлів, після якого на диску або новий файл цілком, або старий."""

import os
from pathlib import Path


def write_whole(path: Path, content: bytes) -> None:
    """Спершу записуємо поруч, а тоді підміняємо: якщо щось піде не так, старий файл лишиться цілим. Кидає OSError."""
    draft = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        with draft.open("wb") as file:
            file.write(content)
            file.flush()
            os.fsync(file.fileno())
        draft.replace(path)
    finally:
        draft.unlink(missing_ok=True)
