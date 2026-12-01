"""Matched before/after frame probe using the real Studio Viewer, no connected desk.
Run: python background-height.py BASELINE_WORKTREE CANDIDATE_WORKTREE EMPTY_EVIDENCE_DIR [--true-floor]"""
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from functools import partial
from threading import Thread
from playwright.sync_api import sync_playwright
import argparse,json
class Handler(SimpleHTTPRequestHandler):
    def log_message(self,*args):pass
    extensions_map={**SimpleHTTPRequestHandler.extensions_map,'.mjs':'text/javascript','.js':'text/javascript'}
CASES=[
 ('office.passer-walking',.39,'[data-colleague="lark"]'),
 ('office.passer-rolling',.39,'[data-colleague="spool"]'),
 ('office.coffee',.39,'[data-colleague]'),
 ('office.boss-awards-0',.61,'[data-colleague="lark"]'),
 ('office.oil-cooler-1',.42,'[data-colleague]'),
 ('office.oil-cooler-2',.67,'[data-colleague="spool"]'),
 ('office.office-showdown-0',.56,'[data-colleague]'),
 ('receiving.bolt-normal',.593,'[data-courier-actor="bolt"]')
]
def run(root,label,browser,out,true_floor):
    http=ThreadingHTTPServer(('127.0.0.1',0),partial(Handler,directory=str(root/'visualizer')))
    Thread(target=http.serve_forever,daemon=True).start()
    page=browser.new_page(viewport={'width':1440,'height':900})
    errors=[];rows={}
    page.on('pageerror',lambda e:errors.append(str(e)))
    try:
      page.goto(f'http://127.0.0.1:{http.server_port}/prototype/index.html?studio=1')
      page.wait_for_function('window.visualizerStudio?.status().ready')
      for key,mark,selector in CASES:
        if true_floor and key.startswith('office.oil'):continue # oil staging has its own paired test
        page.evaluate("(id)=>visualizerStudio.run(id,{sound:false,speed:2,room:'bright',character:'pixel'})",key)
        page.wait_for_function("""({kind,mark,sel})=>{if(!document.querySelector(sel))return false;
          const n=(kind.startsWith('receiving.')?pixelPreview.getReceiving()?.active?.progress:pixelPreview.getLife()?.occurrence?.progress)??0;
          return n>=mark;}""",arg={'kind':key,'mark':mark,'sel':selector},timeout=15000)
        rows[key]=page.evaluate("""(sel)=>[...document.querySelectorAll(sel)].map(a=>{
          const size=a.transform.baseVal.numberOfItems?[...a.transform.baseVal].reduce((m,t)=>m.multiply(t.matrix),new DOMMatrix()):null;
          const bounds=(a.querySelector('[data-colleague-body]')??a).getBoundingClientRect();
          const room=a.closest('[data-layer="office-life"]'), desk=document.querySelector('[data-layer="desk-foreground"]');
          return {who:a.getAttribute('data-colleague')??a.getAttribute('data-courier-actor'),scale:size?.a??null,
           behindDesk:!!(room?.compareDocumentPosition(desk)&Node.DOCUMENT_POSITION_FOLLOWING),
           height:bounds.height,floor:size?.f??null,travel:size?.e??null,
           paper:a.hasAttribute('data-courier-actor')?pixelPreview.getReceiving().active.frame?.paper:null};
        })""",selector)
        print(label,key,rows[key],flush=True)
        page.locator('#workstation').screenshot(path=str(out/(label+'-'+key+'.png')))
        page.evaluate("visualizerStudio.command('stop')")
        assert not page.locator(selector).count(),(key,'still mounted')
      assert not errors,errors
    finally:
      page.close();http.shutdown()
    return rows
parser=argparse.ArgumentParser()
for name in ['base','candidate','out']:parser.add_argument(name,type=Path)
parser.add_argument('--true-floor',action='store_true')
args=parser.parse_args()
base,candidate,out=args.base,args.candidate,args.out
out.mkdir(parents=True,exist_ok=False)
with sync_playwright() as p:
  b=p.chromium.launch(headless=True,args=['--mute-audio'])
  data={label:run(root,label,b,out,args.true_floor) for root,label in [(base,'before'),(candidate,'after')]}
  for key in data['before']:
    for a,c in zip(data['before'][key],data['after'][key],strict=True):
      assert a['who']==c['who'] and c['behindDesk']
      if a['scale']:
        assert abs(c['scale']/a['scale']-1.2)<.0005,(key,a,c)
        if args.true_floor: assert 548<=c['floor']<=552,(key,a,c)
        else: assert abs(c['floor']-a['floor'])<.01,(key,a,c)
      elif c['paper']:
        assert a['paper']['tip']==c['paper']['tip'],(key,a,c)
        assert c['paper']['owner']=='courier',(key,a,c)
  (out/'report.json').write_text(json.dumps(data,indent=2))
  b.close()
