"""Test the boundary between a native build and a tag without any GitHub writes."""
import hashlib
import json
import plistlib
import zipfile

import pytest

from tools import macos_release as mac


def test_bundle_versions_and_bundled_code(tmp_path):
    root = tmp_path / 'Contents'
    for name in ('src/__init__.py', 'src/core/__init__.py'):
        target = root / 'Resources' / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((mac.ROOT / name).read_bytes())
    plist = root / 'Info.plist'
    plist.write_bytes(plistlib.dumps({'CFBundleShortVersionString': '0.0.0'}))
    with pytest.raises(ValueError):
        mac.check_app(tmp_path)
    plist.write_bytes(plistlib.dumps({'CFBundleShortVersionString': mac.VERSION}))
    with pytest.raises(ValueError):
        mac.check_app(tmp_path)
    plist.write_bytes(plistlib.dumps({'CFBundleShortVersionString': mac.VERSION, 'CFBundleVersion': mac.VERSION}))
    with pytest.raises(ValueError, match='resource'):
        mac.check_app(tmp_path)
    docs = root / 'Resources/docs'
    docs.mkdir()
    for name in ('auth.js', 'auth.css', 'legal-i18n.js', 'getting-started.html', 'profile.html'):
        (docs / name).write_bytes((mac.ROOT / 'docs' / name).read_bytes())
    mac.check_app(tmp_path)


def test_select_only_completed_trusted_native_run():
    repo = 'org/project'
    row = dict(head_sha='abc', head_branch='main', head_repository={'full_name': repo}, id=70,
               event='push', path='.github/workflows/build-macos.yml', status='completed', conclusion='success')
    for invalid in (dict(head_sha='old'), dict(head_branch='tag'), dict(conclusion='failure'),
                    dict(head_repository={'full_name': 'fork/project'}), dict(event='pull_request'),
                    dict(path='other'), dict(status='in_progress')):
        assert mac.select_run([{**row, **invalid}], 'abc', repo) is None
    assert mac.select_run([row], 'abc', repo) == 70


@pytest.mark.parametrize('arch', ['arm64', 'x86_64'])
@pytest.mark.parametrize('change', ['none', 'head', 'core', 'run', 'version', 'arch', 'bytes', 'extra'])
def test_native_inputs_and_output_hashes(tmp_path, change, arch):
    files = mac.packages(arch)
    archive = tmp_path / 'archive.zip'
    contents = {name: name.encode() for name in files}
    meta = dict(version=mac.VERSION, arch=arch, core='fingerprint', run=5, head='head',
                files={n: hashlib.sha256(b).hexdigest() for n, b in contents.items()})
    if change in ('head', 'core', 'run', 'version', 'arch'):
        meta[change] = 'wrong'
    if change == 'bytes':
        contents[files[0]] = b'changed'
    if change == 'extra':
        contents['other.txt'] = b'extra'
    with zipfile.ZipFile(archive, 'w') as out:
        out.writestr('macos-build.json', json.dumps(meta))
        for name, data in contents.items():
            out.writestr(name, data)
    if change != 'none':
        with pytest.raises(ValueError):
            mac.unpack(archive, tmp_path, arch, 'head', 5, 'fingerprint')
    else:
        mac.unpack(archive, tmp_path, arch, 'head', 5, 'fingerprint')
        for name in files:
            assert (tmp_path / (name + '.sha256')).read_text() == f"{meta['files'][name]}  {name}\n"
