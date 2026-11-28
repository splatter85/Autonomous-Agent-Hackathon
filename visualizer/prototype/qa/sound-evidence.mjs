// Node 22+ and Chrome/Chromium. Serve only the audition fixture and the actual application sound module on loopback.
// node qa/sound-evidence.mjs [output directory] [chrome executable]
import assert from 'node:assert/strict';
import {spawn} from 'node:child_process';
import {createHash} from 'node:crypto';
import {createServer} from 'node:http';
import {readFile,writeFile,mkdir,mkdtemp,rm,access} from 'node:fs/promises';
import {tmpdir,platform,arch} from 'node:os';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {SOUND_CUES,synthesizeCue,SOUND_GAINS} from '../sound.js';

const here=path.dirname(fileURLToPath(import.meta.url));
const out=path.resolve(process.argv[2]??path.join(here,'../evidence/av11-audio'));
const localSource=path.join(here,'../sound.js');
const hash=bytes=>createHash('sha256').update(bytes).digest('hex');
const pause=ms=>new Promise(resolve=>setTimeout(resolve,ms));
const candidates=[process.argv[3],process.env.CHROME_PATH,process.env.PROGRAMFILES&&path.join(process.env.PROGRAMFILES,'Google/Chrome/Application/chrome.exe'),process.env['PROGRAMFILES(X86)']&&path.join(process.env['PROGRAMFILES(X86)'],'Microsoft/Edge/Application/msedge.exe'),'/usr/bin/chromium','/usr/bin/google-chrome','/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'];
let chrome;for(const p of candidates.filter(Boolean)){try{await access(p);chrome=p;break;}catch{}}
assert.ok(chrome,'Supply your installed Chrome/Chromium executable as the second argument');
const source=await readFile(localSource);
const fixture=`<!doctype html><html lang="en"><title>Workshop sound audition</title><button id="listen">Enable workshop sound</button><script type="module">import {createWorkshopSound,cueVariant} from '/sound.js';window.sound=createWorkshopSound();window.cueVariant=cueVariant;document.querySelector('button').onclick=async()=>{await sound.setEnabled(true);};</script></html>`;
const server=createServer((req,res)=>{
  if(req.url==='/sound.js'){res.writeHead(200,{'Content-Type':'text/javascript; charset=utf-8'});res.end(source);}
  else if(req.url==='/'){res.writeHead(200,{'Content-Type':'text/html; charset=utf-8'});res.end(fixture);}
  else {res.writeHead(404);res.end();}
});
await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
const origin='http://127.0.0.1:'+server.address().port;
const profile=await mkdtemp(path.join(tmpdir(),'workshop-audition-'));
const browser=spawn(chrome,['--headless=new','--disable-dev-shm-usage','--disable-extensions','--no-first-run','--remote-debugging-port=0','--user-data-dir='+profile,origin],{stdio:'ignore'});
const exit=new Promise(resolve=>browser.once('exit',resolve));
let socket;
function encodeWav(samples,rate) {
  const wav=Buffer.alloc(44+samples.length*2); wav.write('RIFF');wav.writeUInt32LE(wav.length-8,4);wav.write('WAVEfmt ',8);
  wav.writeUInt32LE(16,16);wav.writeUInt16LE(1,20);wav.writeUInt16LE(1,22);wav.writeUInt32LE(rate,24);wav.writeUInt32LE(rate*2,28);
  wav.writeUInt16LE(2,32);wav.writeUInt16LE(16,34);wav.write('data',36);wav.writeUInt32LE(samples.length*2,40);
  for(let i=0;i<samples.length;i++) wav.writeInt16LE(Math.round(Math.max(-1,Math.min(1,samples[i]))*32767),44+i*2);
  return wav;
}
try {
  let port;
  for(let i=0;i<160&&!port;i++){if(browser.exitCode!==null)throw Error('Chrome exited before startup, code '+browser.exitCode);try{port=Number((await readFile(path.join(profile,'DevToolsActivePort'),'utf8')).split('\n')[0]);}catch{}if(!port)await pause(50);}
  assert.ok(port,'Browser did not publish its isolated debugging port');
  const targets=await(await fetch('http://127.0.0.1:'+port+'/json/list')).json();
  const page=targets.find(t=>t.type==='page'&&t.url.startsWith(origin));assert.ok(page,'Audition page was not opened');
  socket=new WebSocket(page.webSocketDebuggerUrl);
  await new Promise((resolve,reject)=>{socket.onopen=resolve;socket.onerror=reject;});
  let serial=0;const pending=new Map();socket.onmessage=({data})=>{const msg=JSON.parse(data);if(pending.has(msg.id)){const {resolve,reject}=pending.get(msg.id);pending.delete(msg.id);if(msg.error)reject(Error(msg.error.message));else resolve(msg.result);}};
  function call(method,params={}){return new Promise((resolve,reject)=>{const id=++serial;pending.set(id,{resolve,reject});socket.send(JSON.stringify({id,method,params}));});}
  async function evaluate(expression){const answer=await call('Runtime.evaluate',{expression,awaitPromise:true,returnByValue:true});if(answer.exceptionDetails)throw Error(answer.exceptionDetails.exception?.description??answer.exceptionDetails.text);return answer.result.value;}
  for(let i=0;i<100&&!await evaluate('!!window.sound');i++)await pause(50);
  assert.equal(await evaluate('sound.snapshot().context'),'unopened');
  const point=await evaluate('(()=>{const r=document.querySelector("button").getBoundingClientRect();return{x:r.x+r.width/2,y:r.y+r.height/2};})()');
  for(const type of ['mousePressed','mouseReleased'])await call('Input.dispatchMouseEvent',{type,...point,button:'left',clickCount:1});
  for(let i=0;i<80&&!await evaluate('sound.snapshot().context==="running"');i++)await pause(50);
  assert.equal(await evaluate('sound.snapshot().context'),'running');
  const result=await evaluate(`(async()=>{
    const capture=sound.createCaptureStream();const mimeType='audio/webm;codecs=opus';const recorder=new MediaRecorder(capture.stream,{mimeType,audioBitsPerSecond:160000});
    const blobs=[],stop=new Promise(resolve=>{recorder.ondataavailable=e=>blobs.push(e.data);recorder.onstop=resolve;});
    const pause=ms=>new Promise(resolve=>setTimeout(resolve,ms));
    const cues=[['intake',100,450,1850],['impact',430,430,440],['scanner',410,410,440],['printer',420,420,875],['paper',710,710,415],['roll',700,700,1040],['pen',775,775,330],['nib',740,740,335],['servo',700,700,540],['thought',750,750,900],['hum',750,750,1035],['outlet',1100,1490,2060],['director',768,768,740],['continuity',768,768,740]];
    recorder.start();const origin=performance.now();await pause(240);let index=0;const trials=[];
    const plan=[];for(let variant=0;variant<4;variant++)for(const c of cues)plan.push([...c,variant,'pixel']);
    for(const character of ['nexus','atlas','aureus'])for(const c of cues.filter(c=>['servo','thought','hum'].includes(c[0])))plan.push([...c,0,character]);
    for(const [name,x,endX,interval,variant,character]of plan){let id;do{id='audition-'+(++index);}while(cueVariant(name,id,0)!==variant);const visualMs=performance.now();if(!sound.cue(name,{epoch:0,id,x,endX,character,visualMs}))throw Error('Cue suppressed '+name);trials.push({name,id,variant,character,start:(visualMs-origin)/1000});await pause(interval);}
    recorder.stop();await stop;capture.release();const snapshot=sound.snapshot();await sound.setEnabled(false);
    const bytes=await new Blob(blobs).arrayBuffer();const decoder=new OfflineAudioContext(2,1,48000), decoded=await decoder.decodeAudioData(bytes.slice(0));
    function metrics(start,end){const first=Math.min(decoded.length,Math.max(0,Math.round(start*decoded.sampleRate))),last=Math.min(decoded.length,Math.round(end*decoded.sampleRate));return Array.from({length:decoded.numberOfChannels},(_,ch)=>{const data=decoded.getChannelData(ch);let peak=0,total=0;for(let i=first;i<last;i++){peak=Math.max(peak,Math.abs(data[i]));total+=data[i]*data[i];}return{peak,rms:Math.sqrt(total/Math.max(1,last-first))};});}
    trials.forEach((t,i)=>t.channels=metrics(t.start,trials[i+1]?.start??decoded.duration));
    let encoded='';const bytes8=new Uint8Array(bytes);for(let i=0;i<bytes8.length;i+=8192)encoded+=String.fromCharCode(...bytes8.subarray(i,i+8192));
    return{base64:btoa(encoded),mimeType,channelCount:decoded.numberOfChannels,decodedHz:decoded.sampleRate,duration:decoded.duration,channels:metrics(0,decoded.duration),trials,initialSilence:metrics(.016,.16),agent:navigator.userAgent,trace:sound.trace(),snapshot};
  })()`);
  const {base64,...record}=result;
  assert.equal(record.channelCount,2);assert.equal(record.snapshot.active,0);assert.equal(record.snapshot.failure,'');
  assert.ok(record.channels.every(ch=>ch.peak<.95&&ch.peak>.02));assert.ok(record.initialSilence.every(ch=>ch.rms<.0001));
  const take=name=>record.trials.find(t=>t.name===name).channels;
  assert.ok(take('intake')[0].rms>take('intake')[1].rms*1.25,'Left intake');assert.ok(take('outlet')[1].rms>take('outlet')[0].rms*1.25,'Right outlet');
  const relativeDb=20*Math.log10(take('continuity')[0].rms/take('director')[0].rms);assert.ok(relativeDb< -7,'Continuity quieter than Director');
  assert.ok(record.trials.every(t=>t.channels.some(ch=>ch.rms>.001)),'Every cue audible above the test floor');
  await mkdir(out,{recursive:true});const manifest={generatedAt:new Date().toISOString(),execution:platform()+' '+arch(),source:'../../sound.js',sourceSha256:hash(source),recorder:'../../qa/sound-evidence.mjs',recorderSha256:hash(await readFile(fileURLToPath(import.meta.url))),origin:'New procedural synthesis for the Workshop. No third-party sample inputs.',gains:SOUND_GAINS,exports:[]};
  for(const name of SOUND_CUES){const file=name+'.wav';const {samples,sampleRate}=synthesizeCue(name);const wav=encodeWav(samples,sampleRate);await writeFile(path.join(out,file),wav);manifest.exports.push({file,sha256:hash(wav),sampleRate,channels:1,format:'PCM16 LE',variant:0,character:'pixel',frames:samples.length});}
  const recording=Buffer.from(base64,'base64');await writeFile(path.join(out,'browser-audition.webm'),recording);
  manifest.recording={file:'browser-audition.webm',sha256:hash(recording),bytes:recording.length,route:'Enabled gesture → production sound graph → stereo MediaStreamAudioDestinationNode → real-time MediaRecorder. Isolated audition fixture, separate from the application choreography.',continuityRelativeDb:relativeDb,...record};
  await writeFile(path.join(out,'manifest.json'),JSON.stringify(manifest,null,2)+'\n');
  console.log(JSON.stringify({out,exports:manifest.exports.length,source:manifest.sourceSha256,recording:manifest.recording.sha256,duration:record.duration,channels:record.channels,continuityRelativeDb:relativeDb,maxScheduleDelayMs:Math.max(...record.trace.map(t=>t.scheduledMs-t.visualMs))}));
} finally {
  socket?.close();browser.kill();await Promise.race([exit,pause(1800)]);server.closeAllConnections();server.close();
  await rm(profile,{recursive:true,force:true,maxRetries:4,retryDelay:150}).catch(()=>{});
}
