ЛІЦЕНЗІЇ
========

Код Omyn: Copyright 2025-2026 gxddvn, Apache License 2.0. Програму зроблено разом із чужими роботами, у кожної своя
ліцензія. Перелік авторів: https://github.com/gxddvn/isppr-uav-wellclear/blob/master/NOTICE

Qt 6.12.1, Qt WebEngine 6.140.0 і PySide6 6.12.1
  © The Qt Company Ltd. та інші автори. Omyn користується ними за умовами GNU Lesser General Public License версії 3,
  без жодних змін. Тексти: LGPL-3.0.txt і GPL-3.0.txt, на яку перша посилається.
  Складники Qt: qt.txt. Складники Qt WebEngine, зокрема Chromium і FFmpeg (LGPL 2.1, LGPL-2.1.txt): qtwebengine.txt.

  Вихідний код саме цих версій, безкоштовно:
    Qt            https://download.qt.io/official_releases/qt/6.12/6.12.1/
    Qt WebEngine  https://download.qt.io/official_releases/qtwebengine/6.140/6.140.0/
    PySide6       https://download.qt.io/official_releases/QtForPython/pyside6/PySide6-6.12.1-src/

  Замінити Qt на свою збірку тієї самої версії можна без нашої участі: це окремі файли, програма бере їх під час запуску.
    Windows: файли Qt6*.dll у теці _internal\PySide6.
    Mac: теки Qt*.framework у Omyn.app/Contents/Frameworks/PySide6/Qt/lib. Після заміни підпиши програму знову:
         codesign --force --deep --sign - Omyn.app
  Або збери Omyn сам, зі своїми бібліотеками: https://github.com/gxddvn/isppr-uav-wellclear/blob/master/CONTRIBUTING.md
  Досліджувати й змінювати ці бібліотеки, зокрема розбирати програму для налагодження своїх змін, дозволено.

Бібліотеки всередині Python, зокрема OpenSSL: python-libraries.txt. У Windows поруч лежать ще файли Microsoft Visual C++
(vcruntime140.dll, msvcp140.dll), їх поширюють за умовами Microsoft Visual Studio.

Решта текстів є в готовій програмі, а в коді лежать разом зі своїми бібліотеками: Python (python.txt), NumPy, pydantic
та їхні складники, сторінка з three.js, React і шрифтами (page.txt).

Карти: © учасники OpenStreetMap, Open Database License 1.0, https://www.openstreetmap.org/copyright


LICENSES
========

The code of Omyn: Copyright 2025-2026 gxddvn, Apache License 2.0. The program is made together with other people's work,
and each part keeps its own license. The authors: https://github.com/gxddvn/isppr-uav-wellclear/blob/master/NOTICE

Qt 6.12.1, Qt WebEngine 6.140.0 and PySide6 6.12.1
  © The Qt Company Ltd. and other contributors. Omyn uses them under the GNU Lesser General Public License version 3,
  unmodified. The texts: LGPL-3.0.txt and GPL-3.0.txt, which the former refers to.
  Parts of Qt: qt.txt. Parts of Qt WebEngine, including Chromium and FFmpeg (LGPL 2.1, LGPL-2.1.txt): qtwebengine.txt.

  The source code of exactly these versions, free of charge:
    Qt            https://download.qt.io/official_releases/qt/6.12/6.12.1/
    Qt WebEngine  https://download.qt.io/official_releases/qtwebengine/6.140/6.140.0/
    PySide6       https://download.qt.io/official_releases/QtForPython/pyside6/PySide6-6.12.1-src/

  You can replace Qt with your own build of the same version without us: these are separate files, loaded at start.
    Windows: the Qt6*.dll files in the folder _internal\PySide6.
    Mac: the Qt*.framework folders in Omyn.app/Contents/Frameworks/PySide6/Qt/lib. Then sign the program again:
         codesign --force --deep --sign - Omyn.app
  Or build Omyn yourself with your own libraries: https://github.com/gxddvn/isppr-uav-wellclear/blob/master/CONTRIBUTING.md
  You may study and modify these libraries, and reverse engineer the program to debug your modifications of them.

The libraries inside Python, including OpenSSL: python-libraries.txt. On Windows there are also files of Microsoft Visual
C++ (vcruntime140.dll, msvcp140.dll), distributed under the terms of Microsoft Visual Studio.

The other texts are in the built program, and in the code they lie next to their libraries: Python (python.txt), NumPy,
pydantic and what they use, the page with three.js, React and the fonts (page.txt).

Maps: © OpenStreetMap contributors, Open Database License 1.0, https://www.openstreetmap.org/copyright
