"""
Усі тексти, які бачить користувач: вікна, меню, кнопки, підказки й повідомлення.

Модуль не залежить від PyQt. Частини у фігурних дужках підставляє той, хто показує текст: TEXT.format(name=…).
"""

# --- загальне ---
APP_TITLE = "Omyn"
ERROR = "Помилка"
SUCCESS = "Успішно"
DONE = "Готово"
JSON_FILTER = "JSON Files (*.json)"
JSON_OR_ANY_FILTER = "JSON Files (*.json);;All Files (*)"

# --- меню ---
MENU_FILE = "Файл"
MENU_NEW_PROJECT = "Новий проєкт"
MENU_OPEN_PROJECT = "Відкрити проєкт…"
MENU_SAVE_PROJECT = "Зберегти проєкт…"
MENU_EXIT = "Вихід"
MENU_VIEW = "Вид"
MENU_TOGGLE_CONSOLE = "Показати/сховати консоль"
MENU_HELP = "Допомога"
MENU_ABOUT = "Про програму"

ABOUT = (
    "<b>Omyn</b><br>ISPPR-UAV-WellClear<br>"
    "Симулятор, який допомагає оператору безпілотника уникати зіткнень.<br><br>"
    'Автор: <a href="https://github.com/gxddvn">gxddvn</a><br>'
    'Код: <a href="https://github.com/gxddvn/isppr-uav-wellclear">github.com/gxddvn/isppr-uav-wellclear</a><br>'
    'Ліцензія коду: <a href="https://www.apache.org/licenses/LICENSE-2.0">Apache 2.0</a><br>'
    "© 2025–2026 gxddvn<br><br>"
    "<b>3D-моделі й карта</b> (ліцензія Apache на них не поширюється)<br>"
    "Літак: "
    '<a href="https://sketchfab.com/3d-models/mwt-f-22-raptor-220f64e56c5a4474a61d3f6c9e6a4cfb">[MWT] F-22 Raptor</a>, '
    'автор xlisov, <a href="https://creativecommons.org/licenses/by-nc/4.0/">CC BY-NC 4.0</a><br>'
    'БПЛА: <a href="https://sketchfab.com/3d-models/uav-e39be240a697462c945e96a9a0f5d9d3">UAV</a>, '
    'автор dread_comrade, <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a><br>'
    'Карта: <a href="https://www.openstreetmap.org/copyright">© OpenStreetMap contributors</a>, ODbL 1.0'
)

# --- проєкт ---
UNSAVED_TITLE = "Незбережені зміни"
UNSAVED_QUESTION = "Зберегти зміни у файл?\nЯкщо не зберегти, їх буде втрачено."
OPEN_PROJECT_TITLE = "Відкрити файл проєкту"
SAVE_PROJECT_TITLE = "Зберегти проєкт"
PROJECT_FILE = "New_Project.json"
PROJECT_LOAD_FAILED = "Не вдалося відкрити проєкт:\n{error}"
PROJECT_SAVE_FAILED = "Не вдалося зберегти проєкт:\n{error}"

# --- вкладки ---
TAB_DISTRICT_HEIGHTS = "Райони"
TAB_MODELS = "Моделі"
TAB_PROPERTIES = "Параметри"
TAB_TEMPLATES = "Шаблони"

# --- рядок стану ---
STATES = {  # ключі — app.scene3d.scene3d.State
    "stopped": "Готово до старту",
    "running": "Політ триває",
    "waiting": "Політ триває, потрібне ваше рішення",
    "paused": "Політ на паузі",
}
STATUS_NEW_PROJECT = "Новий проєкт створено"
STATUS_OPENED = "Відкрито {path}"
STATUS_SAVED = "Проєкт збережено"
STATUS_CONSOLE_HIDDEN = "Консоль приховано"
STATUS_CONSOLE_SHOWN = "Консоль відображено"

# --- консоль ---
CONSOLE = "Консоль:"

# --- симуляція ---
SIMULATION = "Керування симуляцією"
SIMULATION_SPEED = "Швидкість симуляції: ×{factor:.1f}"
CONTROL = "Під час загрози програма"
CONTROL_MODES = {  # ключі — core.flight.Control
    "advise": "лише радить",
    "act": "маневрує сама",
}
CONTROL_HINT = (
    "Лише радить: маневр завжди обирає оператор.\n"
    "Маневрує сама: програма спершу радить, а якщо оператор мовчить {answer:.0f}\u00a0с "
    "(у червоній зоні {in_danger:.0f}\u00a0с), обирає маневр сама."
)
START = "Старт"
PAUSE = "Пауза"
STOP = "Стоп"
EDITING_LOCKED = "Під час польоту сцену не змінити. Спершу натисніть «Стоп»."
START_PROBLEMS = {  # ключі — core.flight.Reason
    "no_uav": "На сцені немає БПЛА, симуляцію не запущено.",
    "not_set_up": "Не всі моделі мають швидкість і висоту!",
    "too_low": (
        "{name} летить занизько: тут потрібно щонайменше {altitude:.0f}\u00a0м. "
        "Це мінімальна висота району й запас {margin:.0f}\u00a0м."
    ),
}

