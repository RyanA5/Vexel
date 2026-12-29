# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['app.py'],
    pathex=['.'],
    binaries=[],
    datas=[('1_config.py','.'),('2_wallet.py','.'),('3_mining.py','.'),('4_network.py','.'),('vxl_ledger.py','.'),('vxl_curve.py','.'),('vxl_exchange.py','.'),('verify_startup.py','.')],
    hiddenimports=['1_config', '2_wallet', '3_mining', '4_network', 'vxl_ledger', 'vxl_curve', 'vxl_exchange'],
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
    name='VexelVXL',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
