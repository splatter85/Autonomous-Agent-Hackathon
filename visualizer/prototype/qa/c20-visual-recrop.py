"""Correct phase-specific camera crops in the four split decodes while retaining original JPEGs and temporal identities."""
import argparse,hashlib,json,runpy
from pathlib import Path
MOD=runpy.run_path(str(Path(__file__).with_name('c20-visual-media.py')))
def do(root):
    target=root/'decoded';archive=root/'decoder-before-phase-focus';archive.mkdir(exist_ok=True);temp=archive/'replacement';temp.mkdir(exist_ok=True);records=[]
    for case in sorted((root/'extended-matrix').glob('*-split-normal')):
        old=target/case.name;saved=archive/case.name
        if saved.is_dir():raise FileExistsError(saved)
        MOD['decode'](case,temp);new=temp/case.name
        a=(old/'frames.json').read_bytes();b=(new/'frames.json').read_bytes()
        oi=json.loads((old/'media.json').read_bytes());ni=json.loads((new/'media.json').read_bytes())
        assert a==b and oi['sourceSHA256']==ni['sourceSHA256'] and oi['cadenceMs']==ni['cadenceMs'],case
        old.rename(saved);new.rename(old);records.append(dict(case=case.name,matchedShots=ni['chronologicalShots'],orderedFrameLedgerSHA256=hashlib.sha256(b).hexdigest(),videoSHA256=ni['sourceSHA256']))
        print('unchanged PTS, frame and state IDs',case.name,len(json.loads(b)),flush=True)
    temp.rmdir()
    (archive/'comparison.json').write_text(json.dumps(records,indent=1),encoding='utf8')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);do(p.parse_args().root)
