"""Fetch a pinned multilingual E5 ONNX model. No executable model code."""
from pathlib import Path
import subprocess, hashlib

import os
DIR = Path(os.environ.get('PAPER_DATA_ROOT',Path(__file__).resolve().parent))/'data'/'e5'
REV = '761b726dd34fb83930e26aab4e9ac3899aa1fa78'
FILES = {'tokenizer.json':'0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39',
         'onnx/model_quantized.onnx':'f80102d3f2a1229f387d3c81909990d8945513e347b0eab049f7de3c6f98c193'}

def download():
    DIR.mkdir(exist_ok=True,parents=True)
    for name,expected in FILES.items():
        path=DIR/Path(name).name
        if path.exists() and hashlib.sha256(path.read_bytes()).hexdigest()==expected:
            continue
        temp=path.with_suffix('.part')
        print('下载',name,flush=True)
        subprocess.run(['curl','--retry','2','--max-time','300','-fsSL','--proto','=https','-o',str(temp),
                        'https://huggingface.co/Xenova/multilingual-e5-small/resolve/'+REV+'/'+name],check=True)
        if hashlib.sha256(temp.read_bytes()).hexdigest()!=expected:
            raise ValueError('文件校验失败 '+name)
        temp.replace(path)
        print('SHA-256 校验通过',flush=True)
if __name__=='__main__':download()
