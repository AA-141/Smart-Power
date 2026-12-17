# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller 6 single-file build specification for SmartPower.exe."""
from pathlib import Path
from PyInstaller.utils.hooks import collect_submodules

ROOT = Path(SPECPATH).resolve().parent
SRC = ROOT / "src"
ICON = ROOT / "assets" / "smart_power.ico"
VERSION_FILE = Path(SPECPATH).resolve() / "version_info.txt"

a = Analysis(
    [str(Path(SPECPATH).resolve() / "entrypoint.py")],
    pathex=[str(SRC)],
    binaries=[],
    datas=[],
    hiddenimports=collect_submodules("rich._unicode_data"),
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["PIL", "tkinter"],
    noarchive=False,
    optimize=0,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="SmartPower",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(ICON),
    version=str(VERSION_FILE),
)
