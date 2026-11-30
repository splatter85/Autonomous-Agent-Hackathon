import assert from 'node:assert/strict';
import {writeFile} from 'node:fs/promises';
import {setup} from '../../../qa/polish-a-review-browser.mjs';
const host=await setup(),{context,page}=await host.pageFor('current',{controlled:false,viewport:{width:1536,height:865}});
const report={browser:host.browser.version(),metric:'paint difference >12 RGB levels inside actual transformed face/optic ellipses',rows:[]};
try{
 const url=new URL('desk-pop-eye-fixture.html',page.url()).href;await page.route(url,r=>r.fulfill({contentType:'text/html',
  body:'<style>html,body{margin:0}svg{display:block}</style><svg id="stage" width="1536" height="865" viewBox="0 0 1536 865"></svg>'}));await page.goto(url);
 await page.evaluate(async()=>{
  const [{createScene},{stageCharacter,preloadArtwork},{instantiateCastRig},{readWorkerAttachments},{createDeskPopPerformance},{solveContact}]=await Promise.all(
   ['./scene.js','./appearance.js','./cast-rig.js','./worker-attachments.mjs','./desk-pop-shot.mjs','./motion.js'].map(s=>import(s)));
  const svg=document.getElementById('stage'),scene=createScene(svg,{idPrefix:'desk-pop-eye'});
  let cast,owner,actor,rig,head,read,set;
  const base={view:'front',viewWeights:{front:1},expression:'focused',headBob:0,tilt:0,recline:0,lean:0,shiftX:0};
  window.mountCast=async c=>{owner?.dispose();cast?.destroy();actor=c;cast=stageCharacter(c,instantiateCastRig,document,'../assets/');
   cast.mount(scene);await preloadArtwork([...cast.images]);({rig,head}=cast);
   set=p=>{rig.setPose(p);head?.setPose(p);};read=()=>readWorkerAttachments(rig,head,c);set(base);
  };
  window.fresh=v=>{owner?.dispose();set(base);owner=createDeskPopPerformance({scene,svg});
   const solve=(side,target,b)=>{const n=rig.solveDecorativeContact?.(side,{angle:0,...target});return n?{...n,pose:{[side+'Contact']:n.contact}}:solveContact(side,target,b);};
   return owner.begin({id:actor+'-'+v,variant:v,character:actor,room:'bright',start:0,basePose:base,attachments:read(),resolveContact:solve});};
  window.mark=t=>{
   const f=owner.sample(t);set({...base,...f.pose});owner.updateContacts(read());
   let face,sites;
   if(actor==='pixel'){face=svg.querySelector('[data-part="pixel-head"] image');sites=[[1493,670,32,23],[1596,670,32,23]];}
   else if(actor==='atlas'){face=svg.querySelector('[data-cast-part="moving-lens"]');sites=[[572,361,22,20]];}
   else{face=svg.querySelector('[data-cast-part="head"]');sites=actor==='nexus'?[[462,124,11,8],[546,124,11,8]]:[[257.5,119,10,9],[306.5,117.5,11,10.8]];}
   const m=face.getScreenCTM();const pts=sites.map(([x,y,rx,ry])=>{const pt=new DOMPoint(x,y).matrixTransform(m);return {x:pt.x,y:pt.y,rx:rx*Math.hypot(m.a,m.b),ry:ry*Math.hypot(m.c,m.d)};});
   const x=Math.floor(Math.min(...pts.map(p=>p.x-p.rx))-2),y=Math.floor(Math.min(...pts.map(p=>p.y-p.ry))-2);
   return {pts,clip:{x,y,width:Math.ceil(Math.max(...pts.map(p=>p.x+p.rx)))+2-x,height:Math.ceil(Math.max(...pts.map(p=>p.y+p.ry)))+2-y}};
  };
  window.diff=async({before,after,pts,clip})=>{
   const data=async bytes=>{const i=new Image();i.src='data:image/png;base64,'+bytes;await i.decode();const c=document.createElement('canvas');c.width=i.width;c.height=i.height;
    const g=c.getContext('2d');g.drawImage(i,0,0);return g.getImageData(0,0,i.width,i.height).data;};
   const [a,b]=await Promise.all([data(before),data(after)]);
   return pts.map(p=>{let changed=0,total=0,min=255,max=0;
    for(let i=0;i<a.length;i+=4){const px=(i/4)%clip.width+clip.x+.5,py=Math.floor(i/4/clip.width)+clip.y+.5;
     if(((px-p.x)/p.rx)**2+((py-p.y)/p.ry)**2>1)continue;
     total++;min=Math.min(min,b[i],b[i+1],b[i+2]);max=Math.max(max,b[i],b[i+1],b[i+2]);
     if(Math.max(...[0,1,2].map(k=>Math.abs(a[i+k]-b[i+k])))>12)changed++;
    }return {changed,total,baseRange:max-min};
   });};
 });
 for(const c of ['pixel','nexus','atlas','aureus']){
  await page.evaluate(c=>mountCast(c),c);
  for(const v of [0,1,2]){
   assert.ok(await page.evaluate(v=>fresh(v),v));
   for(const t of [200,400,600,850,1850,1937,2050,3250]){
    const {clip,pts}=await page.evaluate(t=>mark(t),t);
    const before=await page.screenshot({clip});
    const style=await page.addStyleTag({content:'[data-arm],[data-pixel-part$="-upper-arm"],[data-celebration="desk-pop"],[data-desk-pop-effects],[data-desk-pop-casing]{visibility:hidden!important}'});
    const after=await page.screenshot({clip});await style.evaluate(n=>n.remove());
    const eyes=await page.evaluate(args=>window.diff(args),{before:before.toString('base64'),after:after.toString('base64'),clip,pts});
    report.rows.push({c,v,t,clip,eyes});
   }
  }
 }
 for(const row of report.rows)assert.ok(row.eyes.every(e=>e.changed<=2&&e.total>=8&&e.baseRange>=12),JSON.stringify(row));
 assert.deepEqual(host.errors,[]);report.complete=true;
}finally{report.errors=host.errors;report.sources=host.sources.current;
 await writeFile(new URL('./g6-desk-pop-eyes.json',import.meta.url),JSON.stringify(report,null,2)+'\n');await context.close();await host.close();}
