import assert from 'node:assert/strict';
import {writeFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {setup} from '../../../qa/polish-a-review-browser.mjs';

const hash=b=>createHash('sha256').update(b).digest('hex');
const host=await setup(),report={cases:[],requests:{cold:[],warm:[]},errors:[],browser:host.browser.version()};
const {context,page}=await host.pageFor('current',{controlled:false,viewport:{width:1536,height:865}});
const base=page.url();
function hold(pattern){
  let release,reached;
  const gate=new Promise(resolve=>{release=resolve;});
  const seen=new Promise(resolve=>{reached=resolve;});
  const handler=async route=>{reached();await gate;await route.continue();};
  return {seen,release,install:()=>context.route(pattern,handler),remove:()=>context.unroute(pattern,handler)};
}
function summary(){
  const s=visualizerStudio.status(),m=pixelPreview.getMotion();
  return {id:s.activeId,phase:s.phase,generation:s.generation,running:s.running,capture:s.capabilities.capture,
    room:s.room,character:s.character,speed:s.speed,sound:s.sound,reduced:s.reducedMotion,view:pixelPreview.getPose().view,
    desk:document.getElementById('workstation').dataset.desk,tube:document.getElementById('workstation').dataset.tube,
    office:document.getElementById('office-life').checked,extras:document.querySelectorAll('[data-colleague]').length,held:m.held};
}
try{
  await page.goto(new URL('test-studio.html',base).href,{waitUntil:'networkidle'});
  await page.waitForFunction(()=>!document.getElementById('context').disabled);
  const child=await (await page.locator('#viewer').elementHandle()).contentFrame();
  const room=hold('**/c18-environments/conservatory.webp');await room.install();
  await page.locator('#scene-room').selectOption('conservatory');
  await page.locator('[data-event-id="office.passer-rolling"]').click();
  await room.seen;
  const pending=await child.evaluate(summary);
  assert.match(pending.phase,/^Loading/);
  assert.equal(pending.capture,false);
  assert.equal(await page.locator('#stop').isEnabled(),true);
  await page.locator('#stop').click();
  const stopped=await child.evaluate(summary);
  room.release();await page.waitForLoadState('networkidle');await room.remove();await page.waitForTimeout(100);
  const settled=await child.evaluate(summary);
  assert.deepEqual(settled,stopped);assert.equal(settled.room,'bright');assert.equal(settled.office,false);
  assert.equal(settled.extras,0);assert.equal(settled.capture,false);
  assert.equal(settled.phase,'Stopped - scene cleared');
  report.cases.push({case:'actual parent Stop during rolling passer room preload',pending,settled});

  await page.goto(new URL('index.html?studio=1',base).href,{waitUntil:'networkidle'});
  await page.waitForFunction(()=>window.visualizerStudio?.status().ready);
  let obsoleteTubeRequests=0;
  const onRequest=req=>{if(new URL(req.url()).pathname.endsWith('/c18-environments/copper.webp'))obsoleteTubeRequests++;};
  page.on('request',onRequest);
  const material=hold('**/c18-environments/maple.webp');await material.install();
  await page.evaluate(()=>{window.oldRun=visualizerStudio.run('office.birthday',{desk:'maple',tube:'copper',speed:.5,sound:true});});
  await material.seen;
  await page.evaluate(()=>visualizerStudio.run('pose.expression-happy',{desk:'original',tube:'original',speed:2,sound:false}));
  const fresh=await page.evaluate(summary);
  material.release();await page.evaluate(()=>window.oldRun);await material.remove();
  const after=await page.evaluate(summary);
  page.off('request',onRequest);report.obsoleteTubeRequests=obsoleteTubeRequests;
  assert.equal(obsoleteTubeRequests,0,'superseded desk prepare must not initiate its subsequent tube preload');
  assert.deepEqual(after,fresh);assert.equal(after.id,'pose.expression-happy');assert.equal(after.speed,2);
  assert.equal(after.capture,true);assert.equal(after.desk,'original');assert.equal(after.tube,'original');assert.equal(after.sound,false);
  report.cases.push({case:'newer direct pose while old two-material prepare is awaiting artwork',after});

  await page.evaluate(async()=>{
    const early=visualizerStudio.run('worker.idle-pen',{speed:2,sound:false,captureAtMs:1400});
    visualizerStudio.command('stop');await early;
  });
  const early=await page.evaluate(summary);
  assert.equal(early.phase,'Stopped - scene cleared');assert.equal(early.capture,false);assert.deepEqual(early.held,{});
  report.cases.push({case:'immediate stop before first run resumes',after:early});
  await page.evaluate(async()=>{
    await visualizerStudio.run('worker.idle-pen',{speed:2,sound:false,captureAtMs:3200});
    visualizerStudio.command('inspect',{view:'worker',solo:true});
  });
  await page.waitForFunction(()=>visualizerStudio.status().paused&&visualizerStudio.status().capture?.reached);
  await page.waitForLoadState('networkidle');
  const native=await page.locator('#workstation').screenshot({type:'png'});
  report.nativeSha256=hash(native);
  let active;
  page.on('request',r=>{if(active&&new URL(r.url()).pathname.includes('/assets/'))report.requests[active].push(r.resourceType());});
  for(const pass of ['cold','warm']){
    active=pass;
    const item=await page.evaluate(async native=>{
      const result=await visualizerStudio.capture();
      const [exported,live]=await Promise.all([createImageBitmap(result.blob),fetch('data:image/png;base64,'+native).then(r=>r.blob()).then(createImageBitmap)]);
      const canvas=document.createElement('canvas');canvas.width=exported.width;canvas.height=exported.height;
      const c=canvas.getContext('2d',{willReadFrequently:true});
      function pixels(image){c.clearRect(0,0,canvas.width,canvas.height);c.drawImage(image,0,0);return c.getImageData(0,0,canvas.width,canvas.height).data;}
      const a=pixels(exported),b=pixels(live);let delta=0,bright=0,dark=0;
      for(let i=0;i<a.length;i+=4){delta+=Math.abs(a[i]-b[i])+Math.abs(a[i+1]-b[i+1])+Math.abs(a[i+2]-b[i+2]);
       if(a[i]>160&&a[i+1]>160&&a[i+2]>160)bright++;if(a[i]<75&&a[i+1]<75&&a[i+2]<75)dark++;}
      const digest=[...new Uint8Array(await crypto.subtle.digest('SHA-256',await result.blob.arrayBuffer()))].map(x=>x.toString(16).padStart(2,'0')).join('');
      return {metadata:result.metadata,size:[live.width,live.height,exported.width,exported.height],delta:delta/(a.length/4*3),bright,dark,digest};
    },native.toString('base64'));
    await page.waitForLoadState('networkidle');active=null;
    assert.equal(item.metadata.targetMs,3200);assert.equal(item.metadata.ownership.idlePen,true);
    assert.deepEqual(item.size,[1536,865,1536,865]);assert.ok(item.delta<1.5&&item.bright>1000&&item.dark>10000);
    assert.deepEqual(item.metadata.inspection,{view:'worker',solo:true});
    assert.ok(report.requests[pass].every(type=>type==='fetch'));
    if(pass==='cold')assert.ok(report.requests.cold.length>0);
    else{assert.equal(report.requests.warm.length,0);assert.equal(item.digest,report.cold.digest);}
    report[pass]=item;
  }
  assert.deepEqual(host.errors,[]);report.complete=true;
}finally{
  report.served=host.sources.current;report.errors=host.errors;
  await writeFile(new URL('./g1-studio-independent.json',import.meta.url),JSON.stringify(report,null,2)+'\n');
  await context.close();await host.close();
}
