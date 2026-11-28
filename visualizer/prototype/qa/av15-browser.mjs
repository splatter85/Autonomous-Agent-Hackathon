// Run from the component with Node 22+ and an installed Chrome. No packages.
// node qa/av15-browser.mjs --out /path/to/new/evidence [--jobs 3] [--only matrix|record|edges|repairs|heads|contact]
// Optional CHROME_PATH, or --chrome <path>. All network requests stay on loopback.
import {createServer} from 'node:http';
import {execFileSync,spawn} from 'node:child_process';
import {mkdtemp,mkdir,readFile,writeFile,rm,stat,access,realpath} from 'node:fs/promises';
import path from 'node:path';
import os from 'node:os';
import {fileURLToPath} from 'node:url';
import {createHash,randomUUID} from 'node:crypto';
import {setTimeout as sleep} from 'node:timers/promises';
import {auditReceipts,currentTimingVersion} from './av15-coverage.js';
const here=path.dirname(fileURLToPath(import.meta.url)),root=path.resolve(here,'../..');
const arg=k=>process.argv.includes(k)?process.argv[process.argv.indexOf(k)+1]:undefined;
const id=randomUUID(), timestamp=new Date().toISOString().replace(/[:.]/g,'-');
const outputOption=arg('--out');
if(process.argv.includes('--out')&&(!outputOption||outputOption.startsWith('--')))throw Error('Supply an output directory after --out');
const outputPath=path.resolve(outputOption||path.join(here,'../evidence/qualification-'+timestamp+'-'+id.slice(0,8)));
const gitRoot=path.dirname(root);
const git=(args,options={})=>execFileSync('git',args,{cwd:gitRoot,maxBuffer:32*1024*1024,...options});
const dirty=git(['status','--porcelain','--untracked-files=no','--','visualizer'],{encoding:'utf8'});
if(dirty.trim())throw Error('Commit the visualizer candidate before browser qualification');
const sourceCommit=git(['rev-parse','HEAD'],{encoding:'utf8'}).trim();
const sourceTree=git(['rev-parse',sourceCommit+':visualizer'],{encoding:'utf8'}).trim();
const headed=process.argv.includes('--headed'),muted=process.argv.includes('--mute-audio');
const run={schemaVersion:1,timingVersion:currentTimingVersion,id,sourceCommit,sourceTree,browser:null,headed,muted};
const caseHashes=new Map(), files=new Map();
const hash=bytes=>createHash('sha256').update(bytes).digest('hex');
const jobs=Math.max(1,Math.min(8,Number(arg('--jobs'))||3)),only=arg('--only');
if(process.argv.includes('--only')&&!['matrix','record','edges','repairs','heads','contact'].includes(only))throw Error('Unknown qualification phase: '+only);
const chromeCandidates=[arg('--chrome'),process.env.CHROME_PATH,
  ...['PROGRAMFILES','PROGRAMFILES(X86)','LOCALAPPDATA'].map(v=>process.env[v]&&path.join(process.env[v],'Google/Chrome/Application/chrome.exe')),
  '/usr/lib/chromium/chromium','/usr/bin/google-chrome','/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'];
