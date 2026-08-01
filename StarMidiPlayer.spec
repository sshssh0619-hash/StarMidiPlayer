# -*- mode: python ; coding: utf-8 -*-
"""One-file Windows build definition for StarMidiPlayer."""

from pathlib import Path

from PyInstaller.building.build_main import Analysis, EXE, PYZ

PROJECT = Path(SPECPATH)

analysis = Analysis(
    [str(PROJECT / "gui.py")],
    pathex=[str(PROJECT)],
    binaries=[],
    datas=[(str(PROJECT / "keymap.json"), ".")],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(analysis.pure)

exe = EXE(
    pyz,
    analysis.scripts,
    analysis.binaries,
    analysis.zipfiles,
    analysis.datas,
    [],
    name="StarMidiPlayer",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
)
