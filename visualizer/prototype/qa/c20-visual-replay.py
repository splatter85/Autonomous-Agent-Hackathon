"""Open each saved recording in visible Chrome and replay at native 1.0× speed.

One four-outcome review wall per robot. Each captured event validates real
playback ranges and presented frames alongside the frame-by-frame review sheets.
"""
import argparse
import json
import os
import time
from pathlib import Path
from playwright.sync_api import sync_playwright
CHROME=Path(os.environ['PROGRAMFILES'])/'Google/Chrome/Application/chrome.exe'
def run(root,dest,representative=False,outcomes=False,screen_left=None):
    dest.mkdir(parents=True,exist_ok=False);rows=[]
    with sync_playwright() as d:
        b=d.chromium.launch(executable_path=str(CHROME),headless=False,args=['--mute-audio']+([f'--window-position={screen_left},20','--window-size=900,605'] if screen_left is not None else []))
        try:
            labels=['four-cast-review','four-cast-split','four-cast-local'] if outcomes else (['four-cast-dispatch'] if representative else ['aureus','nexus','atlas','pixel'])
            for cast in labels:
                p=b.new_page(no_viewport=True) if screen_left is not None else b.new_page(viewport={'width':1536,'height':1000},device_scale_factor=1)
                route=cast.removeprefix('four-cast-')
                if screen_left is not None:
                    cdp=p.context.new_cdp_session(p);wid=cdp.send('Browser.getWindowForTarget')['windowId']
                    cdp.send('Browser.setWindowBounds',{'windowId':wid,'bounds':{'left':screen_left,'top':20,'width':900,'height':605}})
                    bounds=cdp.send('Browser.getWindowForTarget')['bounds']
                    if screen_left<0:p.wait_for_function('screen.availLeft<0',polling=100,timeout=3500)
                    area=p.evaluate('()=>[screen.availLeft,screen.availTop,screen.availWidth,screen.availHeight]')
                    if not (area[0]<=bounds['left'] and area[1]<=bounds['top'] and bounds['left']+bounds['width']<=area[0]+area[2] and bounds['top']+bounds['height']<=area[1]+area[3]):raise RuntimeError(('Playback outside selected display',bounds,area))
                else:bounds=None
                media=sorted(root.glob('*-'+route+'-normal/workshop.webm' if cast.startswith('four-cast-') else cast+'-*/workshop.webm'))
                milestones={'review':[3.5,6.5,8.5,10.5,12.0],'split':[4,8,14,18.5,20,26,32,35.5],'local':[4,9,15,20,32,56,64,72,75]}.get(route,[4,10,17,28])
                if len(media)!=4:raise ValueError('Expected four recordings for '+cast)
                # A file:// page and relative source paths allow direct reading
                # of the known recordings without sending them to another host.
                source=dest/(cast+'.html')
                tags=[]
                for item in media:
                    rel=os.path.relpath(item,source.parent).replace('\\','/')
                    tags.append('<figure><figcaption>'+item.parent.name+'</figcaption><video muted controls playsinline preload="auto" src="'+rel+'"></video></figure>')
                source.write_text('<!doctype html><meta charset="utf-8"><title>C20 archived playback</title><style>body{margin:0;background:#182026;color:white;font:15px system-ui;display:grid;grid-template-columns:1fr 1fr}figure{margin:2px}video{width:100%;height:44vh;object-fit:contain;background:#101518}</style>'+''.join(tags),encoding='utf8')
                p.goto(source.resolve().as_uri());p.bring_to_front()
                p.wait_for_function("[...document.querySelectorAll('video')].every(v=>v.readyState>=2)")
                p.evaluate("""async()=>{await Promise.all([...document.querySelectorAll('video')].map(v=>{v.muted=true;v.playbackRate=1;return v.play()}));}""")
                start=time.monotonic();captures=0
                while not p.evaluate("[...document.querySelectorAll('video')].every(v=>v.ended)"):
                    elapsed=time.monotonic()-start
                    if elapsed>180:raise TimeoutError('Media playback did not finish')
                    if captures<len(milestones) and elapsed>=milestones[captures]:
                        p.screenshot(path=dest/f'{cast}-playback-{captures+1}.jpg',type='jpeg',quality=86);captures+=1
                    p.wait_for_timeout(250)
                stats=p.evaluate("""()=>[...document.querySelectorAll('video')].map(v=>({file:v.getAttribute('src'),duration:v.duration,
                   rate:v.playbackRate,ranges:Array.from({length:v.played.length},(_,i)=>[v.played.start(i),v.played.end(i)]),
                   frames:v.getVideoPlaybackQuality().totalVideoFrames,dropped:v.getVideoPlaybackQuality().droppedVideoFrames,ended:v.ended}))""")
                for s in stats:
                    if s['rate']!=1 or not s['ended'] or s['frames']<25 or abs(s['ranges'][-1][1]-s['duration'])>.15:raise AssertionError(s)
                rows.append(dict(cast=cast,wallSeconds=time.monotonic()-start,chrome=b.version,bounds=bounds,streams=stats))
                (dest/'receipt.json').write_text(json.dumps(rows,indent=2),encoding='utf8')
                print(cast,len(stats),'opened, played and ended at 1.0x',flush=True)
                p.close()
        finally:b.close()
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('recordings',type=Path);a.add_argument('output',type=Path);a.add_argument('--representative',action='store_true');a.add_argument('--outcomes',action='store_true');a.add_argument('--screen-left',type=int);v=a.parse_args();run(v.recordings.resolve(),v.output.resolve(),v.representative,v.outcomes,v.screen_left)
