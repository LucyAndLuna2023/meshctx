"""Assemble private implementations without reverting newer public code."""
from pathlib import Path
from shutil import copyfile
import sys

MARKERS = ("本文件为 meshctx 开源接口 stub", "meshctx-core required (private repo)",
           "class _MeshCtxStubProxy", "_StubProxy", "meshctx-core (private) NOT installed")
# Refresh private-only files on upgrades even if a previous install left them in place.
EXCLUSIVE = {"brain_wired.py", "desktop_tool.py", "lsp_tool.py", "mcp_gateway.py",
             "obs_integration.py", "patch_generator.py", "ppt_generator.py",
             "spreadsheet_tool.py", "assist_speech.py", "super_brain.py"}


def is_stub(path):
    text = path.read_text(encoding="utf-8")
    return any(marker in text for marker in MARKERS)


def assemble(source, destination):
    if not (source / "desktop_tool.py").is_file():
        raise ValueError("Missing desktop driver in core source")
    if not (destination / "crypto.py").is_file() or is_stub(destination / "crypto.py"):
        raise ValueError("Missing core implementation")
    if "_is_loopback_client" not in (destination / "auth_v2.py").read_text(encoding="utf-8"):
        raise ValueError("Public auth implementation is missing")
    changes = []
    for module in sorted(source.rglob("*.py")):
        relative = module.relative_to(source)
        if relative.as_posix() == "__init__.py":
            continue
        target = destination / relative
        if (module.is_symlink() or not module.resolve().is_relative_to(source.resolve())
                or target.is_symlink() or not target.resolve().is_relative_to(destination.resolve())):
            raise ValueError("Unexpected link in core overlay")
        if not target.exists() or relative.as_posix() in EXCLUSIVE or is_stub(target):
            compile(module.read_bytes(), str(relative), "exec")
            changes.append((module, target))
    for module, target in changes:
        target.parent.mkdir(parents=True, exist_ok=True)
        if module.resolve() != target.resolve():
            copyfile(module, target)
    print("Core overlay complete", len(changes))


if __name__ == "__main__":
    assemble(Path(sys.argv[1]), Path("src/core"))
