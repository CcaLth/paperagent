#!/bin/zsh
set -eu
cd "${0:A:h}/.."
tmp="$PWD/.pack"
mkdir -p "$tmp"
swiftc -module-cache-path "$tmp/swift-cache" -O mac/PaperOCR.swift -o "$tmp/PaperOCR"
export PYTHONPYCACHEPREFIX="$tmp/pycache"
.venv/bin/python -m PyInstaller --noconfirm --onedir --name PaperService --workpath "$tmp/build" --distpath "$tmp/out" --specpath "$tmp" --collect-data pptx --collect-data docx --copy-metadata langchain --copy-metadata langchain-core --copy-metadata langgraph --copy-metadata langgraph-checkpoint --copy-metadata langgraph-checkpoint-sqlite --copy-metadata langsmith --hidden-import=langgraph.checkpoint.sqlite --collect-binaries onnxruntime --collect-binaries pymupdf --hidden-import=tokenizers --hidden-import=onnxruntime --exclude-module=torch --exclude-module=matplotlib --exclude-module=tkinter --exclude-module=IPython --exclude-module=scipy --exclude-module=pandas --exclude-module=sympy --exclude-module=pytest --exclude-module=huggingface_hub --exclude-module=onnx --exclude-module=transformers --exclude-module=onnxruntime.tools --exclude-module=onnxruntime.quantization --exclude-module=onnxruntime.transformers --exclude-module=onnxruntime.datasets app_entry.py
# Templates are reached via package/parts/../templates at runtime.
for dir in docx/parts pptx/oxml pptx/parts;do
    mkdir -p "$tmp/out/PaperService/_internal/$dir"
    touch "$tmp/out/PaperService/_internal/$dir/.resource"
done
