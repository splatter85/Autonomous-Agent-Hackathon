import assert from 'node:assert/strict';
import {writeFile} from 'node:fs/promises';
import {setup} from '../../../qa/polish-a-review-browser.mjs';
const host=await setup(),{context,page}=await host.pageFor('current',{controlled:false});
const report={browser:host.browser.version(),clock:'Explicit sparse animation timestamps with repeated post-pose contact renders',cases:[]};
try{
 const url=new URL('late-office-story-fixture.html',page.url()).href;
 await page.route(url,r=>r.fulfill({contentType:'text/html',body:'<svg id="stage" width="1536" height="865" viewBox="0 0 1536 865"></svg>'}));await page.goto(url);
 report.cases=await page.evaluate(async()=>{
  const [{createScene},{stageCharacter,preloadArtwork},{instantiateCastRig},{readWorkerAttachments},{createOfficeStories},{solveContact},{mountBoss}]=await Promise.all(
    ['./scene.js','./appearance.js','./cast-rig.js','./worker-attachments.mjs','./office-stories.mjs','./motion.js','./office-boss.mjs'].map(s=>import(s)));
  const svg=document.getElementById('stage'),scene=createScene(svg,{idPrefix:'late-office'}),cast=stageCharacter('aureus',instantiateCastRig,document,'../assets/');
  cast.mount(scene);await preloadArtwork([...cast.images]);
  const {rig,head}=cast,base={view:'front',expression:'neutral',headBob:0,tilt:0,recline:0,lean:0,shiftX:0};
  const set=p=>{rig.setPose(p);head?.setPose(p);},attachments=()=>readWorkerAttachments(rig,head,'aureus');
  const solve=(side,target,b)=>{const native=rig.solveDecorativeContact?.(side,{angle:0,...target});return native?{...native,pose:{[side+'Contact']:native.contact}}:solveContact(side,target,b);};
  const points=[
    ['miss initial registration',[0,4000,5100,7580,12200,15050,19600,70000]],
    ['observe once, repeatedly render and rewind; skip draw', [0,4680,4680,4660,6500,8100,12200,15050,19600,70000]],
    ['observe draw, skip Bell', [0,4680,7580,4500,7580,13500,15050,19600,70000]],
    ['cancel while lit', [0,4680,'cancel',7580,12200,15050,19600]]
  ];
  try{return points.map(([id,times])=>{
   set(base);const calls=[],cancelled=[],observations=[];
   const stories=createOfficeStories({scene,mountBoss,onCue:(name,opts)=>calls.push({name,id:opts.id}),cancelCues:p=>cancelled.push(p)});
   try{
    if(!stories.begin({kind:'smoke-break',id,character:'aureus',basePose:base,start:0,attachments:attachments(),resolveContact:solve}))throw Error('Story did not admit');
    for(const time of times){
      if(time==='cancel'){stories.cancel();continue;}
      const frame=stories.sample(time);set({...base,...frame.pose});stories.updateContacts(attachments());stories.updateContacts(attachments());
      const s=stories.snapshot();observations.push({time,elapsed:s?.elapsedMs??null,lit:s?.lit,dragged:s?.dragged,payoff:s?.payoff,cues:calls.length});
    }
    return {id,calls,cancelled,observations,art:svg.querySelectorAll('[data-office-story-part]').length};
   }finally{stories.dispose();}
  });}finally{cast.destroy();}
 });
 const expected=[[],['office-lighter'],['office-lighter','office-drag','office-extinguish'],['office-lighter']];
 for(const [index,row] of report.cases.entries()){
   assert.deepEqual(row.calls.map(c=>c.name),expected[index]);
   assert.ok(row.calls.every(c=>c.id.startsWith('office-story-'+row.id+'-')));
   assert.deepEqual(row.cancelled,['office-story-'+row.id+'-']);assert.equal(row.art,0);
   assert.equal(row.observations.at(-1).elapsed,null);
 }
 assert.equal(report.cases[1].observations[3].elapsed,4680);
 assert.equal(report.cases[2].observations[3].elapsed,7580);
 assert.deepEqual(host.errors,[]);report.complete=true;
}finally{
 report.served=host.sources.current;report.errors=host.errors;
 await writeFile(new URL('./g4-story-late-steps.json',import.meta.url),JSON.stringify(report,null,2)+'\n');
 await context.close();await host.close();
}
