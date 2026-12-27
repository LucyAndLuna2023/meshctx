"""The three local OCR models and the default reader configuration belong together."""
from PyInstaller.utils.hooks import collect_data_files

datas = collect_data_files("rapidocr_onnxruntime")
models = [src for src, dest in datas if src.endswith(".onnx")]
if len(models) < 3 or not any(src.endswith(".yaml") for src, dest in datas):
    raise RuntimeError("Incomplete offline OCR package")
