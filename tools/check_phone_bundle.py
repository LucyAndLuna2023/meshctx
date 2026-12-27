"""Check PyInstaller's dependency graph and data files for the phone channel."""
from pathlib import Path
import sys


def check(directory):
    modules = (directory / "PYZ-00.toc").read_text(encoding="utf-8")
    data = (directory / "Analysis-00.toc").read_text(encoding="utf-8")
    for name in ("src.mobile_channel", "segno", "PIL.Image", "psutil", "cryptography.x509",
                 "rapidocr_onnxruntime", "onnxruntime"):
        if repr(name) not in modules:
            raise SystemExit(f"Missing {name} in {directory}")
    for asset in ("cv2", "mobile.js", "mobile.css", "mobile.html", "config.yaml",
                  "ch_PP-OCRv4_det_infer.onnx", "ch_PP-OCRv4_rec_infer.onnx",
                  "ch_ppocr_mobile_v2.0_cls_infer.onnx"):
        if asset not in data:
            raise SystemExit(f"Missing {asset} in {directory}")
    print("PASS: phone channel, pairing, web assets and local OCR models", directory)


if __name__ == "__main__":
    check(Path(sys.argv[1]))
