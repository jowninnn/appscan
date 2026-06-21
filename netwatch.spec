# -*- mode: python ; coding: utf-8 -*-
# Arquivo de especificação do PyInstaller para o Netwatch

import os

block_cipher = None

# Caminho base do projeto
base_path = os.path.abspath('.')

a = Analysis(
    ['app.py'],
    pathex=[base_path],
    binaries=[],
    datas=[
        ('templates', 'templates'),
        ('static', 'static'),
    ],
    hiddenimports=[
        'flask',
        'flask_sqlalchemy',
        'sqlalchemy',
        'sqlalchemy.sql.default_comparator',
        'jinja2',
        'werkzeug',
        'werkzeug.serving',
        'werkzeug.security',
        'scapy',
        'scapy.all',
        'scapy.layers',
        'scapy.layers.l2',
        'scapy.layers.inet',
        'scapy.modules',
        'scapy.arch',
        'scapy.arch.windows',
        'mac_vendor_lookup',
        'speedtest',
        'database',
        'models',
        'scanner',
        'email.mime.text',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        'tkinter',
        'matplotlib',
        'numpy',
        'PIL',
        'cv2',
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='Netwatch',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=True,  # Mantém console para ver logs do servidor
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='Netwatch',
)
