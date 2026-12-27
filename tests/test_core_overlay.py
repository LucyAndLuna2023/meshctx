"""Installer and packaged product must agree on the public/private boundary."""
from pathlib import Path
import pytest
from scripts.overlay_core import assemble


def test_preserves_real_files_and_refreshes_private_ones(tmp_path):
    public, core = tmp_path/"src/core", tmp_path/"core input"
    public.mkdir(parents=True)
    core.mkdir()
    for filename in ("__init__", "auth_v2", "brain_architecture", "browser_safety", "crypto"):
        (public/f"{filename}.py").write_text("_is_loopback_client = True\n")
        (core/f"{filename}.py").write_text("older_copy = True\n")
    (core/"desktop_tool.py").write_text("version = 1\n")
    (core/"nested").mkdir()
    (core/"nested"/"new.py").write_text("ok = True\n")
    (public/"stub.py").write_text("class _MeshCtxStubProxy: pass\n")
    (core/"stub.py").write_text("stub = False\n")
    assemble(core, public)
    assert (public/"nested"/"new.py").is_file()
    assert (public/"stub.py").read_text() == "stub = False\n"
    (core/"desktop_tool.py").write_text("version = 2\n")
    assemble(core, public)
    assert (public/"desktop_tool.py").read_text() == "version = 2\n"
    for filename in ("__init__", "auth_v2", "brain_architecture", "browser_safety", "crypto"):
        assert (public/f"{filename}.py").read_text() == "_is_loopback_client = True\n"
    (core/"desktop_tool.py").unlink()
    with pytest.raises(ValueError):
        assemble(core, public)


@pytest.mark.parametrize("script", ["install.sh","install.bat","install-mac.sh"])
def test_sources_use_checked_overlay(script):
    assert Path(script).read_bytes() == Path("docs",script).read_bytes()
    assert ("overlay_core.py" if script.endswith(".bat") else "overlay_core.sh") in Path(script).read_text(encoding="utf-8")
