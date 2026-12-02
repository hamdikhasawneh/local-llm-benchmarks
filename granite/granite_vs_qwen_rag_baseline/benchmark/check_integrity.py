"""Read protected baselines and write a new, independent integrity record."""
from support import ROOT,BENCH,load,save,sha
import datetime,urllib.request

def compare(base,files):
    differences=[]
    for name,want in files.items():
        p=base/name
        got=sha(p) if p.is_file() else None
        if got!=want:differences.append({'file':str(p),'expected':want,'actual':got})
    return {'files_checked':len(files),'unchanged':not differences,'differences':differences}

def main():
    original=compare(ROOT.parent.parent,load(ROOT/'provenance/original97.sha256.json'))
    prior=compare(ROOT.parent,load(ROOT/'provenance/prior_experiments.sha256.json'))
    standalone=compare(ROOT,load(BENCH/'provenance/continuation_baseline.json')['files'])
    caches=[compare(__import__('pathlib').Path(m['source_path']),m['files']) for m in load(ROOT/'provenance/local_models.json')]
    pdf=load(ROOT/'provenance/pdf_identity.json')
    services={}
    for name,url in [('ollama','http://127.0.0.1:11434/api/version'),('original_ui','http://127.0.0.1:7860/config'),('granite_ui','http://127.0.0.1:7861/config')]:
        try:
            with urllib.request.urlopen(url,timeout=10) as r:services[name]={'available':r.status==200,'http_status':r.status}
        except Exception as e:services[name]={'available':False,'error':str(e)}
    # pdf identity has its original absolute source path, never copy/modify it here.
    pdfpath=__import__('pathlib').Path(pdf.get('path',pdf.get('source_path','<desktop>/Land Cruiser Manual.pdf')))
    pdfcheck=compare(pdfpath.parent,{pdfpath.name:pdf['sha256']})
    data={'timestamp_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'original97':original,'prior_experiments':prior,'preexisting_standalone':standalone,'original_model_caches':caches,'original_pdf':pdfcheck,'services':services,'all_protected_hashes_unchanged':all(x['unchanged'] for x in [original,prior,standalone,pdfcheck]+caches),'process_policy':'Only experiment-owned UI/runtime/workers were started or stopped; production Ollama and original Gradio were never controlled.'}
    save(BENCH/'INTEGRITY_REPORT.json',data)
    print(data['all_protected_hashes_unchanged'],services)
    if not data['all_protected_hashes_unchanged']:raise SystemExit('PROTECTED FILE DIFFERENCE: inspect report immediately')
if __name__=='__main__':main()
