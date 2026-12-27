# Build the onedir macOS app. Set both versions before PyInstaller signs it.
from pathlib import Path
import tomllib

root = Path(SPECPATH).resolve().parents[1]
version = tomllib.loads((root / 'pyproject.toml').read_text())['project']['version']
core = sorted('src.core.' + '.'.join(p.relative_to(root / 'src/core').with_suffix('').parts)
              for p in (root / 'src/core').rglob('*.py') if p.name != '__init__.py')
if len(core) < 100 or 'src.core.desktop_tool' not in core:
    raise SystemExit('Full core required for macOS desktop')
from PyInstaller.utils.hooks import collect_submodules

extra = ['src', 'src.core', 'src.main', 'src.cli', 'yaml', 'openai', 'httpx', 'fastapi',
         'uvicorn', 'jinja2', 'pydantic', 'aiohttp', 'webview', 'cryptography',
         'cryptography.fernet']
data = [('meshctx.yaml', '.'), ('src/__init__.py', 'src'),
        ('src/core/__init__.py', 'src/core'), ('src/i18n_translations.json', 'src'),
        ('templates', 'templates'), ('static', 'static')]
data.extend((f'docs/{name}', 'docs') for name in
            ('auth.js', 'auth.css', 'legal-i18n.js', 'getting-started.html', 'profile.html'))
a = Analysis([str(root / 'meshctx_desktop.py')], pathex=[str(root)],
             datas=[(str(root / src), dest) for src, dest in data],
             hookspath=[str(root / "packaging/hooks")],
             hiddenimports=sorted(set(collect_submodules('src') + core + extra)))
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name='meshctx-desktop', console=False)
coll = COLLECT(exe, a.binaries, a.datas, name='meshctx-desktop')
app = BUNDLE(coll, name='meshctx-desktop.app', icon=str(root / 'logo.icns'),
             bundle_identifier='com.meshctx.desktop', version=version,
             info_plist={'CFBundleShortVersionString': version, 'CFBundleVersion': version})