const chrome=await (async()=>{for(const file of chromeCandidates.filter(Boolean))try{await access(file);return file;}catch{}throw Error('Set CHROME_PATH to an installed Chrome executable');})();
const realEvidence=await realpath(path.join(here,'../evidence'));
const archives=['av15','c13-review-repairs-initial'].map(name=>path.join(realEvidence,name));
const out=path.join(await realpath(path.dirname(outputPath)),path.basename(outputPath));
if(archives.some(archive=>{
  const relative=path.relative(archive,out);
  return relative===''||(!relative.startsWith('..'+path.sep)&&relative!=='..'&&!path.isAbsolute(relative));
}))throw Error('Historical qualification evidence is read-only');
await mkdir(out);
const profile=await mkdtemp(path.join(os.tmpdir(),'av15-chrome-'));
const mime={'.html':'text/html','.js':'text/javascript','.mjs':'text/javascript','.json':'application/json','.css':'text/css','.png':'image/png','.jpeg':'image/jpeg','.jpg':'image/jpeg','.wav':'audio/wav'};
const server=createServer(async(req,res)=>{
  try{
    const route=decodeURIComponent(new URL(req.url,'http://localhost').pathname);
    const file=path.resolve(root,'.'+(route.endsWith('/')?route+'index.html':route));
    if(!file.startsWith(root+path.sep))throw Error();
    const gitPath='visualizer/'+path.relative(root,file).split(path.sep).join('/');
    if(!files.has(gitPath))files.set(gitPath,git(['show',sourceCommit+':'+gitPath],{stdio:['ignore','pipe','ignore']}));
    const bytes=files.get(gitPath);
    res.writeHead(200,{'Content-Type':mime[path.extname(file)]||'application/octet-stream'});res.end(bytes);
  }catch{res.writeHead(404);res.end();}
});
await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
const base='http://127.0.0.1:'+server.address().port+'/prototype/';
const proc=spawn(chrome,[...(headed?[]:['--headless=new']),...(muted?['--mute-audio']:[]),
  '--no-first-run','--no-default-browser-check','--disable-extensions','--disable-dev-shm-usage',
  '--disable-background-timer-throttling','--disable-renderer-backgrounding','--disable-backgrounding-occluded-windows',
  '--remote-debugging-port=0','--user-data-dir='+profile,'--window-size=1080,800',...(process.getuid?.()===0?['--no-sandbox']:[]),'about:blank'],{stdio:'ignore'});
let http,version,browserCDP;
async function resultFile(name,data){
  const bytes=JSON.stringify(data,null,2)+'\n';
  const isCase=name.startsWith('cases/');
  // Edge phases checkpoint their own evolving receipt in this new output directory.
  await writeFile(path.join(out,name),bytes,(isCase||name==='run-manifest.json')?{flag:'wx'}:undefined);
  if(isCase)caseHashes.set(name.slice('cases/'.length),hash(bytes));
}
class Tab {
  constructor(socket){this.ws=socket;this.seq=0;this.pending=new Map();this.listeners=new Map();this.errors=[];
    socket.onmessage=e=>{
      const msg=JSON.parse(e.data);
      if(msg.id){
        const call=this.pending.get(msg.id);if(!call)return;clearTimeout(call.timer);this.pending.delete(msg.id);
        msg.error?call.reject(Error(msg.error.message)):call.resolve(msg.result);
      }else{
        for(const fn of this.listeners.get(msg.method)||[])fn(msg.params);
      }
    };
  }
  listen(name,fn){const group=this.listeners.get(name)||new Set();group.add(fn);this.listeners.set(name,group);return ()=>group.delete(fn);}
  send(method,params={}){
    const id=++this.seq;
    return new Promise((resolve,reject)=>{
      const timer=setTimeout(()=>{this.pending.delete(id);reject(Error(method+' exceeded 130 s'));},130000);
      this.pending.set(id,{resolve,reject,timer});this.ws.send(JSON.stringify({id,method,params}));
    });
  }
  async js(expression,gesture=false){
    const reply=await this.send('Runtime.evaluate',{expression,awaitPromise:true,returnByValue:true,userGesture:gesture});
    if(reply.exceptionDetails)throw Error(reply.exceptionDetails.exception?.description||reply.exceptionDetails.text);
    return reply.result.value;
  }
  async poll(expression,ms=15000){
    const end=Date.now()+ms;
    while(Date.now()<end){if(await this.js(expression))return;await sleep(60);}
    throw Error('Timed out: '+expression);
  }
  async shot(filename){
    const {data}=await this.send('Page.captureScreenshot',{format:'jpeg',quality:86,fromSurface:true});
    await writeFile(path.join(out,filename),Buffer.from(data,'base64'));
  }
  async close(){this.ws.close();await fetch(http+'/json/close/'+this.id).catch(()=>{});}
}
async function openTab({sound=true,intercept}={}){
  // Each worker has its own window so real page-visibility handling remains
  // active even with multiple matrix workers. Background tabs would pause.
  const {targetId}=await browserCDP.send('Target.createTarget',{url:'about:blank',newWindow:true});
  const target={id:targetId,webSocketDebuggerUrl:http.replace('http:','ws:')+'/devtools/page/'+targetId};
  const ws=new WebSocket(target.webSocketDebuggerUrl);
  await new Promise((resolve,reject)=>{ws.onopen=resolve;ws.onerror=reject;});
  const t=new Tab(ws);t.id=target.id;
  t.listen('Runtime.exceptionThrown',e=>t.errors.push(e.exceptionDetails.exception?.description||e.exceptionDetails.text));
  await t.send('Runtime.enable');await t.send('Page.enable');
  await t.send('Emulation.setDeviceMetricsOverride',{width:1080,height:800,deviceScaleFactor:1,mobile:false});
  if(intercept)await intercept(t);
  await t.send('Page.navigate',{url:base});
  await t.poll('Boolean(window.pixelPreview?.sound)');
  await t.js("import('./qa/av15-probe.js').then(m=>{window.avQA=m;})");
  const boot=await t.js('pixelPreview.sound.snapshot()');
  if(boot.enabled||boot.active>0)throw Error('Unexpected sound on load');
  if(sound){
    await t.js("document.querySelector('#sound-toggle').click()",true);
    await t.poll("pixelPreview.sound.snapshot().enabled===true");
  }
  return t;
}
const combinations=[];
for(const robot of ['pixel','nexus','atlas','aureus'])for(const room of ['bright','study'])
  for(const outcome of ['dispatch','local','review','split'])for(const reduced of [false,true])combinations.push({robot,room,outcome,reduced});
