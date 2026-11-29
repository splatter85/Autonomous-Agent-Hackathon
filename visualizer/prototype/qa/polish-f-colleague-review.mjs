// Capture the production composition from the isolated studio before and after cast changes.
// node qa/polish-f-colleague-review.mjs http://127.0.0.1:PORT/ NEW_OUTPUT_FOLDER
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {createRequire} from 'node:module';
import {mkdir, readdir, writeFile} from 'node:fs/promises';
import path from 'node:path';
import os from 'node:os';

const {chromium}=createRequire(import.meta.url)(process.env.PLAYWRIGHT_MODULE || 'playwright');
const [base, destination]=process.argv.slice(2);
assert.ok(base && destination,'Provide the local viewer root and a fresh evidence folder.');
const origin=new URL(base);
assert.ok(['localhost','127.0.0.1'].includes(origin.hostname),'Use the isolated loopback viewer.');
const out=path.resolve(destination);
await mkdir(out,{recursive:true});
assert.deepEqual(await readdir(out),[],'The evidence folder must be empty.');
const hash=bytes=>createHash('sha256').update(bytes).digest('hex');
const cases=[
  {id:'passer-walking',end:7900,full:'greeting',moments:[['approach',1700],['foot contact',1830],['greeting',3360],['reply',4120],['depart',6450]]},
  {id:'passer-rolling',end:7900,full:'greeting',moments:[['approach',1700],['roll',1830],['greeting',3360],['reply',4120],['depart',6450]]},
  {id:'coffee',end:23500,full:'first sip',moments:[['entry',1900],['copier contact',5300],['first sip',7650],['lower',9940],['second sip',12500],['depart',21200]]},
  {id:'birthday',end:42500,full:'gather',moments:[['bring table',5050],['raise banner',10100],['gather',17300],['lower banner',32400],['wheel out',38100]]}
];
const browser=await chromium.launch({headless:true,args:['--mute-audio']});
const context=await browser.newContext({viewport:{width:1536,height:865},deviceScaleFactor:1});
const served={},pending=new Set(), errors=[];
await context.route('**/*',async route=>{
  const url=new URL(route.request().url());
  if(url.origin!==origin.origin || /observation-source\.json|automatic-dj\.config\.json|maintained-observation|\/sandbox\//.test(url.pathname)){
    errors.push('Unexpected request '+url.pathname); await route.abort(); return;
  }
  await route.continue();
});
const page=await context.newPage(), sheet=await context.newPage();
page.on('pageerror',error=>errors.push(error.message));
page.on('response',res=>{
  const file=new URL(res.url()).pathname;
  if(res.status()>=400 && !file.endsWith('favicon.ico')) errors.push(file+' HTTP '+res.status());
  if(!/\.(js|mjs|css|html)$/.test(file)) return;
  const read=res.body().then(bytes=>{served[file]=hash(bytes);}).catch(e=>errors.push(file+' '+e.message));
  pending.add(read); read.finally(()=>pending.delete(read));
});
// The test advances every frame in order. No application clock, scene state or pose is assigned.
await page.addInitScript(()=>{
  let time=performance.now(),serial=0;
  const queued=new Map();
  window.requestAnimationFrame=cb=>{queued.set(++serial,cb);return serial;};
  window.cancelAnimationFrame=id=>queued.delete(id);
  window.advanceReview=async ms=>{
    while(ms>0){
      const delta=Math.min(ms,16);ms-=delta;time+=delta;
      const callbacks=[...queued.values()];queued.clear();
      for(const callback of callbacks)callback(time);
      await Promise.resolve();await Promise.resolve();
    }
  };
});
const rows=[];
async function save(name,bytes){await writeFile(path.join(out,name),bytes);return {name,bytes:bytes.length,sha256:hash(bytes)};}
try{
  await page.goto(new URL('prototype/index.html?studio=1',origin).href,{waitUntil:'networkidle'});
  await page.waitForFunction(()=>window.visualizerStudio?.status().ready,null,{polling:50});
  const stage=page.locator('#workstation'),bounds=await stage.boundingBox();
  assert.ok(Math.abs(bounds.width-1536)<1 && Math.abs(bounds.height-865)<1,JSON.stringify(bounds));
  for(const room of ['bright','study'])for(const entry of cases){
    const args={id:'office.'+entry.id,room};
    await page.evaluate(({id,room})=>visualizerStudio.run(id,{room,character:'pixel',sound:false,reducedMotion:false}),args);
    const frames=[],captures=[];
    let prior=0,full;
    for(const [phase,time] of entry.moments){
      await page.evaluate(ms=>advanceReview(ms),time-prior);prior=time;
      const model=await page.evaluate(()=>{
        const svg=document.querySelector('#workstation');
        const extras=[...svg.querySelectorAll('[data-office-extra]')].map(actor=>{
          const matrix=actor.transform.baseVal.consolidate()?.matrix;
          return {locomotion:actor.dataset.officeExtra,design:actor.dataset.colleague??null,x:matrix?.e,y:matrix?.f};
        });
        return {extras,background:pixelPreview.getLife().background,source:visualizerStudio.status().source};
      });
      assert.equal(model.source,'synthetic-only');
      assert.equal(model.background,entry.id.startsWith('passer')?'passer':entry.id);
      assert.equal(model.extras.length,entry.id==='birthday'?4:entry.id==='coffee'?2:1);
      if(phase===entry.full)full=await save(room+'-'+entry.id+'.jpg',await stage.screenshot({type:'jpeg',quality:86}));
      const rect=entry.id==='birthday'?{x:410,y:246,width:720,height:311}
        :entry.id==='coffee'?{x:360,y:389,width:320,height:165}
        :{x:Math.max(0,Math.min(1316,Math.round(model.extras[0].x)-110)),y:382,width:220,height:174};
      const bytes=await page.screenshot({type:'png',clip:{x:bounds.x+rect.x,y:bounds.y+rect.y,width:rect.width,height:rect.height}});
      captures.push({phase,time,image:bytes.toString('base64'),...rect});
      frames.push({phase,time,rect,...model});
    }
    await page.evaluate(ms=>advanceReview(ms),entry.end-prior);
    assert.equal(await page.locator('[data-office-extra]').count(),0,'The rear cast must clear after '+entry.id);
    const montage=await sheet.evaluate(async shots=>{
      const cols=shots[0].width>500?2:3, width=shots[0].width, height=shots[0].height;
      const canvas=document.createElement('canvas');
      canvas.width=cols*width;canvas.height=Math.ceil(shots.length/cols)*(height+23);
      const ctx=canvas.getContext('2d');ctx.fillStyle='#172223';ctx.fillRect(0,0,canvas.width,canvas.height);
      for(const [i,shot] of shots.entries()){
        const image=new Image();image.src='data:image/png;base64,'+shot.image;await image.decode();
        const x=i%cols*width,y=Math.floor(i/cols)*(height+23);
        ctx.fillStyle='#f0ece1';ctx.font='14px sans-serif';ctx.fillText(shot.phase+'  '+(shot.time/1000).toFixed(2)+' s',x+7,y+16);
        ctx.drawImage(image,x,y+23);
      }
      return canvas.toDataURL('image/jpeg',.89).split(',')[1];
    },captures);
    const strip=await save(room+'-'+entry.id+'-sequence.jpg',Buffer.from(montage,'base64'));
    rows.push({room,case:entry.id,full,strip,frames,clearedAtMs:entry.end});
    console.log(room,entry.id,'passed');
  }
  await Promise.all([...pending]);assert.deepEqual(errors,[]);
  await writeFile(path.join(out,'receipt.json'),JSON.stringify({host:os.hostname(),browser:browser.version(),source:origin.href,
    method:'Production composition at 1536 x 865. Every frame callback runs sequentially at up to 16 ms increments. Crops keep native pixel size. Muted browser.',served,errors,rows},null,2)+'\n');
}finally{await browser.close();}
