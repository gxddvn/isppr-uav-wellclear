"""Сторінка у вебвікні: віддає їй файли програми й не випускає в інтернет."""

import logging

from PySide6.QtCore import QByteArray, QFile, QIODevice, QObject, QUrl
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtWebEngineCore import (
    QWebEnginePage,
    QWebEngineProfile,
    QWebEngineScript,
    QWebEngineSettings,
    QWebEngineUrlRequestInfo,
    QWebEngineUrlRequestInterceptor,
    QWebEngineUrlRequestJob,
    QWebEngineUrlScheme,
    QWebEngineUrlSchemeHandler,
)

from omyn.data.cities import Cities
from omyn.desktop.page_files import find

logger = logging.getLogger("omyn.page")

SCHEME = "omyn"
HOME = QUrl(f"{SCHEME}://app/")
OWN_SCHEMES = {SCHEME, "blob", "data"}  # blob і data сторінка створює сама, з мережі їх не взяти

Level = QWebEnginePage.JavaScriptConsoleMessageLevel
LEVELS = {
    Level.InfoMessageLevel: logging.INFO,
    Level.WarningMessageLevel: logging.WARNING,
    Level.ErrorMessageLevel: logging.ERROR,
}


def register_scheme() -> None:
    """Повідомити рушію про адреси omyn://. Лише до створення QApplication, пізніше Qt цього не приймає."""
    scheme = QWebEngineUrlScheme(SCHEME.encode())
    scheme.setSyntax(QWebEngineUrlScheme.Syntax.Host)
    flag = QWebEngineUrlScheme.Flag
    scheme.setFlags(flag.SecureScheme | flag.LocalScheme | flag.CorsEnabled | flag.FetchApiAllowed)
    QWebEngineUrlScheme.registerScheme(scheme)


class Files(QWebEngineUrlSchemeHandler):
    """Відповідає на omyn://app/… файлом із теки сторінки, а на omyn://app/cities/… — картою міста."""

    def __init__(self, cities: Cities, parent: QObject) -> None:
        super().__init__(parent)
        self._cities = cities

    def requestStarted(self, job: QWebEngineUrlRequestJob) -> None:
        found = find(job.requestUrl().path(), cities=self._cities)
        if found is None:
            logger.error("Немає файлу сторінки: %s", job.requestUrl().toString())
            job.fail(QWebEngineUrlRequestJob.Error.UrlNotFound)
            return
        path, mime = found
        file = QFile(str(path), job)  # job закриє файл разом із собою
        file.open(QIODevice.OpenModeFlag.ReadOnly)
        job.reply(QByteArray(mime.encode()), file)


class NoInternet(QWebEngineUrlRequestInterceptor):
    """Сторінка не ходить в інтернет. Карти завантажує лише Python, у omyn.data."""

    def interceptRequest(self, info: QWebEngineUrlRequestInfo) -> None:
        if info.requestUrl().scheme() not in OWN_SCHEMES:
            logger.warning("Заборонено адресу %s", info.requestUrl().toString())
            info.block(True)


class Page(QWebEnginePage):
    def __init__(self, program: QObject, cities: Cities, parent: QObject) -> None:
        profile = QWebEngineProfile(parent)  # без імені: між запусками сторінка нічого не зберігає
        self._files = Files(cities, profile)
        self._no_internet = NoInternet(profile)
        profile.installUrlSchemeHandler(SCHEME.encode(), self._files)
        profile.setUrlRequestInterceptor(self._no_internet)
        super().__init__(profile, parent)

        channel = QWebChannel(self)
        channel.registerObject("program", program)
        self.setWebChannel(channel)
        self.scripts().insert(_channel_script())
        self.settings().setAttribute(QWebEngineSettings.WebAttribute.ShowScrollBars, False)

    def acceptNavigationRequest(self, url: QUrl | str, type: QWebEnginePage.NavigationType, isMainFrame: bool) -> bool:
        return QUrl(url).scheme() == SCHEME

    def javaScriptConsoleMessage(
        self, level: QWebEnginePage.JavaScriptConsoleMessageLevel, message: str, line: int, source: str
    ) -> None:
        """Помилки сторінки йдуть у той самий журнал, що й помилки програми."""
        logger.log(LEVELS[level], "%s (%s:%d)", message, source, line)


def _channel_script() -> QWebEngineScript:
    """Бібліотека каналу лежить у самому Qt: у сторінку її вставляє вікно, щоб версії завжди збігалися."""
    file = QFile(":/qtwebchannel/qwebchannel.js")
    if not file.open(QIODevice.OpenModeFlag.ReadOnly):
        raise RuntimeError("У Qt немає qwebchannel.js")
    script = QWebEngineScript()
    script.setName("qwebchannel")
    script.setSourceCode(file.readAll().toStdString())
    script.setInjectionPoint(QWebEngineScript.InjectionPoint.DocumentCreation)
    script.setWorldId(QWebEngineScript.ScriptWorldId.MainWorld)
    return script
