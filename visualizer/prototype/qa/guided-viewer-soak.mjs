// Run the exported Viewer, not a DOM imitation or a live desk. Uses Node 22+ built-ins and Chromium.
import assert from 'node:assert/strict';
import {spawn} from 'node:child_process';
import {createHash} from 'node:crypto';
import {createServer} from 'node:http';
import {access, mkdir, mkdtemp, readFile, realpath, rm, writeFile} from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import {setTimeout as sleep} from 'node:timers/promises';

const [packageFolder, evidenceFolder, explicitBrowser] = process.argv.slice(2);
if (!packageFolder || !evidenceFolder) throw Error('Usage: node guided-viewer-soak.mjs EXTRACTED_PACKAGE NEW_EVIDENCE [CHROMIUM_EXE]');
const candidate = path.resolve(packageFolder);
const destination = path.resolve(evidenceFolder);
const relative = path.relative(candidate, destination);
assert.ok(relative && (path.isAbsolute(relative) || relative.startsWith('..'+path.sep)),
  'Keep evidence outside the extracted package.');
const bins = [explicitBrowser, process.env.QA_CHROMIUM, ...[process.env['ProgramFiles(x86)'], process.env.ProgramFiles]
  .filter(Boolean).flatMap(root => ['Microsoft/Edge/Application/msedge.exe', 'Google/Chrome/Application/chrome.exe']
    .map(rel => path.join(root, rel)))].filter(Boolean);
let exe;
for (const file of bins) { try { await access(file); exe = file; break; } catch {} }
assert.ok(exe, 'Provide an installed Chromium path. This test does not install a browser.');
const sha = bytes => createHash('sha256').update(bytes).digest('hex');
const packageMeta = JSON.parse(await readFile(path.join(candidate, 'contest-release.json')));
const viewer = await realpath(path.join(candidate, 'visualizer'));
const metaRaw = await readFile(path.join(viewer, 'viewer-release.json'));
const meta = JSON.parse(metaRaw);
assert.equal(packageMeta.sourceCommit, meta.sourceCommit);
assert.equal(packageMeta.viewerManifestSha256, sha(metaRaw));
assert.deepEqual(JSON.parse(await readFile(path.join(viewer, 'prototype/observation-source.json'))), {enabled:false},
  'Refusing to use a package with a live source.');
await mkdir(destination);
const profile = await mkdtemp(path.join(os.tmpdir(), 'guided-viewer-qa-'));
const files = new Map(), issues = [], summary = [];
const contentTypes = {'.css':'text/css', '.html':'text/html', '.js':'text/javascript', '.json':'application/json',
  '.mjs':'text/javascript', '.mp3':'audio/mpeg', '.png':'image/png', '.webp':'image/webp', '.jpg':'image/jpeg',
  '.jpeg':'image/jpeg', '.svg':'image/svg+xml', '.ico':'image/x-icon'};
const server = createServer(async (req, res) => {
  try {
    const key = decodeURIComponent(new URL(req.url, 'http://127.0.0.1').pathname.slice(1));
    if (req.method !== 'GET' || !Object.hasOwn(meta.files, key) ||
        !/^(assets|prototype)\/[\w./-]+$/.test(key) ||
        key.split('/').some(segment=>!segment || segment==='.' || segment==='..')) {
      res.writeHead(404).end(); return;
    }
    if (!files.has(key)) {
      const source = await realpath(path.join(viewer, key));
      const rel = path.relative(viewer, source);
      assert.ok(rel && !path.isAbsolute(rel) && !rel.startsWith('..'+path.sep),'Viewer member resolves outside its directory.');
      const quoted = meta.files[key], bytes = await readFile(source);
      assert.equal(bytes.length, quoted.bytes);
      assert.equal(sha(bytes), quoted.sha256);
      files.set(key, bytes);
    }
    res.writeHead(200, {'Content-Type':contentTypes[path.extname(key)] ?? 'application/octet-stream',
      'Content-Security-Policy':"default-src 'self'; img-src 'self' blob: data:; style-src 'self' 'unsafe-inline'; media-src 'self' blob:; connect-src 'self'; worker-src 'none'; object-src 'none'"});
    res.end(files.get(key));
  } catch (e) { issues.push(String(e)); res.writeHead(500).end(); }
});
await new Promise((resolve,reject)=>server.once('error', reject).listen(0,'127.0.0.1',resolve));
const url = 'http://127.0.0.1:' + server.address().port;
const child = spawn(exe, ['--headless=new','--remote-debugging-port=0','--remote-debugging-address=127.0.0.1',
  '--user-data-dir='+profile,'--no-first-run','--no-default-browser-check','--disable-extensions',
  '--disable-background-networking','--disable-sync','--no-proxy-server',
  '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1','--autoplay-policy=no-user-gesture-required',
  '--mute-audio','about:blank'], {stdio:'ignore', windowsHide:true});
