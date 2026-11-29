"""Run the unchanged AV15 controls in the clean frozen worktree and the extended matrix on the same commit."""
import argparse
from datetime import datetime,timezone
import json
from pathlib import Path
import subprocess
import sys
def utc():return datetime.now(timezone.utc).isoformat()
def run(clean,root,output):
    clean=clean.resolve();root=root.resolve();output=output.resolve()
    def sha(folder):return subprocess.check_output(['git','rev-parse','HEAD'],cwd=folder,text=True).strip()
    cs,rs=sha(clean),sha(root);assert cs==rs
    checks=[('original shifted grip',clean,['node','qa/av15-browser.mjs','--only','contact','--headed','--mute-audio','--jobs','1','--out',str(output/'grip-negative-control')]),
     ('original 64 cases',clean,['node','qa/av15-browser.mjs','--only','matrix','--headed','--mute-audio','--jobs','3','--out',str(output/'classic-final')]),
     ('extended 64 cases',root,[sys.executable,'-u','qa/c20-visual-chrome.py','--group','matrix','--jobs','3','--out',str(output/'extended-final')]),
     ('reconcile 128',root,[sys.executable,'qa/c20-visual-audit.py',str(output),'--classic','classic-final','--extended','extended-final','--report','matrix-audit.json'])]
    rows=[]
    for label,cwd,cmd in checks:
        start=utc();print(start,label,flush=True)
        result=subprocess.run(cmd,cwd=cwd)
        rows.append(dict(name=label,source=rs,startUTC=start,finishUTC=utc(),exitCode=result.returncode,command=cmd,worktree=str(cwd)))
        (output/'final-matrix-jobs.json').write_text(json.dumps(rows,indent=1),encoding='utf8')
        print(rows[-1]['finishUTC'],label,'exit',result.returncode,flush=True)
        if label!='original 64 cases' and result.returncode:raise SystemExit(result.returncode)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('clean',type=Path);p.add_argument('prototype',type=Path);p.add_argument('out',type=Path);a=p.parse_args();run(a.clean,a.prototype,a.out)
