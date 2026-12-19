#!/bin/zsh
cd "${0:A:h}"
port=${PAPER_PORT:-8771}
if curl --silent --max-time 3 "http://127.0.0.1:$port/api/catalog" | grep -q '"examples"'; then
    open "http://127.0.0.1:$port/"
    exit 0
fi
if [[ -f .venv/bin/python ]]; then py=.venv/bin/python; else py=python3; fi
if ! "$py" -c "import pymupdf, numpy, tokenizers, onnxruntime, docx, pptx, langchain, langgraph" 2>/dev/null; then
    [[ -x .venv/bin/python ]] || python3 -m venv .venv || exit 1
    .venv/bin/python -m pip install -r requirements.txt || exit 1
    py=.venv/bin/python
fi
if [[ ! -f data/e5/model_quantized.onnx || ! -f data/e5/tokenizer.json ]]; then
    "$py" setup_model.py || echo "本地向量模型缺失，论文问答暂不可用。"
fi
PAPER_PORT="$port" PAPER_OPEN=1 "$py" server.py
