from pathlib import Path
import json,runpy,sys,time
from playwright.sync_api import sync_playwright
H=Path(__file__).parent;B=runpy.run_path(str(H/'c20-visual-chrome.py'))
out=Path('evidence/c20/visual/blower-native-comparison-49c/playback');out.mkdir(exist_ok=False)
cast=['aureus','nexus','atlas','pixel'];names=['C-3PO','Sonny','Atlas','Pixel']
html='<meta charset=utf-8><style>*{box-sizing:border-box}body{margin:0;background:#182229;color:white;font:15px system-ui;display:grid;grid-template-columns:1fr 1fr;gap:4px}figure{margin:0}video{width:100%;height:40vh;object-fit:contain}</style>'
for c,n in zip(cast,names):html+=f'<figure><figcaption>{n}</figcaption><video muted playsinline preload=auto src="../../blower-native-final-49c/{c}/workshop.webm"></video></figure>'
(out/'four-final.html').write_text(html,encoding='utf8');base='http://127.0.0.1:56024/prototype/evidence/c20/visual/blower-native-comparison-49c/playback/four-final.html'
with sync_playwright() as d:
 b=d.chromium.launch(executable_path=str(B['CHROME']),headless=False,args=['--mute-audio'])
 try:
  ctx=b.new_context(viewport={'width':1600,'height':1000},device_scale_factor=1);p=ctx.new_page();p.goto(base,wait_until='networkidle');p.bring_to_front();proof=runpy.run_path(str(H/'c20-visual-monitor.py'))['place'](b,-1950);p.wait_for_function('[...document.querySelectorAll("video")].every(v=>v.readyState>=3)',polling=100)
  t=time.perf_counter();p.evaluate("async()=>await Promise.all([...document.querySelectorAll('video')].map(v=>v.play()))");rows=[]
  for target in (.85,1.65,2.30,3.05,4.25,5.55,7.05,8.8):
   ms=max(0,round(1000*(t+target-time.perf_counter())));p.wait_for_timeout(ms)
   z=p.evaluate("()=>[...document.querySelectorAll('video')].map(v=>({t:v.currentTime,ended:v.ended,rate:v.playbackRate,muted:v.muted,total:v.getVideoPlaybackQuality().totalVideoFrames,dropped:v.getVideoPlaybackQuality().droppedVideoFrames,played:v.played.length?[v.played.start(0),v.played.end(v.played.length-1)]:[]}))")
   fn=f'play-{target:.2f}.jpg';p.screenshot(path=out/fn,type='jpeg',quality=91);rows.append({'wall':time.perf_counter()-t,'screen':fn,'videos':z,'visible':p.evaluate('document.visibilityState')})
  assert all(v['ended'] and v['rate']==1 and v['muted'] for v in rows[-1]['videos'])
  (out/'receipt.json').write_text(json.dumps({'url':base,'nativeWindow':proof,'cast':cast,'chrome':b.version,'rows':rows},indent=1));print(rows[-1],flush=True)
 finally:b.close()
