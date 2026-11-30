// Author validation of setup -> IndexedDB -> the real Web Audio transport.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {createServer} from 'node:http';
import {createRequire} from 'node:module';
import {mkdtemp,mkdir,readFile,rm,writeFile} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import path from 'node:path';
import {fileURLToPath} from 'node:url';

const {chromium}=createRequire(import.meta.url)(process.env.PLAYWRIGHT_MODULE || 'playwright');
const root=fileURLToPath(new URL('../',import.meta.url));
const out=path.resolve(process.argv[2]??'evidence/polish-i/audio');
const fixture=await mkdtemp(path.join(tmpdir(),'workshop-i-audio-'));
const files=['music-setup.html','styles.css','c18-dj-setup.mjs','c18-dj-library.mjs','c18-dj-prepare.mjs',
  'automatic-dj-core.mjs','automatic-dj.mjs','music-tags.mjs','music-motion.mjs','performance-beat-grid.mjs'];
const sources={},errors=[];
const bpm=117,offset=.173,duration=37,rate=12000;
function recording(pulsed) {
  const bytes=Buffer.alloc(44+rate*duration*2);
  bytes.write('RIFF');bytes.writeUInt32LE(bytes.length-8,4);bytes.write('WAVEfmt ',8);bytes.writeUInt32LE(16,16);
  bytes.writeUInt16LE(1,20);bytes.writeUInt16LE(1,22);bytes.writeUInt32LE(rate,24);bytes.writeUInt32LE(rate*2,28);
  bytes.writeUInt16LE(2,32);bytes.writeUInt16LE(16,34);bytes.write('data',36);bytes.writeUInt32LE(bytes.length-44,40);
  let seed=9177;
  for(let i=0;i<duration*rate;i++){
    const t=i/rate,beat=(t-offset)*bpm/60,age=t<offset?10:(beat-Math.floor(beat))*60/bpm;
    seed=(Math.imul(seed,1664525)+1013904223)>>>0;
    const noise=seed/4294967296-.5;
    const kick=.51*Math.exp(-age*30)*Math.sin(2*Math.PI*(65*age+.32*(1-Math.exp(-age*20))));
    const snare=Math.floor(beat)%2===1 ? .20*Math.exp(-age*39)*noise : 0;
    const hat=age>30/bpm ? .075*Math.exp(-(age-30/bpm)*63)*noise : 0;
    const pad=.051*Math.sin(t*2*Math.PI*217)+.032*Math.sin(t*2*Math.PI*333);
    bytes.writeInt16LE(Math.round(32767*(pad+(pulsed ? kick+snare+hat : 0))),44+2*i);
  }
  return bytes;
}
const ids={};
for(const [name,pulsed] of [['mix',true],['tone',false]]) {
  const bytes=recording(pulsed);
  ids[name]='local-'+createHash('sha256').update(bytes).digest('base64url');
  await mkdir(path.join(fixture,name));
  await writeFile(path.join(fixture,name,name+'.wav'),bytes);
}
const server=createServer(async(req,res)=>{
  const name=new URL(req.url,'http://localhost').pathname.slice(1);
  if(name==='probe.html') {res.writeHead(200,{'Content-Type':'text/html'}).end('<title>Audio qualification</title><button id="play">Play selected music</button>');return;}
  if(!files.includes(name)){res.writeHead(404).end();return;}
  try{
    const bytes=await readFile(path.join(root,name));
    sources[name]=createHash('sha256').update(bytes).digest('hex');
    const type=name.endsWith('.mjs')?'text/javascript':name.endsWith('.html')?'text/html':'text/css';
    res.writeHead(200,{'Content-Type':type}).end(bytes);
  }catch{res.writeHead(500).end();}
});
await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
const base='http://127.0.0.1:'+server.address().port;
const browser=await chromium.launch({headless:true,args:['--mute-audio','--disable-background-timer-throttling']});
const browserContext=await browser.newContext(),page=await browserContext.newPage();
page.on('pageerror',e=>errors.push(e.message));
async function setupPage() {
  await page.goto(base+'/music-setup.html');
  await page.waitForFunction(()=>!document.querySelector('#save').disabled);
}
async function select(title,name) {
  await page.getByLabel('Choose '+title+' folder',{exact:true}).setInputFiles(path.join(fixture,name));
}
async function save() {
  await page.locator('#save').click();
  await page.waitForFunction(()=>document.querySelector('#message').textContent.startsWith('Saved.'));
}
async function manifest() {
  return page.evaluate(async()=> (await import('./c18-dj-library.mjs')).readLocalDjManifest());
}
async function openPlayer(target, witness=false) {
  await target.goto(base+'/probe.html');
  await target.evaluate(async witness=>{
    const {createAutomaticDj}=await import('./automatic-dj.mjs');
    if(witness){
      const start=AudioBufferSourceNode.prototype.start;
      AudioBufferSourceNode.prototype.start=function(at,offset){
        window.actual={context:this.context,at,offset:offset??0};
        return Reflect.apply(start,this,arguments);
      };
    }
    window.dj=createAutomaticDj();
    document.querySelector('#play').onclick=()=>{dj.setVolume(.32);dj.unlock();dj.start();};
  },witness);
  await target.locator('#play').click();
}
const receipt={browser:browser.version(),platform:process.platform,fixture:{bpm,offset,duration,ids},
  physicalOutput:'Headless browser output muted. Web Audio source, running audio clock and real Web Lock used.'};