child.once('error', err=>issues.push(String(err)));

async function retry(fn, timeout=15000) {
  const start=performance.now();
  do { try { const value=await fn(); if(value) return value; } catch (error) { if(performance.now()-start>=timeout-100) throw error; }
    await sleep(55); } while(performance.now()-start<timeout);
  throw new Error('Timed out waiting for isolated Chromium/Viewer.');
}
async function connect() {
  const port = await retry(async()=>Number((await readFile(path.join(profile,'DevToolsActivePort'),'utf8')).split(/\r?\n/)[0]));
  const target = await retry(async()=>(await (await fetch('http://127.0.0.1:'+port+'/json/list')).json()).find(row=>row.type==='page'));
  const ws = new WebSocket(target.webSocketDebuggerUrl);
  await new Promise((resolve,reject)=>{ws.addEventListener('open',resolve,{once:true});ws.addEventListener('error',reject,{once:true});});
  let id=0;
  const pending=new Map();
  ws.addEventListener('message', ({data})=>{
    const msg=JSON.parse(data);
    const request=pending.get(msg.id);
    if(request){pending.delete(msg.id);clearTimeout(request.timer);if(msg.error)request.reject(Error(msg.error.message));else request.resolve(msg.result);}
    if(msg.method==='Runtime.exceptionThrown') issues.push(msg.params.exceptionDetails.exception?.description??msg.params.exceptionDetails.text);
    if(msg.method==='Network.responseReceived'&&msg.params.response.status>=400) {
      const {url,status}=msg.params.response;
      const isOfflineBoundary=status===404 && ['/favicon.ico','/sandbox/state','/work-list.json'].includes(new URL(url).pathname);
      if(!isOfflineBoundary) issues.push(status+' '+url);
    }
  });
  const send=(method,params={})=>new Promise((resolve,reject)=>{
    const n=++id, timer=setTimeout(()=>{pending.delete(n);reject(Error('Timed out: '+method));},30000);
    pending.set(n,{resolve,reject,timer});
    ws.send(JSON.stringify({id:n,method,params}));
  });
  const evaluate=async (fn,...args)=>{
    const result=await send('Runtime.evaluate',{expression:'('+fn.toString()+')(...'+JSON.stringify(args)+')',
      awaitPromise:true,returnByValue:true,userGesture:true});
    if(result.exceptionDetails) throw Error(result.exceptionDetails.exception?.description??result.exceptionDetails.text);
    return result.result.value;
  };
  return {send,evaluate,close:()=>ws.close()};
}

// Accelerate SVG animation frames only, preserving the real browser CSS/layout, SVG and Web Audio.
const clockSource = `{
  let now=performance.now(), raf=[], id=0;
  window.requestAnimationFrame=fn=>{raf.push([++id,fn]);return id;};
  window.cancelAnimationFrame=id=>{raf=raf.filter(([key])=>key!==id);};
  window.qaTick=async(ms, frame=16)=>{
    for(let left=ms;left>0;left-=frame){
      now+=Math.min(left,frame);
      const current=raf;raf=[];
      for(const [,fn] of current)fn(now);
      await Promise.resolve(); await Promise.resolve();
    }
  };
}`;

function readScene(){
  const rect=sel=>{const b=document.querySelector(sel).getBoundingClientRect();return [b.x,b.y,b.width,b.height];};
  const svg=document.querySelector('#workstation'), matrix=svg.getScreenCTM();
  const state=pixelPreview.getState(), motion=pixelPreview.getMotion();
  return {scene:rect('#workstation'),frame:rect('.stage-wrap'),drawer:rect('#work-panel'),
    open:!document.querySelector('#work-panel').hidden, scrollX:document.documentElement.scrollWidth,scrollY,
    viewport:innerWidth, camera:svg.getAttribute('viewBox'),transform:[matrix.a,matrix.d,matrix.e,matrix.f],
    phase:motion.phase, busy:motion.busy, held:Object.keys(motion.held), received:state.received.length,
    completed:state.completed.length, dispatched:state.dispatched.length};
}
function within(reference, actual, tag){
  for(const k of ['scene','frame','transform']) for(let i=0;i<reference[k].length;i++)
    assert.ok(Math.abs(reference[k][i]-actual[k][i])<=1, tag+' '+k+' shifted '+JSON.stringify([reference[k],actual[k]]));
  assert.equal(actual.camera,reference.camera,tag+' changed viewBox');
  assert.equal(actual.scrollY,reference.scrollY,tag+' scrolled the document');
  assert.ok(actual.scrollX<=actual.viewport+1,tag+' has horizontal overflow');
  assert.ok(actual.scene[0]>=0 && actual.scene[0]+actual.scene[2]<=actual.viewport+1,tag+' SVG outside window');
}
const receipt={sourceCommit:meta.sourceCommit,viewerSha256:sha(metaRaw),browser:null,checks:summary,issues,
  source:'manifest-verified static HTML/CSS/SVG/assets; no native window shell, desk or mail',
  qualificationPatch:meta.qualificationPatch??null};
