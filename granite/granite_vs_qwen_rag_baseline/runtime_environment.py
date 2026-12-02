"""Process-local isolation; never changes persistent/global system settings."""
import os,tempfile,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent

def configure_environment():
    paths={'TEMP':ROOT/'tmp','TMP':ROOT/'tmp','TMPDIR':ROOT/'tmp','HF_HOME':ROOT/'cache/huggingface','HF_HUB_CACHE':ROOT/'cache/huggingface/hub','HUGGINGFACE_HUB_CACHE':ROOT/'cache/huggingface/hub','TORCH_HOME':ROOT/'cache/torch','TORCHINDUCTOR_CACHE_DIR':ROOT/'cache/torchinductor','XDG_CACHE_HOME':ROOT/'cache/xdg','GRADIO_TEMP_DIR':ROOT/'tmp/gradio','LLAMA_CACHE':ROOT/'cache/llama'}
    for name,path in paths.items():path.mkdir(parents=True,exist_ok=True);os.environ[name]=str(path)
    os.environ.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',HF_HUB_DISABLE_TELEMETRY='1',GRADIO_ANALYTICS_ENABLED='False',PYTHONDONTWRITEBYTECODE='1')
    sys.dont_write_bytecode=True
    tempfile.tempdir=str(ROOT/'tmp')
    return ROOT
