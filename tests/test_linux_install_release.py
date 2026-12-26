"""Exercise the Linux installer without changing the host or fetching dependencies."""
from pathlib import Path
import hashlib
import io
import os
import subprocess
import sys
import tarfile

import pytest

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(not sys.platform.startswith('linux'), reason='Linux installer')


def script(file, text):
    file.write_text('#!/bin/bash\n' + text + '\n')
    file.chmod(0o755)


@pytest.fixture
def setup(tmp_path):
    home = tmp_path / 'test home'
    app = home / '.meshctx'
    tools = tmp_path / 'tools'
    for d in [app / 'meshctx-linux', app / 'memories', home / 'bin', tools]:
        d.mkdir(parents=True)
    binary = app / 'meshctx-linux/meshctx'
    binary.write_text('original')
    (home / 'bin/meshctx').write_text('old launcher')
    (app / 'memories/entry').write_text('old memory')
    (app / '.env').write_text('MESHCTX_PORT=41977\nMESHCTX_PASSWORD=fixture\n')
    package = tmp_path / 'release.tar.gz'
    log = tmp_path / 'events'
    log.touch()
    script(tools / 'pgrep', 'echo stop-check >> "$LOG"; exit 1')
    for cmd in ['ss', 'lsof', 'sleep']:
        script(tools / cmd, 'exit 0' if cmd == 'sleep' else 'exit 1')
    script(tools / 'curl', r'''
url="${!#}"
echo "$url" >> "$LOG"
while (( $# )); do
    if [ "$1" = -o ]; then out=$2; shift; fi
    shift
done
case "$url" in
    *.sha256) [ "$MODE" != unavailable ] || exit 22; echo "$SHA  meshctx-linux.tar.gz" >"$out" ;;
    *.tar.gz) [ "$MODE" != missing ] || exit 22; cp "$PACKAGE" "$out" ;;
    *) exit 22 ;;
esac''')
    script(tools / 'mv', r'''
if [ "$MODE" = swap ] && [[ "$*" == *unpack/meshctx-linux* ]]; then exit 1; fi
if [ "$MODE" = launcher ] && [[ "$*" == *'/launcher '* ]]; then exit 1; fi
exec /bin/mv "$@"''')
    def run(mode, local=False):
        with tarfile.open(package, 'w:gz') as tar:
            def put(name, data, perm):
                entry = tarfile.TarInfo('meshctx-linux/' + name)
                entry.size, entry.mode = len(data), perm
                tar.addfile(entry, io.BytesIO(data))
            put('meshctx', b'''#!/bin/bash
echo probe >> "$LOG"
if [ "$MODE" = startup ]; then exit 1; fi
if [ "$MODE" = post ] && [[ "$0" != *"/unpack/"* ]]; then exit 2; fi
if [ "$MODE" = stub ]; then echo 'STUB mode'; fi
mkdir -p "$HOME/.meshctx"
if [ "$MODE" != empty ]; then echo 'key: enc:sample' > "$HOME/.meshctx/config.yaml"; fi
''', 0o644 if mode == 'broken' else 0o755)
            if mode != 'nodocs':
                for name in ['auth.js', 'auth.css', 'profile.html', 'legal-i18n.js', 'getting-started.html']:
                    put('_internal/docs/' + name, b'asset', 0o644)
        sha = hashlib.sha256(package.read_bytes()).hexdigest()
        env = dict(HOME=str(home), PATH=str(tools)+':/usr/bin:/bin', SHELL='/bin/bash',
                   LOG=str(log), MODE=mode, PACKAGE=str(package),
                   SHA='0'*64 if mode == 'mismatch' else sha)
        if local:
            env.update(MESHCTX_PORTABLE_FILE=str(package), MESHCTX_PORTABLE_SHA256=sha)
        result = subprocess.run(['/bin/bash', '-s', '--', '--exact'], cwd=home, env=env,
                                input=(ROOT / 'install.sh').read_text(), text=True,
                                timeout=25, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        assert (app / '.env').read_text() == 'MESHCTX_PORT=41977\nMESHCTX_PASSWORD=fixture\n'
        assert (app / 'memories/entry').read_text() == 'old memory'
        assert not (app / 'config.yaml').exists()
        assert not list(home.glob('.meshctx-install.*'))
        return result, log.read_text()
    return home, binary, run


@pytest.mark.parametrize('mode', ['unavailable','missing','mismatch','broken','nodocs','startup',
                                  'stub','empty','swap','post','launcher'])
def test_failure_preserves_existing_install(setup, mode):
    home, binary, run = setup
    result, log = run(mode)
    assert result.returncode != 0, result.stdout
    assert '/archive/' not in log
    if mode not in ('swap','post','launcher'):
        assert 'stop-check' not in log
    else:
        assert 'stop-check' in log
    assert binary.read_text() == 'original'
    assert (home / 'bin/meshctx').read_text() == 'old launcher'


@pytest.mark.parametrize('local', [True, False])
def test_full_package_before_stop_and_after_replace(setup, local):
    home, binary, run = setup
    result, log = run('good', local)
    assert result.returncode == 0, result.stdout
    assert log.count('probe') == 2
    assert log.index('probe') < log.index('stop-check') < log.rindex('probe')
    assert ('github.com' in log) != local
    assert os.access(binary, os.X_OK)
    assert (home / '.local/bin/meshctx').resolve() == home / 'bin/meshctx'


def test_shared_bin_path_does_not_create_a_symlink_loop(setup):
    home, binary, run = setup
    (home / '.local').mkdir()
    (home / '.local/bin').symlink_to(home / 'bin')
    result, _ = run('good', local=True)
    assert result.returncode == 0, result.stdout
    assert (home / 'bin/meshctx').is_file() and not (home / 'bin/meshctx').is_symlink()


def test_debian_dependency_error_keeps_current_environment(tmp_path):
    old = tmp_path / 'venv.12345678'
    old.mkdir()
    (tmp_path / 'current').symlink_to(old)
    script(tmp_path / 'python3', '''mkdir -p "$3/bin"
printf '#!/bin/bash\nexit 18\n' > "$3/bin/python"
chmod +x "$3/bin/python"''')
    result = subprocess.run(['bash', str(ROOT / 'packaging/deb/setup-runtime'), str(tmp_path),
                             'requirements.txt'], env={'PATH': str(tmp_path)+':/usr/bin:/bin'})
    assert result.returncode == 18
    assert (tmp_path / 'current').resolve() == old and old.exists()
    assert list(tmp_path.glob('venv.*')) == [old]
