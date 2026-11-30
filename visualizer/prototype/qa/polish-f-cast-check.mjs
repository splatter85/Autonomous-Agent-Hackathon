// Independent cast review on Windows. Real scene owners receive each RAF in order.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {createServer} from 'node:http';
import {createRequire} from 'node:module';
import {mkdir,readFile,readdir,writeFile} from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {CAPTURE_RECIPES} from '../test-studio-inspector.mjs';
const {chromium}=createRequire(import.meta.url)(process.env.PLAYWRIGHT_MODULE||'playwright');
const root=fileURLToPath(new URL('../../',import.meta.url));
if(!process.argv[2])throw new Error('Pass an empty evidence directory. Optional last argument: props');
const out=path.resolve(process.argv[2]);await mkdir(out,{recursive:true});assert.deepEqual(await readdir(out),[]);
const propsOnly=process.argv[3]==='props',cache=new Map();
const hash=bytes=>createHash('sha256').update(bytes).digest('hex');
const report={host:os.hostname(),hostOS:os.release(),source:'synthetic-only',rows:[],motion:{},errors:[],sources:{}};
const types={'.html':'text/html','.mjs':'text/javascript','.js':'text/javascript','.css':'text/css','.svg':'image/svg+xml','.png':'image/png','.webp':'image/webp','.jpg':'image/jpeg','.json':'application/json'};
const server=createServer(async(req,res)=>{
  const name=decodeURIComponent(new URL(req.url,'http://localhost').pathname);
  const file=path.resolve(root,'.'+name);
  if(!file.startsWith(path.resolve(root)+path.sep)){res.writeHead(403).end();return;}
  try{
    if(!cache.has(name))cache.set(name,await readFile(file));
    const bytes=cache.get(name);if(/\.(m?js|css|html)$/.test(name))report.sources[name]=hash(bytes);
    res.writeHead(200,{'Content-Type':types[path.extname(file)]??'application/octet-stream'}).end(bytes);
  }catch{res.writeHead(404).end();}
});
await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
const origin='http://127.0.0.1:'+server.address().port;
const browser=await chromium.launch({headless:true,args:['--mute-audio']});report.browser=browser.version();
const context=await browser.newContext({viewport:{width:1536,height:865},deviceScaleFactor:1});
const page=await context.newPage(),scratch=await context.newPage();
page.on('pageerror',e=>report.errors.push(e.message));
await page.route('**/*',async route=>{
  const u=new URL(route.request().url());
  if(u.origin!==origin||/observation-source|automatic-dj.config|maintained-observation/.test(u.pathname)){
    report.errors.push('Unexpected '+u.pathname);return route.abort();
  }
  return route.continue();
});
await page.addInitScript(()=>{
  let time=performance.now(),serial=0;const queued=new Map();
  requestAnimationFrame=cb=>{queued.set(++serial,cb);return serial;};
  cancelAnimationFrame=id=>queued.delete(id);
  window.reviewFrames=async count=>{
    for(let i=0;i<count;i++){
      time+=16;const callbacks=[...queued.values()];queued.clear();
      for(const cb of callbacks)cb(time);await Promise.resolve();await Promise.resolve();
    }
  };
  window.geometry=()=>{
    const svg=document.querySelector('#workstation'),inv=svg.getScreenCTM().inverse();
    const world=(el,x=0,y=0)=>{const p=new DOMPoint(x,y).matrixTransform(inv.multiply(el.getScreenCTM()));return {x:p.x,y:p.y};};
    const actors=[...document.querySelectorAll('[data-colleague]')].map(actor=>{
      const head=actor.querySelector('[data-colleague-head]'),box=head.getBBox();
      const supports=[...actor.querySelectorAll('[data-colleague-support]')].map(el=>{
        const hub=el.querySelector('[data-colleague-wheel]'),base=el.querySelector('circle');
        return {...world(el),floor:hub?world(el,0,Number(base.getAttribute('r'))).y:world(el).y,hub:hub?.getAttribute('transform')??null};
      });
      const grips=[...actor.querySelectorAll('[data-colleague-grip]')].map(el=>({side:el.dataset.colleagueGrip,mode:el.dataset.gripMode,...world(el)}));
      let cup=null;
      const rim=actor.querySelector('[data-colleague-cup][display="inline"] ellipse'),mouth=[...head.querySelectorAll('path')].at(-1);
      if(rim&&mouth){
        const mp=mouth.getPointAtLength(mouth.getTotalLength()/2),mouthPoint=world(mouth,mp.x,mp.y);
        const rimAt=a=>world(rim,rim.cx.baseVal.value+rim.rx.baseVal.value*Math.cos(a),rim.cy.baseVal.value+rim.ry.baseVal.value*Math.sin(a));
        const mouthEdge=Array.from({length:25},(_,i)=>{const p=mouth.getPointAtLength(mouth.getTotalLength()*i/24);return world(mouth,p.x,p.y);});
        const rimDistance=Math.min(...Array.from({length:48},(_,i)=>{const p=rimAt(i*Math.PI/24);return Math.min(...mouthEdge.map(q=>Math.hypot(p.x-q.x,p.y-q.y)));}));
        cup={mouth:mouthPoint,rimDistance,rimCenter:world(rim,rim.cx.baseVal.value,rim.cy.baseVal.value)};
      }
      return {design:actor.dataset.colleague,build:actor.dataset.colleagueBuild,body:world(actor),cup,head:{min:world(head,box.x,box.y).x,max:world(head,box.x+box.width,box.y).x},supports,grips};
    });
    const poles=document.querySelector('[data-banner-poles]'),pool=poles?.tagName==='path'?[poles.getPointAtLength(0).x,poles.getPointAtLength(poles.getTotalLength()).x]:[];
    const center=el=>{
      if(!el)return null;
      const b=el.getBBox();return world(el,b.x+b.width/2,b.y+b.height/2);
    };
    const pads=[...document.querySelectorAll('[data-copier-pad]')].map(el=>({side:el.dataset.copierPad,...center(el)}));
    const bar=document.querySelector('[data-table-handle]'),tip=bar?.getPointAtLength(bar.getTotalLength());
    const handle=tip?world(bar,tip.x,tip.y):null;
    return {actors,pads,handle,poles:pool,background:pixelPreview.getLife().background};
  };
});
async function reviewMotion(){
  for(const [kind,floor] of [['walking',550],['rolling',550]]){
    await page.evaluate(id=>visualizerStudio.run('office.passer-'+id,{sound:false,speed:1,room:'bright'}),kind);
    const track=await page.evaluate(async()=>{
      const rows=[];for(let f=0;f<470;f++){await reviewFrames(1);const actor=geometry().actors[0];if(actor)rows.push(actor);}
      return rows;
    });
    let grounded=0,stable=0,travel=0,peakSlip=0,recordedStances=0;
    for(let i=1;i<track.length;i++){
      const prev=track[i-1],cur=track[i];
      const delta=Math.abs(cur.body.x-prev.body.x);
      if(delta<.05)continue;travel++;
      if(cur.supports.some(s=>Math.abs(s.floor-floor)<.02))grounded++;
      if(kind==='walking'){
        const matched=cur.supports.flatMap((s,j)=>Math.abs(prev.supports[j].floor-floor)<.02&&Math.abs(s.floor-floor)<.02?[Math.abs(s.x-prev.supports[j].x)]:[]);
        if(matched.length){recordedStances++;peakSlip=Math.max(peakSlip,Math.min(...matched));if(Math.min(...matched)<.08)stable++;}
      }else if(cur.supports.every((s,j)=>s.hub!==prev.supports[j].hub&&Math.abs(s.floor-floor)<.02))stable++;
    }
    report.motion[kind]={frames:track.length,travel,grounded,stable,recordedStances,peakSlip};
    assert.ok(grounded===travel&&travel>170,kind+' floor contact');
    assert.ok(kind==='walking'?stable/recordedStances>.98:stable===travel,kind+' sliding support');
    await page.evaluate(()=>visualizerStudio.command('stop'));
  }
}
async function diffFeature(selector,index){
  const target=page.locator(selector).nth(index);
  const box=await target.boundingBox();
  if(!box||box.width<1||box.height<1)return {changed:0,total:0};
  const x=Math.max(0,Math.floor(box.x)-2),y=Math.max(0,Math.floor(box.y)-2);
  const clip={x,y,width:Math.min(1536-x,Math.ceil(box.width)+5),height:Math.min(865-y,Math.ceil(box.height)+5)};
  if(clip.width<1||clip.height<1)return {changed:0,total:0};
  const normal=await page.screenshot({clip,type:'png',animations:'allow'});
  const original=await target.evaluate(el=>{const value=el.style.opacity;el.style.opacity='0';return value;});
  let without;
  try{without=await page.screenshot({clip,type:'png',animations:'allow'});}
  finally{await target.evaluate((el,v)=>el.style.opacity=v,original);}
  return scratch.evaluate(async images=>{
    const read=async u=>{const img=new Image();img.src='data:image/png;base64,'+u;await img.decode();
      const c=document.createElement('canvas');c.width=img.width;c.height=img.height;const ctx=c.getContext('2d');ctx.drawImage(img,0,0);return ctx.getImageData(0,0,c.width,c.height).data;};
    const [a,b]=await Promise.all(images.map(read));let changed=0;
    for(let i=0;i<a.length;i+=4)if(Math.max(Math.abs(a[i]-b[i]),Math.abs(a[i+1]-b[i+1]),Math.abs(a[i+2]-b[i+2]))>=16)changed++;
    return {changed,total:a.length/4};
  },[normal,without].map(b=>b.toString('base64')));
}
async function crop(rect){
  const clip=await page.evaluate(r=>{
    const m=document.querySelector('#workstation').getScreenCTM(),a=new DOMPoint(r.x,r.y).matrixTransform(m),b=new DOMPoint(r.x+r.width,r.y+r.height).matrixTransform(m);
    const x=Math.max(0,Math.floor(a.x)),y=Math.max(0,Math.floor(a.y));
    return {x,y,width:Math.min(1536-x,Math.ceil(b.x)-x),height:Math.min(865-y,Math.ceil(b.y)-y)};
  },rect);
  return (await page.screenshot({type:'png',clip})).toString('base64');
}
async function montage(frames,file){
  const jpg=await scratch.evaluate(async frames=>{
    const w=448,h=210,c=document.createElement('canvas');c.width=frames.length*w;c.height=2*(h+28);
    const ctx=c.getContext('2d');ctx.fillStyle='#182421';ctx.fillRect(0,0,c.width,c.height);
    for(const [i,f]of frames.entries())for(const [j,k]of ['stage','solo'].entries()){
      const img=new Image();img.src='data:image/png;base64,'+f[k];await img.decode();const z=Math.min((w-6)/img.width,h/img.height);
      ctx.fillStyle='#f5f4e9';ctx.font='15px Arial';ctx.fillText((j?'Solo':'Stage')+' · '+f.label+' · '+(f.ms/1000).toFixed(2)+' s',i*w+6,j*(h+28)+19);
      ctx.drawImage(img,i*w+(w-img.width*z)/2,j*(h+28)+26+(h-img.height*z)/2,img.width*z,img.height*z);
    }
    return c.toDataURL('image/jpeg',.92).split(',')[1];
  },frames);await writeFile(path.join(out,file),Buffer.from(jpg,'base64'));
}
const ids=propsOnly?['coffee','birthday']:['passer-walking','passer-rolling','coffee','birthday'];
try{
  await page.goto(origin+'/prototype/index.html?studio=1',{waitUntil:'networkidle'});
  await page.waitForFunction(()=>window.visualizerStudio?.status().ready,null,{polling:30});
  if(!propsOnly)await reviewMotion();
  for(const room of ['bright','study'])for(const id of ids){
    const entry='office.'+id,points=CAPTURE_RECIPES[entry],frames=[],samples=[];
    const view=id==='birthday'?'gathering':'office';
    await page.evaluate(({id,room,t})=>visualizerStudio.run(id,{room,character:'pixel',sound:false,reducedMotion:false,speed:1,captureAtMs:t}),{id:entry,room,t:points[0].ms});
    for(const [i,mark]of points.entries()){
      if(i)await page.evaluate(ms=>visualizerStudio.command('capture-next',ms),mark.ms);
      await page.evaluate(async()=>{for(let i=0;i<1300&&!visualizerStudio.status().capture?.reached;i++)await reviewFrames(1);});
      const status=await page.evaluate(()=>{const s=visualizerStudio.status();return {reached:s.capture?.reached,time:s.capture?.elapsedMs,generation:s.generation};});
      assert.equal(status.reached,true);assert.equal(status.time,mark.ms);
      await page.evaluate(()=>visualizerStudio.command('inspect',{view:'scene'}));
      const state=await page.evaluate(()=>geometry());
      assert.deepEqual(state.actors.map(a=>a.design),id==='coffee'?['pip','spool']:id==='birthday'?['lark','spool','pip','spool']:[id==='passer-walking'?'lark':'spool']);
      const rect=id==='birthday'?{x:390,y:245,width:745,height:315}:id==='coffee'?{x:365,y:396,width:295,height:165}:{x:state.actors[0].body.x-85,y:411,width:170,height:150};
      const stage=await crop(rect);
      if((id==='birthday'?i===2:i===1))await page.locator('#workstation').screenshot({path:path.join(out,room+'-'+id+'-full.jpg'),type:'jpeg',quality:87});
      const features=id==='coffee'&&i>0?['[data-colleague-cup][display="inline"]',i-1]:id==='birthday'&&i===2?['[data-colleague-head]',3]:null;
      const production=features?await diffFeature(...features):null;
      await page.evaluate(v=>visualizerStudio.command('inspect',{view:v,solo:true}),view);
      const solo=await crop(rect);
      let visibility=null;
      if(features){
        const isolated=await diffFeature(...features),z=await page.evaluate(()=>document.querySelector('#workstation').getScreenCTM().a);
        visibility={production,isolated,scale:z,normalizedVisible:isolated.changed?production.changed*z*z/isolated.changed:0};
      }
      samples.push({label:mark.label,...status,actors:state.actors,poles:state.poles,pads:state.pads,handle:state.handle,visibility});
      frames.push({label:mark.label,ms:mark.ms,stage,solo});
    }
    if(propsOnly){
      await page.evaluate(()=>visualizerStudio.command('resume'));
      const teardown=id==='birthday'?[['Lower banner',31700],['Handle on return',37500],['Exit',39100]]:[['Lower second cup',15600],['Leave copier',20500]];
      let elapsed=points.at(-1).ms;
      for(const [label,ms] of teardown){
        await page.evaluate(async advance=>{
          const start=pixelPreview.getSensory().animationTime;
          while(pixelPreview.getSensory().animationTime-start<advance)await reviewFrames(1);
        },ms-elapsed);elapsed=ms;
        await page.evaluate(()=>visualizerStudio.command('pause'));
        await page.evaluate(()=>visualizerStudio.command('inspect',{view:'scene'}));
        const state=await page.evaluate(()=>geometry());
        const rect=id==='birthday'?{x:390,y:245,width:825,height:315}:{x:365,y:396,width:365,height:165};
        const stage=await crop(rect);
        await page.evaluate(v=>visualizerStudio.command('inspect',{view:v,solo:true}),view);
        const solo=await crop(rect);
        samples.push({label,timeApproximatelyMs:ms,...state});frames.push({label,ms,stage,solo});
        await page.evaluate(()=>visualizerStudio.command('resume'));
      }
    }
    await montage(frames.slice(0,3),room+'-'+id+'-motion.jpg');
    if(frames.length>3)await montage(frames.slice(3),room+'-'+id+'-teardown.jpg');
    await page.evaluate(()=>visualizerStudio.command('stop'));assert.equal(await page.locator('[data-colleague]').count(),0);
    report.rows.push({room,id,samples});console.log(room,id,'reviewed');
  }
  assert.deepEqual(report.errors,[]);report.passed=true;
}finally{
  await writeFile(path.join(out,'receipt.json'),JSON.stringify(report,null,2)+'\n');
  await browser.close();await new Promise(resolve=>server.close(resolve));
}
