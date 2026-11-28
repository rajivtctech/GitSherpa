# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for the single-file Linux and Windows builds (SPEC N-6).

    pyinstaller --clean --noconfirm packaging/gitsherpa.spec

PyInstaller can't cross-compile, so .github/workflows/release.yml runs this on
each target OS. The help TOML files and the icon travel as package data.
"""

import sys
from pathlib import Path

ROOT = Path(SPECPATH).parent  # noqa: F821 (provided by PyInstaller)
WINDOWS = sys.platform == "win32"

datas = [
    (str(ROOT / "gitsherpa" / "help" / "en"), "gitsherpa/help/en"),
    (str(ROOT / "gitsherpa" / "resources"), "gitsherpa/resources"),
]

# Qt modules Sherpa for Git never imports: leaving them out roughly halves the binary.
excludes = [
    "tkinter", "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtWebEngineQuick",
    "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtQuickWidgets", "PySide6.Qt3DCore",
    "PySide6.Qt3DRender", "PySide6.QtCharts", "PySide6.QtDataVisualization", "PySide6.QtMultimedia",
    "PySide6.QtMultimediaWidgets", "PySide6.QtNetwork", "PySide6.QtOpenGL", "PySide6.QtOpenGLWidgets",
    "PySide6.QtPdf", "PySide6.QtPdfWidgets", "PySide6.QtPositioning", "PySide6.QtLocation",
    "PySide6.QtSql", "PySide6.QtSvgWidgets", "PySide6.QtTest", "PySide6.QtBluetooth",
    "PySide6.QtSerialPort", "PySide6.QtSensors", "PySide6.QtWebSockets", "PySide6.QtWebChannel",
    "PySide6.QtDesigner", "PySide6.QtHelp", "PySide6.QtUiTools", "PySide6.QtXml",
    "PySide6.QtConcurrent", "PySide6.QtRemoteObjects", "PySide6.QtScxml", "PySide6.QtStateMachine",
    "PySide6.QtTextToSpeech", "PySide6.QtHttpServer", "PySide6.QtSpatialAudio", "PySide6.QtGraphs",
    "pytest",
]

a = Analysis(  # noqa: F821
    [str(ROOT / "packaging" / "gitsherpa_main.py")],
    pathex=[str(ROOT)],
    datas=datas,
    hiddenimports=["gitsherpa.askpass", "gitsherpa.self_test"],
    excludes=excludes,
    noarchive=False,
)
pyz = PYZ(a.pure)  # noqa: F821

exe = EXE(  # noqa: F821
    pyz, a.scripts, a.binaries, a.datas, [],
    name="gitsherpa",
    # Windows: no console window behind the GUI. --self-test then writes its
    # report to a file, and the askpass mode writes straight to handle 1.
    console=not WINDOWS,
    icon=str(ROOT / "gitsherpa" / "resources" / "gitsherpa.ico"),
    upx=False,  # UPX-packed Qt DLLs have failed to load before
    strip=False,
    runtime_tmpdir=None,
)
