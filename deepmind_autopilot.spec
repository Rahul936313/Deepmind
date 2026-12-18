# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for the windowed Windows build.

Build from the project root:

    python -m pip install pyinstaller
    python -m PyInstaller deepmind_autopilot.spec
"""

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

datas = collect_data_files("customtkinter")
hiddenimports = collect_submodules("customtkinter") + [
    "nbformat",
    "nbformat.v4",
    "dotenv",
    "google.genai",
    "google.genai.types",
]

a = Analysis(
    ["run.py"],
    pathex=["."],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="DeepMindAutopilot",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="DeepMindAutopilot",
)
