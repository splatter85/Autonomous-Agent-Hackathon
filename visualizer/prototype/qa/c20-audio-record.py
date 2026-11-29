"""Record one simultaneous compositor/stereo case from frozen Git blobs with C20 evidence."""
import argparse
import difflib
import hashlib
import json
import os
import re
import subprocess
from pathlib import Path

QA=Path(__file__).resolve().parent
ROOT=QA.parents[2]
SCRIPT='visualizer/prototype/qa/av15-browser.mjs'
COVERAGE='visualizer/prototype/qa/av15-coverage.js'

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def git(*args):
    return subprocess.check_output(['git',*args],cwd=ROOT)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source',required=True)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    commit=args.source
    assert re.fullmatch('[a-f0-9]{40}',commit)
    assert git('rev-parse',commit+'^{commit}').decode().strip()==commit
    out=args.out.resolve()
    assert out.parent.is_dir() and not out.exists()
    # Local Node imports use this QA file. The HTTP server reads every requested byte from Git.
    dirty=git('diff','--name-only',commit,'--','visualizer').decode().splitlines()
    assert not [name for name in dirty if '/evidence/' not in name and '/work-notes/' not in name and not name.endswith(('.md','.txt'))],dirty
    git('diff','--exit-code',commit,'--',SCRIPT,COVERAGE)
    source=git('show',commit+':'+SCRIPT).decode()
    coverage=git('show',commit+':'+COVERAGE)
    assert not re.search(r'^import ',coverage.decode(),re.M),'Local QA dependency acquired new imports'
    preflight="""const dirty=git(['status','--porcelain','--untracked-files=no','--','visualizer'],{encoding:'utf8'});
if(dirty.trim())throw Error('Commit the visualizer candidate before browser qualification');
const sourceCommit=git(['rev-parse','HEAD'],{encoding:'utf8'}).trim();"""
    assert source.count(preflight)==1
    adapted=source.replace(preflight,"const sourceCommit=process.env.C20_AUDIO_SOURCE;")
    marker="  await resultFile('run-manifest.json',{"
    assert adapted.count(marker)==1
    adapted=adapted.replace(marker,"  await resultFile('served-sources.json',Object.fromEntries([...files].map(([name,bytes])=>[name,hash(bytes)])));\n"+marker)
    start_line="await t.js('avQA.startRecording(864,640)',true);"
    start_timed="""const captureClock=await t.js("(async()=>{const before=performance.now();await avQA.startRecording(864,640);return {before,after:performance.now(),stage:document.querySelector('#workstation').getBoundingClientRect().toJSON(),viewport:[innerWidth,innerHeight]}})()",true);"""
    assert adapted.count(start_line)==1
    adapted=adapted.replace(start_line,start_timed)
    assert adapted.count('...media,stills,skippedCompositorFrames')==1
    adapted=adapted.replace('...media,stills,skippedCompositorFrames','...media,captureClock,stills,skippedCompositorFrames')
    chrome=Path(os.environ['PROGRAMFILES'])/'Google/Chrome/Application/chrome.exe'
    result=subprocess.run(['node','--input-type=module','-','--only','record','--jobs','1','--headed','--mute-audio','--chrome',str(chrome),'--out',str(out)],
        input=adapted.encode(),cwd=QA,env={**os.environ,'C20_AUDIO_SOURCE':commit})
    assert out.is_dir()
    (out/'recorder.patch').write_text(''.join(difflib.unified_diff(source.splitlines(True),adapted.splitlines(True),fromfile=SCRIPT,tofile='C20 record-only runner')),encoding='utf8')
    receipt={'source':commit,'originalRecorderSha256':digest(source.encode()),'adaptedRecorderSha256':digest(adapted.encode()),
        'wrapperSha256':digest(Path(__file__).read_bytes()),'coverageGitSha256':digest(coverage),'coverageWorkingSha256':digest((ROOT/COVERAGE).read_bytes()),
        'excludedWorkingChanges':dirty,'exitCode':result.returncode}
    paths=out/'served-sources.json'
    if paths.is_file():
        served=json.loads(paths.read_text(encoding='utf8'))
        assert all(digest(git('show',commit+':'+name))==value for name,value in served.items())
        receipt['verifiedServedFiles']=len(served)
    file=out/'atlas-study-split.webm'
    if file.is_file():
        receipt['videoSha256']=digest(file.read_bytes())
        recording=json.loads((out/'recording.json').read_text(encoding='utf8'))
        assert receipt['videoSha256']==recording['sha256']
        media=json.loads(subprocess.check_output(['ffprobe','-v','error','-count_frames','-show_entries',
            'stream=codec_name,codec_type,width,height,channels,sample_rate,nb_read_frames,start_time:format=duration,size','-of','json',str(file)]))
        receipt['ffprobe']=media
        video=next(s for s in media['streams'] if s['codec_type']=='video')
        audio=next(s for s in media['streams'] if s['codec_type']=='audio')
        assert video['codec_name']=='vp8' and int(video['nb_read_frames'])>30
        assert audio['codec_name']=='opus' and audio['channels']==2 and audio['sample_rate']=='48000'
        ebu=subprocess.run(['ffmpeg','-hide_banner','-nostats','-i',str(file),'-map','0:a:0','-af','ebur128=peak=true','-f','null','-'],
            stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,text=True,check=True)
        summary=ebu.stderr.rsplit('Summary:',1)[-1]
        receipt['integratedLufs']=float(re.search(r'I:\s*([-\d.]+) LUFS',summary)[1])
        receipt['truePeakDbfs']=float(re.search(r'Peak:\s*([-\d.]+) dBFS',summary)[1])
        receipt['decodedStereoRms']=recording['audio']['rms']
        assert receipt['truePeakDbfs']<0 and receipt['decodedStereoRms']>.0001
    (out/'independent-media.json').write_text(json.dumps(receipt,indent=2)+'\n',encoding='utf8')
    if result.returncode or not paths.is_file() or not file.is_file():raise SystemExit(1)
    print(json.dumps(receipt,indent=2))

if __name__=='__main__':main()
