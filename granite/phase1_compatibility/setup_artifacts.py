"""Explicitly approved official downloads only; never executes binaries."""
import argparse,hashlib,json,urllib.parse,urllib.request,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parent
def sha256(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(8*1024*1024),b''):h.update(block)
    return h.hexdigest()
def verify(path,info):
    if not path.is_file() or path.stat().st_size!=info['size'] or sha256(path)!=info['sha256']:raise RuntimeError('Artifact verification failed: '+str(path))
def main():
    p=argparse.ArgumentParser();p.add_argument('--download-approved',action='store_true');a=p.parse_args()
    lock=json.loads((ROOT/'artifacts.lock.json').read_text())
    if not a.download_approved:p.error('Explicit user approval required; no downloads performed')
    artifacts=ROOT/'artifacts';artifacts.mkdir(exist_ok=True)
    for key in ['runtime','model']:
        info=lock[key];path=artifacts/info['filename']
        if path.exists():verify(path,info);print('Verified existing',key,flush=True);continue
        parsed=urllib.parse.urlparse(info['url'])
        if parsed.scheme!='https' or parsed.hostname not in ('github.com','huggingface.co'):raise RuntimeError('Nonofficial source')
        part=path.with_suffix(path.suffix+'.part');print('Downloading pinned official',key,info['size'],'bytes',flush=True)
        req=urllib.request.Request(info['url'],headers={'User-Agent':'Granite-Phase1'})
        with urllib.request.urlopen(req,timeout=90) as response,part.open('wb') as dst:
            while block:=response.read(8*1024*1024):dst.write(block)
        verify(part,info);part.rename(path);print('SHA-256 verified',key,flush=True)
    target=artifacts/'runtime'
    if not target.exists():
        with zipfile.ZipFile(artifacts/lock['runtime']['filename']) as z:
            for member in z.infolist():
                if not (target/member.filename).resolve().is_relative_to(target.resolve()):raise RuntimeError('Unsafe archive path')
            z.extractall(target)
    hashes={str(p.relative_to(target)):sha256(p) for p in target.rglob('*') if p.is_file()}
    manifest=artifacts/'runtime_files.sha256.json'
    if manifest.exists():
        if json.loads(manifest.read_text())!=hashes:raise RuntimeError('Extracted runtime changed')
    else:manifest.write_text(json.dumps(hashes,indent=2)+'\n')
    print('Artifacts ready. No binary executed; request execution approval separately.',flush=True)
if __name__=='__main__':main()
