"""Locate the bundled web files without looking in unrelated site-packages."""
import sys
from pathlib import Path

_package = Path(__file__).resolve().parent
ASSET_ROOT = _package / "_assets"
if getattr(sys, "frozen", False):
    ASSET_ROOT = Path(sys._MEIPASS)
elif not ASSET_ROOT.is_dir():
    ASSET_ROOT = _package.parent