function key(c){return [c.robot,c.room,c.outcome,c.reduced?'reduced':'normal'].join('-');}
async function matrix(){
  const pending=[...combinations],rows=[],receipts=[];
  await mkdir(path.join(out,'cases'),{recursive:true});
  async function worker(){
    const t=await openTab();
    try{
      while(pending.length){
        const cfg=pending.shift();let row;
        try{row=await t.js(`avQA.runCase(${JSON.stringify(cfg)})`);row.failures.push(...t.errors.splice(0));}
        catch(e){row={...cfg,failures:[e.message]};}
        row.run=run;
        const name=key(cfg)+'.json';
        await resultFile('cases/'+name,row);
        receipts.push({name,receipt:row});
        rows.push({case:key(cfg),durationMs:row.durationMs,contactError:row.maxRenderedGripErrorPx,frames:row.frames,cues:row.cues?.length,failures:row.failures});
        if(rows.length%8===0)console.log('Matrix',rows.length+'/64',rows.filter(r=>r.failures.length).length,'with findings');
      }
    }finally{await t.close();}
  }
  await Promise.all(Array.from({length:jobs},worker));
  const qualification=auditReceipts(receipts,{run});
  const summary={run,utc:new Date().toISOString(),expected:64,unique:new Set(rows.map(r=>r.case)).size,
    normal:rows.filter(r=>r.case.endsWith('-normal')).length,reduced:rows.filter(r=>r.case.endsWith('-reduced')).length,
    failures:qualification.failures,synchronization:qualification.synchronization,rows:rows.sort((a,b)=>a.case.localeCompare(b.case))};
  await resultFile('matrix.json',summary);
  return summary.failures.length||summary.unique!==64;
}
async function contactControl(){
  const tab=await openTab({sound:false});
  try{
    const outcome=await tab.js('avQA.probeContactControl()');
    outcome.failures.push(...tab.errors);
    await resultFile('rendered-grip-control.json',{run,...outcome});
    console.log('Rendered grip negative control',outcome.clean,outcome.shifted,outcome.restored);
    return outcome.failures.length;
  }finally{await tab.close();}
}
async function record(){
  const t=await openTab();let writing=false,inflight,active=false,skipped=0,stills=0;
  try{
    const config={robot:'atlas',room:'study',outcome:'split',reduced:false};
    await t.js(`avQA.select(${JSON.stringify(config)})`);
    await t.js('avQA.startRecording(864,640)',true);
    const drop=t.listen('Page.screencastFrame',p=>{
      t.send('Page.screencastFrameAck',{sessionId:p.sessionId}).catch(()=>{});
      if(!active||writing){skipped++;return;}
      writing=true;
      inflight=t.js('avQA.paintCompositorFrame('+JSON.stringify(p.data)+')').catch(e=>t.errors.push(e.message)).finally(()=>{writing=false;});
    });
    active=true;
    await t.send('Page.startScreencast',{format:'jpeg',quality:77,maxWidth:864,maxHeight:640,everyNthFrame:2});
    let stopPhotos=false;
    const photoTask=(async()=>{
      const saved=new Set();
      while(!stopPhotos){
        const m=await t.js('pixelPreview.getMotion().phase');
        const item=[['writing','Writing with'],['cap','Setting the cap'],['roll','Folding and rolling'],['insert','Sliding the result'],['outbound','Carrying the closed']].find(([k,s])=>m.startsWith(s)&&!saved.has(k));
        if(item){saved.add(item[0]);await t.shot('atlas-study-'+item[0]+'.jpg');stills++;}
        await sleep(180);
      }
    })();
    let row;
    try{row=await t.js(`avQA.runCase(${JSON.stringify(config)})`);}
    finally{stopPhotos=true;await photoTask;active=false;await t.send('Page.stopScreencast');drop();await inflight;}
    const {base64,...media}=await t.js('avQA.finishRecording()');
    const bytes=Buffer.from(base64,'base64');if(bytes.length!==media.bytes)throw Error('Captured media length mismatch');
    await writeFile(path.join(out,'atlas-study-split.webm'),bytes);
    await t.js("avQA.select({robot:'aureus',room:'bright',outcome:'local',reduced:false})");
    await t.shot('aureus-bright-seated.jpg');
    await t.js("document.querySelector('[data-preset=relaxed]').click()");
    await t.shot('aureus-bright-reclined.jpg');
    row.run=run;
    const failures=[...row.failures,...t.errors];
    if(media.frames<30||media.audio.activeSamples<100||media.audio.peak>=1)failures.push('Recording frame/signal check failed');
    await resultFile('recording.json',{run,utc:new Date().toISOString(),method:'Chrome compositor JPEG frames on a canvas track; post-master Web Audio stereo track; encoded together in Chrome. Decoded signal measured. No physical speaker or human audition.',sha256:createHash('sha256').update(bytes).digest('hex'),...media,stills,skippedCompositorFrames:skipped,run:row,failures});
    console.log('Recording',media.bytes,'bytes;',media.frames,'video frames;',media.audio.peak,'decoded peak;',failures.length,'findings');
    return failures.length;
  }finally{await t.close();}
}
let failures=0;
try{
  let port;
  for(let i=0;i<160&&!port;i++){try{port=(await readFile(path.join(profile,'DevToolsActivePort'),'utf8')).split(/\r?\n/)[0];}catch{await sleep(100);}}
  if(!port)throw Error('Chrome did not provide DevToolsActivePort');
  http='http://127.0.0.1:'+port;version=(await(await fetch(http+'/json/version')).json()).Browser;
  run.browser=version;
  const browserURL=(await(await fetch(http+'/json/version')).json()).webSocketDebuggerUrl;
  const browserWS=new WebSocket(browserURL);
  await new Promise((resolve,reject)=>{browserWS.onopen=resolve;browserWS.onerror=reject;});
  browserCDP=new Tab(browserWS);
  console.log('AV15 browser',version);
  if(!only||only==='record')failures+=await record();
  if(!only||only==='edges'){const {edges}=await import('./av15-edges.mjs');failures+=await edges({openTab,out,resultFile,version,sleep});}
  if(!only||only==='repairs'){const {repairEdges}=await import('./c13-edges.mjs');failures+=await repairEdges({openTab,out,resultFile,version,sleep});}
  if(!only||only==='heads'){const {headEdges}=await import('./c13-head-edges.mjs');failures+=await headEdges({openTab,out,resultFile,version});}
  if(!only||only==='matrix')failures+=Number(await matrix());
  if(!only||only==='contact')failures+=await contactControl();
  await resultFile('run-manifest.json',{
    run,phase:only??'all',failures,cases:Object.fromEntries([...caseHashes].sort(([a],[b])=>a.localeCompare(b)))
  });
  if(failures)process.exitCode=1;
}finally{
  browserCDP?.ws.close();
  if(proc.exitCode===null){const closed=new Promise(r=>proc.once('exit',r));proc.kill();await Promise.race([closed,sleep(2000)]);}
  await new Promise(resolve=>server.close(resolve));
  await rm(profile,{recursive:true,force:true,maxRetries:4,retryDelay:150}).catch(()=>{});
}
