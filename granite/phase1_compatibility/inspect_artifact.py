"""Read verified GGUF metadata without loading a model or executing inference."""
import json,struct
from pathlib import Path
from setup_artifacts import ROOT,verify

def inspect(path):
    with path.open('rb') as f:
        def unpack(fmt):
            n=struct.calcsize(fmt);data=f.read(n)
            if len(data)!=n:raise ValueError('Truncated GGUF metadata')
            return struct.unpack(fmt,data)[0]
        def string():
            n=unpack('<Q')
            if n>100_000_000:raise ValueError('Excessive metadata string')
            return f.read(n).decode('utf-8')
        def value(t,retain=True):
            formats={0:'<B',1:'<b',2:'<H',3:'<h',4:'<I',5:'<i',6:'<f',7:'<?',10:'<Q',11:'<q',12:'<d'}
            if t in formats:return unpack(formats[t])
            if t==8:return string()
            if t==9:
                subtype=unpack('<I');count=unpack('<Q')
                if count>10_000_000:raise ValueError('Excessive array')
                if retain:return [value(subtype) for _ in range(count)]
                for _ in range(count):value(subtype,False)
                return {'array_elements':count}
            raise ValueError('Unknown GGUF metadata type '+str(t))
        if f.read(4)!=b'GGUF':raise ValueError('Not GGUF')
        version=unpack('<I');tensors=unpack('<Q');count=unpack('<Q');metadata={}
        for _ in range(count):
            key=string();typ=unpack('<I');keep=not key.startswith('tokenizer.ggml.')
            v=value(typ,keep)
            if keep:metadata[key]=v
        if metadata.get('general.architecture')!='granite':raise ValueError('Wrong architecture; dense granite expected')
        if metadata.get('general.file_type')!=15:raise ValueError('Q4_K_M file type (15) expected')
        if not metadata.get('tokenizer.chat_template'):raise ValueError('Missing embedded chat template')
        return {'gguf_version':version,'tensor_count':tensors,'metadata_count':count,'metadata':metadata,'metadata_bytes_read':f.tell()}
if __name__=='__main__':
    lock=json.loads((ROOT/'artifacts.lock.json').read_text());p=ROOT/'artifacts'/lock['model']['filename'];verify(p,lock['model'])
    print(json.dumps(inspect(p),ensure_ascii=False,indent=2))