let dom;
try {
  dom=await connect();
  const {send,evaluate}=dom;
  await send('Runtime.enable'); await send('Page.enable'); await send('Network.enable');
  await send('Network.setCacheDisabled',{cacheDisabled:true});
  await send('Page.addScriptToEvaluateOnNewDocument',{source:clockSource});
  receipt.browser=(await send('Browser.getVersion')).product;
  async function load(width,height){
    await send('Emulation.setDeviceMetricsOverride',{width,height,deviceScaleFactor:1,mobile:false});
    const entry=url+'/prototype/index.html?qa='+width;
    await send('Page.navigate',{url:entry});
    await retry(async()=>await evaluate(expected=>location.href===expected&&!!window.pixelPreview&&!!window.qaTick,entry));
    await evaluate(async()=>{
      function field(id,value) {
        const e=document.getElementById(id);
        if(e.type==='checkbox')e.checked=value;else e.value=value;
        e.dispatchEvent(new Event('change',{bubbles:true}));
      }
      for(const id of ['idle-motion','office-life','atmosphere-enabled','auto-rotate','reduced-motion','long-work'])field(id,false);
      field('sample-arrival','email');field('outcome','dispatch');
      pixelPreview.dj.setVolume(0); // ensure soundtrack never contaminates the work sound measurements
      await qaTick(96);
      window.scrollTo(0,0);
    });
  }
  async function screenshot(name){
    const image=Buffer.from((await send('Page.captureScreenshot',{format:'png',fromSurface:true,captureBeyondViewport:false})).data,'base64');
    assert.ok(image.length>10000,name+' appears blank');
    await writeFile(path.join(destination,name+'.png'),image);
    return sha(image);
  }
  for(const [width,height] of [[1280,800],[850,650],[480,650]]){
    await load(width,height);
    const start=await evaluate(readScene);
    assert.ok(start.scene[2]>250 && start.scene[3]>130,'The Viewer did not paint a usable scene.');
    const record={viewport:[width,height],frames:0,prints:0,writes:0,cycles:0,screens:{},layoutFailures:[]};
    summary.push(record);
    const check=(actual,tag)=>{
      try { within(start,actual,tag); } catch(error) {
        if(!record.layoutFailures.some(row=>row.summary===error.message) && record.layoutFailures.length<10)
          record.layoutFailures.push({summary:error.message,scrollY:actual.scrollY});
      }
    };
    const clicked=id=>evaluate(id=>document.getElementById(id).click(),id);
    for(let cycle=0;cycle<3;cycle++){
      await clicked('reset-preview');await clicked('play-cycle');
      let opened=false, printed=false, written=false, finished=false;
      for(let n=0;n<430;n++){
        await evaluate(()=>qaTick(96));
        let actual=await evaluate(readScene);
        check(actual,width+' / '+actual.phase);
        record.frames+=1;
        if(!printed && /intake prints/i.test(actual.phase)){
          printed=true;record.prints++;
          await clicked('inspect-work');opened=true;
          actual=await evaluate(readScene);
          assert.ok(actual.open && actual.drawer[2]>200 && actual.drawer[0]+actual.drawer[2]<=width+1);
          assert.equal(await evaluate(()=>document.activeElement.id),'work-heading','Work heading must receive keyboard focus.');
          check(actual,width+' / print with drawer');
          if(cycle===0)record.screens.print=await screenshot(width+'-print-work-open');
        }
        if(!written && /writing/i.test(actual.phase)){
          written=true;record.writes++;
          assert.ok(opened&&actual.open);
          if(cycle===0)record.screens.writing=await screenshot(width+'-writing-work-open');
          if(cycle===1) {
            await send('Input.dispatchKeyEvent',{type:'rawKeyDown',key:'Escape',code:'Escape',windowsVirtualKeyCode:27});
            await send('Input.dispatchKeyEvent',{type:'keyUp',key:'Escape',code:'Escape',windowsVirtualKeyCode:27});
          } else await clicked(cycle===2?'work-return':'inspect-work');
          opened=false;
          actual=await evaluate(readScene);
          assert.equal(actual.open,false);
          assert.equal(await evaluate(()=>document.activeElement.id),'inspect-work','Closing must restore opener focus.');
          check(actual,width+' / writing after drawer closes');
          if(cycle===0)record.screens.writingAfterClose=await screenshot(width+'-writing-work-closed');
        }
        if(!actual.busy){
          assert.deepEqual([actual.received,actual.completed,actual.dispatched], [1,1,1],
            'A synthetic sample must arrive, complete and dispatch once. Actual phase: '+actual.phase);
          assert.deepEqual(actual.held,[]);
          finished=true;break;
        }
      }
      assert.ok(printed&&written&&finished,'Sample failed to cross print, write and completion.');
      record.cycles++;
    }
  }
  // Run actual Web Audio. A separate meter taps only the work sound bus, not the intentional DJ.
  await load(960,720);
  const audio = await evaluate(async()=>{
    const voice=pixelPreview.sound;
    await voice.setEnabled(true);
    const capture=voice.createCaptureStream();
    if(!capture) throw Error('The browser did not provide a running work-audio graph.');
    const meter=new AudioContext();await meter.resume();
    const input=meter.createMediaStreamSource(capture.stream), analyser=meter.createAnalyser(), sink=meter.createGain();
    analyser.fftSize=1024;sink.gain.value=0;input.connect(analyser).connect(sink).connect(meter.destination);
    const samples=new Float32Array(1024);
    const peak=()=>{analyser.getFloatTimeDomainData(samples);return samples.reduce((v,x)=>Math.max(v,Math.abs(x)),0);};
    const wait=ms=>new Promise(resolve=>setTimeout(resolve,ms));
    try {
      const rows=[];
      for(let cycle=0;cycle<4;cycle++){
        const prior=voice.snapshot().epoch;
        const started=voice.cue('intake',{id:'qa-audio-'+cycle,epoch:prior});
        let heard=0;
        for(let n=0;n<12;n++){await wait(25);heard=Math.max(heard,peak()); if(heard>.001)break;}
        document.getElementById('reset-preview').click();
        const after=voice.snapshot();
        const replay=voice.cue('intake',{id:'qa-stale-'+cycle,epoch:prior});
        await wait(235); // 12 ms release ramp + loopback MediaStream/analysis settling
        let leak=0;
        for(let n=0;n<8;n++){await wait(25);leak=Math.max(leak,peak());}
        rows.push({started,heard,prior,next:after.epoch,active:after.active,replay,leak});
      }
      return rows;
    } finally { capture.release(); await meter.close(); }
  });
  receipt.audio=audio;
  for(const row of audio){
    assert.ok(row.started&&row.heard>.001,'A quiet failure is not successful shutdown: initial cue was not heard.');
    assert.ok(row.next>row.prior);assert.equal(row.active,0);assert.equal(row.replay,false);
    assert.ok(row.leak<.0001,'Work sound carried into a new epoch: '+JSON.stringify(row));
  }
  const layoutFailures=summary.flatMap(r=>r.layoutFailures);
  assert.ok(!layoutFailures.length,'Scene stability failed first at '+layoutFailures[0]?.summary);
  assert.deepEqual(issues,[]);
  receipt.passed=true;
} catch(error) {
  receipt.failed=String(error.stack??error);
  throw error;
} finally {
  receipt.files=Object.fromEntries([...files.entries()].map(([k,v])=>[k,sha(v)]));
  await writeFile(path.join(destination,'receipt.json'),JSON.stringify(receipt,null,2)+'\n');
  if(dom) {
    try { await dom.send('Browser.close'); } catch {}
    dom.close();
  }
  if(child.exitCode===null)child.kill();
  await new Promise(resolve=>{server.close(resolve); server.closeAllConnections();});
  await rm(profile,{recursive:true,force:true,maxRetries:3,retryDelay:200}).catch(()=>{});
}
console.log('Passed',summary.map(x=>x.viewport[0]+'px:'+x.cycles+' cycles').join(', '),'and four Web Audio reset cycles.');
