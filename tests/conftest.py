import os

# Тести працюють без екрана: вікна створюються, але не показуються.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
