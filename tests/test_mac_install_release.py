"""Exercise the whole Mac bootstrap in a private HOME with mocked OS and network."""
import hashlib
import io
import os
import re
from pathlib import Path
import shutil
import subprocess
import tarfile

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "install-mac.sh"
VERSION = re.search(r'^VERSION="([^"]+)"', SCRIPT.read_text(), re.M)[1]
pytestmark = pytest.mark.skipif(os.name != "posix" or not shutil.which("shasum"),
                                reason="Mac bootstrap needs Bash and shasum")


def stub(path, body):
    path.write_text("#!/bin/bash\n" + body + "\n")
    path.chmod(0o755)


@pytest.fixture
def mac(tmp_path):
    home = tmp_path / "fake mac"
    tools = tmp_path / "tools"
    tools.mkdir()
    (home / ".local/bin").mkdir(parents=True)
    log = tmp_path / "calls"
    log.touch()
    package = tmp_path / "portable.tar.gz"
    code = b'''#!/bin/bash
echo "probe $*" >> "$LOG"
case "$MODE" in
    stub) echo "STUB mode" ;;
    broken) exit 1 ;;
    empty) echo "probe ok" ;;
    *) mkdir -p "$HOME/.meshctx"; echo "key: enc:fixture" >"$HOME/.meshctx/config.yaml" ;;
esac
'''
    with tarfile.open(package, "w:gz") as f:
        info = tarfile.TarInfo("meshctx/meshctx")
        info.size, info.mode = len(code), 0o755
        f.addfile(info, io.BytesIO(code))
    digest = hashlib.sha256(package.read_bytes()).hexdigest()
    stub(tools / "uname", 'if [ "$1" = -m ]; then echo "$ARCH"; else echo Darwin; fi')
    stub(tools / "sw_vers", 'echo 15.4')
    stub(tools / "launchctl", 'echo "launchctl $*" >>"$LOG"; exit 0')
    for x in ("lsof", "pgrep", "git", "wget", "sudo", "nohup"):
        stub(tools / x, 'echo "called '+x+'" >> "$LOG"; exit 1')
    for x in ("sleep", "pip", "ln"):
        stub(tools / x, 'exit 0')
    stub(tools / "curl", r'''
flags="$*"
url="${!#}"
echo "curl $url" >> "$LOG"
while [ $# -gt 0 ]; do
    if [ "$1" = -o ]; then out=$2; shift; fi
    shift
done
case "$url" in
    http://localhost:*/api/health) printf 200 ;;
    */releases/latest) [[ "$flags" == *%{redirect_url}* ]] || exit 22; printf '%s' "https://github.com/LucyAndLuna2023/meshctx/releases/tag/v3.137.23" ;;
    */archive/*) cp "$SOURCE_FIXTURE" "$out" ;;
    */download/*)
        if [[ "$MODE" == noasset && "$url" != *.sha256 ]]; then exit 22; fi
        if [[ "$MODE" = notfound || ("$MODE" = draft && "$url" != */download/v3.137.23/*) ]]; then
            printf 404
            exit 22
        fi
        if [[ "$MODE" = timeout ]]; then printf 000; exit 28; fi
        if [[ "$url" == *.sha256 ]]; then
            if [[ "$MODE" = mismatch ]]; then printf '%064d\n' 0 >"$out"
            else echo "$DIGEST  test.tar.gz" >"$out"; fi
            printf 200
        else
            cp "$PACKAGE" "$out"
        fi ;;
    *) exit 22 ;;
esac''')
    def run(mode="good", arch="arm64", args=(), script=SCRIPT, cwd=None, **extra):
        environ = dict(HOME=str(home), TMPDIR=str(tmp_path), PATH=str(tools)+":/usr/bin:/bin",
                       MODE=mode, PACKAGE=str(package), DIGEST=digest, ARCH=arch, LOG=str(log),
                       PIP_INDEX_URL="https://example.invalid", **extra)
        result = subprocess.run(["bash", str(script), *args], cwd=cwd or tmp_path,
                                env=environ, text=True, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, timeout=45)
        return result.returncode, result.stdout, log.read_text()
    return run, home / ".meshctx", package, digest


@pytest.mark.parametrize("arch,suffix", [("arm64", ""), ("x86_64", "-intel")])
def test_draft_first_install_resolves_stable_and_probes_first(mac, arch, suffix):
    run, root, _, _ = mac
    rc, out, calls = run("draft", arch, cwd=ROOT)
    assert rc == 0, out
    assert f"/v{VERSION}/meshctx-macos-cli{suffix}.tar.gz.sha256" in calls
    assert f"/v3.137.23/meshctx-macos-cli{suffix}.tar.gz" in calls
    assert "Version v3.137.23 (full portable build)" in out
    assert "/archive/" not in calls and "called git" not in calls
    assert calls.index("probe ") < calls.index("launchctl ")
    assert (root / "meshctx/meshctx").is_file()


@pytest.mark.parametrize("mode", ["stub", "broken", "empty", "noasset", "notfound", "mismatch", "timeout"])
def test_fail_before_stopping_old_service(mac, mode):
    run, root, _, _ = mac
    (root / "meshctx").mkdir(parents=True)
    (root / "meshctx/meshctx").write_text("keep")
    rc, out, calls = run(mode)
    assert rc != 0, out
    assert "launchctl" not in calls and "called pgrep" not in calls
    assert "/archive/" not in calls and "/releases/latest" not in calls
    assert (root / "meshctx/meshctx").read_text() == "keep"
    assert not list(root.parent.glob(".meshctx-install.*"))


def test_exact_draft_no_fallback(mac):
    run, root, _, _ = mac
    rc, out, calls = run("draft", args=("--exact",))
    assert rc and "404" in out
    assert "/releases/latest" not in calls and not root.exists()


def test_offline_package_replaces_only_program(mac):
    run, root, package, digest = mac
    (root / "meshctx").mkdir(parents=True)
    (root / ".env").write_text("MESHCTX_PORT=3185\n")
    (root / "memories").mkdir()
    (root / "memories/a").write_text("preserve")
    rc, out, calls = run(MESHCTX_PORTABLE_FILE=str(package), MESHCTX_PORTABLE_SHA256=digest)
    assert rc == 0, out
    assert f"Version v{VERSION} (full portable build)" in out
    assert "github.com" not in calls
    assert (root / "memories/a").read_text() == "preserve"
    assert (root / ".env").read_text() == "MESHCTX_PORT=3185\n"
    assert not list(root.parent.glob(".meshctx-install.*"))


def test_incomplete_local_source_cannot_stop_existing_service(mac):
    run, root, _, _ = mac
    (root.parent / "src").mkdir()
    (root.parent / "src/main.py").touch()
    rc, out, calls = run(args=("--local",), cwd=root.parent)
    assert rc and "Source mode needs authorized" in out
    assert "launchctl" not in calls and not root.exists()


def test_explicit_stable_on_partial_install(mac):
    run, root, _, _ = mac
    root.mkdir()
    rc, out, calls = run("draft", args=("--stable",))
    assert rc == 0, out
    assert "v3.137.23 (full portable build)" in out
    assert "/archive/" not in calls
