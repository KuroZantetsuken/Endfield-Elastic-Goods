# -*- mode: python ; coding: utf-8 -*-
"""
PyInstaller Specification File

Defines the build configuration for generating the ElasticGoodsOCR executable.
Includes asset bundling, excluded heavy dependencies, and GUI-specific flags.
"""

from PyInstaller.utils.hooks import collect_all

# Bundled assets and resources
datas = [('fonts', 'fonts'), ('icos', 'icos')]
binaries = []
hiddenimports = []

a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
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
    name='ElasticGoodsOCR',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['icos/app.ico'],
)