# --- маневри ---
MANEUVERS = {
    "climb": "Підйом",
    "descend": "Спуск",
    "left": "Вліво",
    "right": "Вправо",
}  # ключі — core.maneuvers.Maneuver
LEVELS = {  # ключі — core.risk_model.Level
    "green": "Тривоги немає",
    "yellow": "Жовта зона: {name}",
    "red": "Червона зона: {name}",
}
NOBODY_AROUND = "Поруч нікого немає."
THREAT = "{who}: зараз {distance:.0f}\u00a0м, через {seconds:.0f}\u00a0с буде {closest:.0f}\u00a0м."
THREAT_STAYS = "{who}: зараз {distance:.0f}\u00a0м, ближче не стане."
ALSO_IN_ALARM = "Ще в тривозі: {names}."
ADVICE = "Радимо «{maneuver}»: під час маневру найближче буде {closest:.0f}\u00a0м."
MANEUVER_OPTION = "{name}\n{closest:.0f}\u00a0м, ризик {risk:.0%}"
MANEUVER_IMPOSSIBLE = "{name}\nнемає куди"
PROGRAM_ACTS_IN = "Без відповіді програма маневруватиме сама через {seconds}\u00a0с."
ALSO_WAITING = "Ще чекають на відповідь: {names}."
CHOSEN_BY_OPERATOR = "{name}: обрано «{maneuver}»."
CHOSEN_BY_PROGRAM = "{name}: програма сама обрала «{maneuver}»."

# --- список моделей ---
MODEL_LIST = "Список моделей:"
ADD_UAV = "Додати UAV"
ADD_PLANE = "Додати перешкоду"
ADD_CYLINDER = "Додати циліндр"
ADD_SPHERE = "Додати сферу"
DELETE_MODEL = "Видалити модель"
ADD_UAV_HINT = "Додати безпілотник (UAV) до сцени."
DELETE_MODEL_HINT = "Видалити вибрану модель із сцени"
MODEL_NOT_FOUND = "Модель '{name}' не знайдена у сцені."
NO_MODEL_SELECTED = "Не вибрано жодної моделі."
MODEL_LOAD_FAILED = "Не вдалося завантажити модель «{name}»: {error}"

# --- файли програми ---
LOAD_FAILED_TITLE = "Не все завантажено"
MAP_IMAGE_FAILED = "Не вдалося завантажити картинку карти: {error}"
HEIGHTS_FAILED = "Не вдалося прочитати мінімальні висоти районів, тому всі вони нульові: {error}"
DISTRICTS_FAILED = "Не вдалося завантажити райони, мінімальні висоти не діють: {error}"
DEMO_FAILED = "Не вдалося відкрити демо-сценарій, тому сцена порожня: {error}"
NETWORK_FAILED = "Не вдалося завантажити нейромережу, ризик рахує лише формула: {error}"

# --- чому файл не прочитано ---
FILE_MISSING = "немає файлу {path}"
FILE_NOT_READ = "файл не читається ({error})"
FILE_NOT_JSON = "файл пошкоджено, це не JSON"
FIELD_MISSING = "у файлі немає поля «{field}»"
FILE_BROKEN = "файл пошкоджено або це не той файл"

UNEXPECTED_ERROR = "Сталася непередбачена помилка.\n\n{error}\n\nПодробиці записано в консоль унизу вікна."

# --- параметри ---
SELECTED_MODEL = "Обрана модель: {name}"
NOTHING_SELECTED = "—"
SPEED = "Швидкість, км/год:"
ALTITUDE = "Висота, м:"
APPLY = "Застосувати"
KMH, METRES = "км/год", "м"
NUMBER_ALLOWED = "Потрібне число від 0 до {highest} {unit}."
NUMBER_KEPT = "Лишилося {number}."

# --- мінімальні висоти районів ---
DISTRICT = "Район"
MIN_ALTITUDE = "Мінімальна висота, м"
DISTRICT_PROBLEM = "{district}: {problem}"
MIN_ALTITUDES_HINT = (
    "Висоти умовні, це не справжні обмеження польотів. "
    "До кожної програма додає запас {margin:.0f}\u00a0м і нижче БПЛА не опускає."
)
EXPORT_HEIGHTS = "Експорт висот"
IMPORT_HEIGHTS = "Імпорт висот"
EXPORT_TITLE = "Експорт"
EXPORT_DIALOG_TITLE = "Зберегти мін. висоти"
EXPORT_DONE = "Експортовано успішно"
EXPORT_FAILED = "Не вдалось експортувати: {error}"
IMPORT_TITLE = "Імпорт"
IMPORT_DIALOG_TITLE = "Імпортувати мін. висоти"
IMPORT_DONE = "Імпортовано успішно"
IMPORT_FAILED = "Не вдалося імпортувати файл: {error}"

# --- шаблони ---
TEMPLATES = "Шаблони симуляцій"
LOAD_TEMPLATE = "Завантажити шаблон"
SAVE_TEMPLATE = "Зберегти шаблон"
REFRESH_TEMPLATES = "Оновити список"
NO_TEMPLATES = "— Немає збережених шаблонів —"
TEMPLATE_FILTER = "Template Files (*.json)"
TEMPLATE_SAVED = "Шаблон збережено у:\n{path}"
TEMPLATE_SAVE_FAILED = "Не вдалося зберегти шаблон:\n{error}"
TEMPLATE_FILE_MISSING = "Файл шаблону не знайдено!"
TEMPLATE_LOADED = "Шаблон '{name}' завантажено!"
TEMPLATE_LOAD_FAILED = "Не вдалося завантажити шаблон:\n{error}"
