"""Measure first decoded sound and first visible printer sheet against one multiplexed recording."""
from array import array
import argparse
import json
from pathlib import Path
import subprocess
from PIL import Image,ImageDraw,ImageFont


def run(args):
    return subprocess.check_output(args)


def analyze(path):
    video=path/'atlas-study-split.webm'
    recording=json.loads((path/'recording.json').read_bytes())
    clock=recording['captureClock']
    midpoint=(clock['before']+clock['after'])/2
    cues=recording['run']['cues']
    first=next(r for r in cues if r['disposition']=='played')
    printer=next(r for r in cues if r['name']=='printer' and r['disposition']=='played')
    probe=json.loads(run(['ffprobe','-v','error','-show_entries','stream=codec_type,start_time,width,height,sample_rate','-of','json',video]))
    a=next(s for s in probe['streams'] if s['codec_type']=='audio')
    v=next(s for s in probe['streams'] if s['codec_type']=='video')
    samples=array('f')
    samples.frombytes(run(['ffmpeg','-v','error','-i',video,'-map','0:a:0','-ac','2','-ar','48000','-f','f32le','pipe:1']))
    first_bin=None
    for offset in range(0,len(samples)-960,960):
        block=samples[offset:offset+960]
        rms=(sum(n*n for n in block)/len(block))**.5
        if rms>.0005:
            first_bin=offset/2/48000*1000
            break
    assert first_bin is not None
    expected_printer=printer['scheduledMs']-midpoint
    all_pts=run(['ffprobe','-v','error','-select_streams','v:0','-show_entries','frame=best_effort_timestamp_time','-of','csv=p=0',video]).decode().splitlines()
    pts=[float(t.split(',')[0])*1000 for t in all_pts if t.split(',')[0].strip()]
    ids=[i for i,t in enumerate(pts) if abs(t-expected_printer)<=310]
    assert ids
    stage=clock['stage']
    vw,vh=clock['viewport']
    sx=(stage['x']+stage['width']*364/1536)*int(v['width'])/vw
    sy=(stage['y']+stage['height']*577/865)*int(v['height'])/vh
    w,h=162,85
    vf=f'select=between(n\\,{ids[0]}\\,{ids[-1]}),crop={w}:{h}:{round(sx-w/2)}:{round(sy-h/2)}'
    blocks=run(['ffmpeg','-v','error','-threads','1','-i',video,'-vf',vf,'-frames:v',str(len(ids)),'-fps_mode','passthrough','-pix_fmt','rgb24','-f','rawvideo','pipe:1'])
    # Request exact crop alignment for odd height with a subsampled source.
    if len(blocks)==len(ids)*w*(h-1)*3:h-=1
    assert len(blocks)==len(ids)*w*h*3
    out=Image.new('RGB',(w*4,((len(ids)+3)//4)*(h+28)),'#12212a')
    draw=ImageDraw.Draw(out)
    font=ImageFont.truetype('consola.ttf',11)
    frame_times=[]
    for j,i in enumerate(ids):
        x=j%4*w;y=j//4*(h+28)
        at=pts[i];delta=at-expected_printer
        b=blocks[j*w*h*3:(j+1)*w*h*3]
        out.paste(Image.frombytes('RGB',(w,h),b),(x,y+26))
        draw.text((x+2,y),f'video {at/1000:.3f}s #{i}',font=font,fill='white')
        draw.text((x+2,y+12),f'vs printer {delta:+.1f}ms',font=font,fill='#bdd6e5')
        frame_times.append({'frame':i,'ptsMs':at,'relativeToPrinterMs':round(delta,3)})
    out.save(path/'decoded-printer-strip.jpg',quality=94)
    # MediaRecorder packet timestamps and AudioContext scheduling use distinct startup clocks.
    report={'source':recording['run']['run']['sourceCommit'],'mediaSha256':recording['sha256'],
        'captureCallPerfMs':clock,'captureCallWidthMs':clock['after']-clock['before'],
        'firstCueName':first['name'],'firstCueExpectedMs':round(first['scheduledMs']-midpoint,3),
        'firstAboveThreshold10msAudioWindowMs':first_bin,'streamStartMs':float(a.get('start_time',0))*1000,
        'firstPcmWindowMinusFirstCueMs':round(first_bin-(first['scheduledMs']-midpoint),3),
        'firstEncodedAudioWindowOnMuxClockMs':round(first_bin+float(a.get('start_time',0))*1000,3),
        'firstMuxAudioWindowMinusFirstCueMs':round(first_bin+float(a.get('start_time',0))*1000-(first['scheduledMs']-midpoint),3),
        'definition':'Start of first 10 ms window above -66.0 dBFS RMS across two decoded channels; encoder sampling, MediaRecorder startup and device output buffer contribute uncertainty.',
        'printerCueExpectedMs':round(expected_printer,3),'decodedVideoFrames':len(pts),'printerFrameBracket':frame_times}
    (path/'mux-alignment.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
    print(json.dumps({k:v for k,v in report.items() if k not in ('printerFrameBracket','captureCallPerfMs')},indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('path',type=Path)
    analyze(p.parse_args().path)
