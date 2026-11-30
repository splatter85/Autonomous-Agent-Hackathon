// Native Windows Chromium, private temporary folders and a fresh local browser profile.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {mkdtemp,mkdir,writeFile,rm,readFile} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import path from 'node:path';
import {setup} from './polish-a-review-browser.mjs';

const titles={calm:'Idle',ramp:'Work ramping up',high:'Working hard',country:'Country'};
const sha=b=>createHash('sha256').update(b).digest('hex');
const id=b=>'local-'+createHash('sha256').update(b).digest('base64url');
function wav(hz){
  const rate=12000,frames=6*rate,buf=Buffer.alloc(44+2*frames);
  buf.write('RIFF');buf.writeUInt32LE(buf.length-8,4);buf.write('WAVEfmt ',8);
  buf.writeUInt32LE(16,16);buf.writeUInt16LE(1,20);buf.writeUInt16LE(1,22);
  buf.writeUInt32LE(rate,24);buf.writeUInt32LE(rate*2,28);buf.writeUInt16LE(2,32);
  buf.writeUInt16LE(16,34);buf.write('data',36);buf.writeUInt32LE(frames*2,40);
  for(let i=0;i<frames;i++)buf.writeInt16LE(Math.round(6400*Math.sin(i*2*Math.PI*hz/rate)),44+2*i);
  return buf;
}
const bytes=Object.fromEntries(Object.entries({calm:91,ramp:131,high:203,initial:163,interlude:173}).map(([k,r])=>[k,wav(r)]));
const ids=Object.fromEntries(Object.entries(bytes).map(([k,b])=>[k,id(b)]));
const tmp=await mkdtemp(path.join(tmpdir(),'workshop-g-folders-'));
const out=path.resolve(process.argv[2]??'evidence/polish-g/music');
await mkdir(out,{recursive:true});
const report={ids,localFiles:'private synthesized mono WAV, six seconds per song',speakerOutput:'Chromium output muted'};
const host=await setup();report.browser=host.browser.version();
const {context,page}=await host.pageFor('current',{controlled:false});
const normal=page.url(),setupUrl=new URL('music-setup.html',normal).href;
const music=async p=>p.evaluate(async()=> (await import('./c18-dj-library.mjs')).readLocalDjManifest());
async function save(p){
  await p.getByRole('button',{name:'Save music'}).click();
  await p.waitForFunction(()=>!document.getElementById('save').disabled&&document.getElementById('message').textContent.startsWith('Saved.'));
}
async function folder(name,contents){
  const dest=path.join(tmp,name);await mkdir(dest);
  for(const [file,b] of Object.entries(contents))await writeFile(path.join(dest,file),b);
  return dest;
}
try{
  await page.goto(setupUrl);
  await page.waitForFunction(()=>!document.getElementById('save').disabled);
  // Emit only the previously shipped on-disk v1 schema, without a Country field.
  await page.evaluate(async({id,encoded})=>{
    const raw=Uint8Array.from(atob(encoded),c=>c.charCodeAt(0));
    const name='workshop-music-v1:'+new URL('.',location.href).pathname;
    const db=await new Promise((resolve,reject)=>{const r=indexedDB.open(name,1);r.onsuccess=()=>resolve(r.result);r.onerror=()=>reject(r.error);});
    try{await new Promise((resolve,reject)=>{
      const tx=db.transaction('library','readwrite');const store=tx.objectStore('library');
      store.put(new Blob([raw],{type:'audio/wav'}),id);
      store.put({version:1,groups:{calm:[id],ramp:[],high:[]},tracks:[{id,src:'music/'+id+'.wav',label:'Selected audio'}]},'manifest');
      tx.oncomplete=resolve;tx.onabort=()=>reject(tx.error);
    });}finally{db.close();}
  },{id:ids.calm,encoded:bytes.calm.toString('base64')});
  await page.reload();await page.waitForFunction(()=>!document.getElementById('save').disabled);
  const paces=page.getByRole('group',{name:'Play Country-only tracks during'});
  for(const title of Object.values(titles)) assert.equal(await page.getByLabel('Choose '+title+' folder',{exact:true}).count(),1);
  for(const title of Object.values(titles).slice(0,3))assert.equal(await paces.getByLabel(title,{exact:true}).isChecked(),true);
  assert.equal((await music(page)).country,undefined);
  await paces.getByLabel(titles.ramp,{exact:true}).uncheck();await save(page);
  const migrated=await music(page);assert.deepEqual(migrated.country,{tracks:[],during:['calm','high']});
  assert.deepEqual(migrated.groups.calm,[ids.calm]);assert.equal(migrated.tracks.length,1);
  const retainedHash=await page.evaluate(async track=>{
    const m=await import('./c18-dj-library.mjs'),b=await m.readLocalDjBytes(track,new AbortController().signal);
    return [...new Uint8Array(await crypto.subtle.digest('SHA-256',b))].map(x=>x.toString(16).padStart(2,'0')).join('');
  },migrated.tracks[0]);
  assert.equal(retainedHash,sha(bytes.calm));report.legacy={retainedHash,originalId:ids.calm};

  const dirs={calm:await folder('Idle',{'legacy-renamed.wav':bytes.calm,'cover.txt':'ignored'}),
    ramp:await folder('Work ramping up',{'building.wav':bytes.ramp}),
    high:await folder('Working hard',{'shared-work.wav':bytes.high}),
    country:await folder('Country',{'same-bytes-another-name.wav':bytes.high,'contrast.wav':bytes.initial})};
  for(const key of Object.keys(dirs))await page.getByLabel('Choose '+titles[key]+' folder',{exact:true}).setInputFiles(dirs[key]);
  await save(page);
  const first=await music(page);assert.equal(first.tracks.length,4);
  assert.deepEqual(new Set(first.country.tracks),new Set([ids.high,ids.initial]));
  assert.deepEqual(first.groups,{calm:[ids.calm],ramp:[ids.ramp],high:[ids.high]});
  for(const fragment of ['legacy-renamed','same-bytes','building.wav','shared-work','cover.txt'])assert.ok(!JSON.stringify(first).includes(fragment));
  const other=await context.newPage();await other.goto(setupUrl);
  await other.waitForFunction(()=>!document.getElementById('save').disabled);
  await other.getByRole('group',{name:'Play Country-only tracks during'}).getByLabel(titles.high,{exact:true}).uncheck();
  const replacement=await folder('Country replacement',{'twang.wav':bytes.interlude,'renamed.wav':bytes.high});
  await page.getByLabel('Choose Country folder',{exact:true}).setInputFiles(replacement);
  await Promise.all([save(page),save(other)]);
  const merged=await music(page);assert.deepEqual(merged.country.during,['calm']);
  assert.deepEqual(new Set(merged.country.tracks),new Set([ids.interlude,ids.high]));
  assert.deepEqual(merged.groups,first.groups);assert.equal(merged.tracks.length,4);
  const oldBlobPresent=await page.evaluate(async id=>{
    try{await (await import('./c18-dj-library.mjs')).readLocalDjBytes({id},new AbortController().signal);return true;}catch{return false;}
  },ids.initial);assert.equal(oldBlobPresent,false);
  report.merged=merged;
  const invalid=await folder('Rejected',{'invalid.wav':Buffer.from('not audio')});
  await page.getByLabel('Choose Country folder',{exact:true}).setInputFiles(invalid);
  await page.getByRole('button',{name:'Save music'}).click();
  await page.waitForFunction(()=>!document.getElementById('save').disabled&&document.getElementById('message').textContent.includes('Previous selections are intact.'));
  assert.deepEqual(await music(page),merged);report.failedReplacementPreserved=true;
  await other.close();
  // The browser must own the saved bytes even after all original folders move.
  await rm(tmp,{recursive:true,force:true});
  report.sourceFoldersRemovedBeforePlayback=true;

  await page.goto(normal,{waitUntil:'networkidle'});
  await page.locator('#music-volume').focus();await page.locator('#music-volume').press('End');
  await page.waitForFunction(id=>pixelPreview.dj.getAudibleTrack()?.trackId===id,ids.calm);
  const samples=await page.evaluate(async interludeId=>{
    const rows=[],start=performance.now();let prior='';
    return new Promise((resolve,reject)=>{
      function frame(){
        const state=pixelPreview.dj.getState(),track=pixelPreview.dj.getAudibleTrack();
        const row={selected:state.trackId,track,successor:state.planned?.successorId??null,technique:state.planned?.technique??null};
        const key=JSON.stringify(row);
        if(key!==prior){rows.push({afterMs:Math.round(performance.now()-start),...row});prior=key;}
        if(track?.trackId===interludeId)return resolve(rows);
        if(performance.now()-start>30000)return reject(Error('No eligible Country interlude'));
        requestAnimationFrame(frame);
      }requestAnimationFrame(frame);
    });
  },ids.interlude);
  assert.ok(samples.some(s=>s.technique==='sequential-repeat'&&s.successor===ids.calm));
  assert.ok(samples.some(s=>s.selected===ids.interlude&&s.track?.trackId===ids.calm&&!s.track.country));
  assert.equal(samples.at(-1).track.country,true);
  await page.locator('#music-volume').press('Home');
  assert.equal(await page.evaluate(()=>pixelPreview.dj.getAudibleTrack()),null);
  report.samples=samples;
  assert.deepEqual(host.errors,[]);report.complete=true;
}finally{
  report.errors=host.errors;report.served=host.sources.current;report.driverSha256=sha(await readFile(new URL(import.meta.url)));
  await writeFile(path.join(out,'g3-country-folders.json'),JSON.stringify(report,null,2)+'\n');
  await context.close();await host.close();await rm(tmp,{recursive:true,force:true});
}