try{
  await setupPage();await select('Idle','mix');await select('Country','mix');await save();
  const before=await manifest();assert.equal(before.tracks.length,1);
  await select('Boy Band','mix');await select('K-Pop','tone');
  const high=page.getByRole('group',{name:'Play K-Pop interludes during',exact:true});
  await high.getByLabel('Idle',{exact:true}).uncheck();await high.getByLabel('Work ramping up',{exact:true}).uncheck();
  await save();const stored=await manifest();
  assert.deepEqual(stored.groups,before.groups);assert.deepEqual(stored.country,before.country);
  assert.deepEqual(stored['boy-band'].tracks,[ids.mix]);assert.deepEqual(stored['k-pop'],{tracks:[ids.tone],during:['high']});
  assert.equal(stored.tracks.length,2);
  await setupPage();
  assert.equal(await high.getByLabel('Idle',{exact:true}).isChecked(),false);
  assert.equal(await high.getByLabel('Working hard',{exact:true}).isChecked(),true);
  const persisted=await page.evaluate(async()=>{
    const lib=await import('./c18-dj-library.mjs'),config=await lib.readLocalDjManifest();
    return Promise.all(config.tracks.map(async track=>{
      const bytes=await lib.readLocalDjBytes(track,new AbortController().signal);
      const hashed=new Uint8Array(await crypto.subtle.digest('SHA-256',bytes));
      const computed='local-'+btoa(String.fromCharCode(...hashed)).replaceAll('+','-').replaceAll('/','_').replace(/=+$/,'');
      return {id:track.id,bytes:bytes.length,verified:computed===track.id};
    }));
  });
  assert.ok(persisted.every(x=>x.verified));receipt.storage={rows:stored.tracks.length,persisted,eligibility:stored['k-pop'].during};
  await openPlayer(page,true);
  await page.waitForFunction(()=>window.dj.getPerformancePlayback()?.playing,null,{timeout:10000});
  const samples=[];
  for(let i=0;i<14;i++){
    samples.push(await page.evaluate(()=>({clock:dj.getPerformancePlayback(),country:dj.getAudibleTrack().country,
      sourcePosition:actual.context.currentTime-actual.at+actual.offset})));
    await page.waitForTimeout(90);
  }
  let maxPositionError=0,maxGridError=0;
  for (const {clock,sourcePosition,country} of samples) {
    assert.equal(clock.genre,'boy-band');assert.equal(clock.trackId,ids.mix);assert.equal(country,true);
    assert.equal(clock.deckId,samples[0].clock.deckId);assert.ok(Math.abs(clock.bpm-bpm)<.35 && clock.confidence>=.72);
    maxPositionError=Math.max(maxPositionError,Math.abs(sourcePosition-clock.position));
    const delta=(sourcePosition-offset)*bpm/60-clock.beat;
    maxGridError=Math.max(maxGridError,Math.abs(delta-Math.round(delta))*60/bpm);
  }
  assert.ok(maxPositionError<.012);assert.ok(maxGridError<.033);
  receipt.clock={samples,maxPositionErrorSec:maxPositionError,maxPulseErrorSec:maxGridError};
  await page.evaluate(()=>actual.context.suspend());assert.equal(await page.evaluate(()=>dj.getPerformancePlayback()),null);
  await page.evaluate(()=>actual.context.resume());await page.waitForFunction(()=>dj.getPerformancePlayback()?.playing);
  const other=await browserContext.newPage();await openPlayer(other);
  await other.waitForFunction(()=>dj.getState().status==='other');
  assert.equal(await other.evaluate(()=>dj.getPerformancePlayback()),null);
  await other.evaluate(()=>dj.dispose());await other.close();await page.bringToFront();
  await page.evaluate(()=>dj.setVolume(0));assert.equal(await page.evaluate(()=>dj.getPerformancePlayback()),null);
  await page.evaluate(()=>dj.dispose());
  receipt.invalidated=['suspended AudioContext','second tab waiting on Web Lock','volume zero'];
  await setupPage();await select('Idle','tone');await save();
  await openPlayer(page,true);
  await page.waitForFunction(()=>dj.getAudibleTrack()?.trackId && actual.context.currentTime-actual.at>1.1);
  const weak=await page.evaluate(()=>({audible:dj.getAudibleTrack(),status:dj.getState().status,performance:dj.getPerformancePlayback()}));
  assert.equal(weak.audible.trackId,ids.tone);assert.equal(weak.performance,null);receipt.weak=weak;
  await page.evaluate(()=>dj.dispose());
  assert.deepEqual(errors,[]);receipt.sources=sources;receipt.complete=true;
  await mkdir(out,{recursive:true});await writeFile(path.join(out,'browser-clock.json'),JSON.stringify(receipt,null,2)+'\n');
  console.log(JSON.stringify({complete:true,sourcePositionMs:maxPositionError*1000,pulseErrorMs:maxGridError*1000,samples:samples.length}));
}finally{
  await browser.close();await new Promise(resolve=>server.close(resolve));await rm(fixture,{recursive:true,force:true});
}
