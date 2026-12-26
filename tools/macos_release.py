"""Validate native packages on macOS and promote only a matching successful main build."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import tempfile
import time
import tomllib
import zipfile


ROOT = Path(__file__).resolve().parents[1]
VERSION = tomllib.loads((ROOT / 'pyproject.toml').read_text())['project']['version']
SUFFIXES = {'arm64': '', 'x86_64': '-intel'}


def check(condition, message):
    if not condition:
        raise ValueError(message)


def packages(arch):
    suffix = SUFFIXES[arch]
    return [f'meshctx-macos{suffix}.tar.gz', f'meshctx-macos-cli{suffix}.tar.gz',
            f'meshctx-macos{suffix}.dmg']


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def check_app(app):
    contents = app / 'Contents'
    info = plistlib.loads((contents / 'Info.plist').read_bytes())
    for field in ('CFBundleShortVersionString', 'CFBundleVersion'):
        check(info.get(field) == VERSION, f'{field} must equal {VERSION}')
    for path in ('src/__init__.py', 'src/core/__init__.py'):
        check((contents / 'Resources' / path).read_bytes() == (ROOT / path).read_bytes(),
              'App version file mismatch: ' + path)
    for name in ('auth.js', 'auth.css', 'legal-i18n.js', 'getting-started.html', 'profile.html'):
        resource = contents / 'Resources' / 'docs' / name
        check(resource.is_file() and resource.read_bytes() == (ROOT / 'docs' / name).read_bytes(),
              'Missing or mismatched app resource: ' + name)
    print(f'Verified macOS application {VERSION} at {app}')


def fingerprint(commit):
    check(len(commit) == 40 and all(c in '0123456789abcdef' for c in commit), 'Invalid commit')
    return hashlib.sha256(commit.encode('ascii')).hexdigest()


def write_manifest(arch, core_checkout):
    core = subprocess.check_output(['git', '-C', core_checkout, 'rev-parse', 'HEAD'], text=True).strip()
    files = {name: digest(Path(name)) for name in packages(arch)}
    manifest = {'version': VERSION, 'arch': arch, 'head': os.environ['GITHUB_SHA'],
                'run': int(os.environ['GITHUB_RUN_ID']), 'core': fingerprint(core), 'files': files}
    Path('macos-build.json').write_text(json.dumps(manifest, sort_keys=True) + '\n')


def unpack(archive, dest, arch, head, run, core):
    names = packages(arch)
    with zipfile.ZipFile(archive) as z:
        check(sorted(z.namelist()) == sorted(names + ['macos-build.json']), 'Unexpected archive entries')
        meta = json.loads(z.read('macos-build.json'))
        check(meta['version'] == VERSION and meta['arch'] == arch and meta['head'] == head
              and meta['run'] == run and meta['core'] == core, 'Build inputs do not match this tag')
        check(sorted(meta['files']) == sorted(names), 'Unexpected manifest entries')
        for name in names:
            item = z.getinfo(name)
            check(0 < item.file_size < 1024**3 and not item.is_dir(), 'Invalid artifact size')
            path = dest / name
            with z.open(item) as source, path.open('xb') as target:
                shutil.copyfileobj(source, target)
            sha = digest(path)
            check(sha == meta['files'][name], 'Artifact mismatch: ' + name)
            (dest / (name + '.sha256')).write_text(f'{sha}  {name}\n')


def api(route):
    base = 'repos/' + os.environ['GITHUB_REPOSITORY'] + '/'
    return json.loads(subprocess.check_output(['gh', 'api', base + route], timeout=60))


def select_run(rows, head, repo):
    for run in rows:
        if (run['head_sha'] == head and run['head_branch'] == 'main'
                and run['event'] in ('push', 'workflow_dispatch')
                and run['head_repository']['full_name'] == repo
                and run['path'] == '.github/workflows/build-macos.yml'
                and run['status'] == 'completed' and run['conclusion'] == 'success'):
            return run['id']
    return None


def prepare(directory):
    head = os.environ['GITHUB_SHA']
    repo = os.environ['GITHUB_REPOSITORY']
    tag = 'v' + VERSION
    check(os.environ['GITHUB_REF'] == 'refs/tags/' + tag, 'Mismatched tag')
    check(api('git/ref/tags/' + tag)['object']['sha'] == head, 'Tag moved')
    core = os.environ['CORE_FINGERPRINT']
    for _ in range(45):
        rows = api('actions/workflows/build-macos.yml/runs?branch=main&head_sha=' + head)['workflow_runs']
        run = select_run(rows, head, repo)
        if run:
            break
        time.sleep(20)
    else:
        raise RuntimeError('No successful native build on main for this commit')
    print(f'Verifying native build {run} for {head}', flush=True)
    artifacts = api(f'actions/runs/{run}/artifacts')['artifacts']
    directory.mkdir()
    with tempfile.TemporaryDirectory() as tmp:
        for arch, suffix in SUFFIXES.items():
            item, = [a for a in artifacts if a['name'] == 'meshctx-macos' + suffix and not a['expired']]
            path = Path(tmp) / (arch + '.zip')
            url = f"repos/{repo}/actions/artifacts/{item['id']}/zip"
            with path.open('wb') as stream:
                subprocess.run(['gh', 'api', url], stdout=stream, check=True, timeout=360)
            check(path.stat().st_size == item['size_in_bytes'] and
                  'sha256:' + digest(path) == item['digest'], 'GitHub artifact digest mismatch')
            unpack(path, directory, arch, head, run, core)
            print(f"Verified {arch} native build artifact {item['id']}")
    check(len(list(directory.iterdir())) == 12, 'Incomplete macOS assets')
    # Other platform jobs create the draft. Never create a duplicate or update a published release.
    for _ in range(60):
        releases = [d for d in api('releases?per_page=30') if d['tag_name'] == tag]
        if releases:
            release, = releases
            check(release['draft'] and not release['published_at'], 'Release is already public')
            for existing in release['assets']:
                path = directory / Path(existing['name']).name
                if path.is_file():
                    check(existing['state'] == 'uploaded' and
                          existing['digest'] == 'sha256:' + digest(path), 'Existing asset differs')
            return
        time.sleep(10)
    raise RuntimeError('No draft created by the other platforms')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--check-app', type=Path)
    group.add_argument('--manifest', choices=SUFFIXES)
    group.add_argument('--prepare', type=Path)
    args = parser.parse_args()
    if args.check_app:
        check_app(args.check_app)
    elif args.manifest:
        write_manifest(args.manifest, '/tmp/meshctx-core')
    else:
        prepare(args.prepare)
