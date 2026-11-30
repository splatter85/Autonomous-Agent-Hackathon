// Windows Chromium audit of the rendered office performances through their ordinary preview controls.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {mkdir,writeFile} from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {setup} from './polish-a-review-browser.mjs';

const reportRoot=process.argv[2];
if(!reportRoot)throw new Error('Usage: node qa/polish-h-entertainment-review.mjs NEW_OUTPUT [BASE_COMMIT] [CAST]');
const output=path.resolve(reportRoot);
const baseline=process.argv[3];
const selected=process.argv[4];
const repo=fileURLToPath(new URL('../../../',import.meta.url));
const head=execFileSync('git',['rev-parse','HEAD'],{cwd:repo,encoding:'utf8'}).trim();
const version=baseline?'base':'current';
const pairs=[['pixel','bright'],['nexus','study'],['atlas','observatory'],['aureus','conservatory']].filter(([cast])=>!selected||cast===selected);
const cases=[
 ['thumbs',2800,[[300,'Raise'],[820,'Approval'],[1760,'Dwell'],[2520,'Lower']]],
 ['hat',8200,[[1728,'Lift'],[2576,'Seat'],[4192,'Wear'],[5568,'Retrieve'],[6624,'Lower']]],
 ['popper',3400,[[704,'Raise'],[1392,'Release'],[1600,'Spread'],[1840,'Peak'],[2112,'Start falling'],[2432,'Fall'],[2816,'Fade'],[3024,'Lower']]],
 ['blower',3800,[[768,'Raise'],[1200,'Compress'],[1856,'Unfurl'],[2512,'Retract'],[3440,'Lower']]],
 ['fireworks',4800,[[864,'Retrieve'],[1600,'Ignition'],[2544,'Anticipation'],[3056,'Flight'],[3440,'Report'],[4368,'Fade']]],
 ['smoke-break',20600,[[2400,'Set tray'],[4672,'Light'],[5616,'Stow lighter'],[7328,'Drag'],[8624,'Exhale'],[12208,'Reprimand'],[15056,'Extinguish'],[18400,'Stow']]],
 ['desk-pop',14000,[[1440,'Raise'],[1872,'Flash'],[1968,'Recoil and casing'],[2064,'Impact'],[2704,'Debris'],[3504,'Lower'],[5008,'Board holds'],[13008,'Retract']]],
 ['birthday',42000,[[4000,'Enter'],[7600,'Table and cake'],[10800,'Raise banner'],[15808,'Gather'],[34000,'Lower banner'],[40304,'Exit']]],
];
const artifactSelectors='[data-celebration],[data-popper-confetti],[data-office-story-part],[data-desk-pop-board],[data-desk-pop-casing],[data-ceiling-impact],[data-hat-dressing],[data-office-prop="birthday-banner"],[data-office-prop="birthday-table"],[data-office-prop="cake"]';
await mkdir(output,{recursive:false});
const host=await setup({baseline});
const result={version,source:baseline||head,browser:host.browser.version(),cases:[],cuts:[]};
try {
 const sheet=await host.browser.newPage();
 async function putSheet(filename,frames) {
  const jpg=await sheet.evaluate(async rows=>{
   const images=await Promise.all(rows.map(async({label,base64})=>{
    const image=new Image();
    image.src='data:image/jpeg;base64,'+base64;
    await image.decode();
    return {label,image};
   }));
   const width=560,height=337,canvas=document.createElement('canvas');
   canvas.width=width*2;canvas.height=height*Math.ceil(images.length/2);
   const ctx=canvas.getContext('2d');
   ctx.fillStyle='#182421';ctx.fillRect(0,0,canvas.width,canvas.height);
   ctx.fillStyle='#f8f0dc';ctx.font='15px Arial';
   images.forEach(({label,image},i)=>{
    const x=(i%2)*width,y=Math.floor(i/2)*height;
    ctx.fillText(label,x+7,y+16);
    ctx.drawImage(image,x,y+22,width,width*image.height/image.width);
   });
   return canvas.toDataURL('image/jpeg',.90).split(',')[1];
  },frames.map(({label,data})=>({label,base64:data.toString('base64')})));
  await writeFile(path.join(output,filename),Buffer.from(jpg,'base64'));
 }
 async function ready(page,character,room) {
  await page.evaluate(async({character,room})=>{
   for(const [id,checked] of [['office-life',true],['idle-motion',false],['auto-rotate',false],['atmosphere-enabled',false],['reduced-motion',false]]){
    const control=document.getElementById(id);control.checked=checked;control.dispatchEvent(new Event('change',{bubbles:true}));
   }
   if(pixelPreview.getMotion().character!==character)document.querySelector('[data-character="'+character+'"]').click();
   await window.__advance(96,16);
   if(pixelPreview.getMotion().room!==room)document.querySelector('[data-room="'+room+'"]').click();
  },{character,room});
  for(let i=0;i<30;i++){
   await page.evaluate(()=>window.__advance(96,16));
   const hasAppearance=await page.evaluate(({character,room})=>{
    const motion=pixelPreview.getMotion();
    return motion.character===character&&motion.room===room&&!pixelPreview.getIdle().appearanceLoading;
   },{character,room});
   if(hasAppearance)return;
   await new Promise(resolve=>setTimeout(resolve,40));
  }
  throw new Error('Appearance failed to settle for '+character+'/'+room);
 }
 function facts(page) {
  return page.evaluate(()=>({work:pixelPreview.getState(),observation:pixelPreview.getObservation(),discoveries:pixelPreview.getDiscoveries()}));
 }
 async function admit(page,kind) {
  const result=await page.evaluate(async kind=>{
   document.getElementById('life-kind').value=kind;
   document.getElementById('preview-life').click();
   for(let i=0;i<100;i++){
    await window.__advance(16,16);
    const state=pixelPreview.getLife();
    if(state.foreground===kind||state.background===kind)return pixelPreview.getSensory().animationTime;
    if(state.shotError||state.storyError)throw new Error(state.shotError||state.storyError);
   }
   return null;
  },kind);
  assert.notEqual(result,null,'ordinary preview admission for '+kind);
 }
 async function advance(page,ms) {
  await page.evaluate(ms=>window.__advance(ms,16),ms);
 }
 async function advancePopper(page,ms,time){
  return page.evaluate(async({ms,time})=>{
   const rows=[],svg=document.getElementById('workstation');
   const point=(node,x=0,y=0)=>{
    const matrix=node?.getCTM();
    if(!matrix)return null;
    const p=new DOMPoint(x,y).matrixTransform(svg.getCTM().inverse().multiply(matrix));
    return {x:p.x,y:p.y};
   };
   for(let step=16;step<=ms;step+=16){
    await window.__advance(16,16);
    const prop=svg.querySelector('[data-celebration="popper"]');
    const paper=svg.querySelector('[data-popper-confetti]');
    const oldPaper=prop?.querySelector('[data-confetti]');
    const rim=prop?.querySelector('[data-popper-rim]');
    rows.push({time:time+step,rim:rim?point(rim):point(prop,2,-42),anchor:point(paper),
     opacity: +(paper?.getAttribute('opacity')??oldPaper?.getAttribute('opacity')??0),
     paper:point(paper?.firstElementChild??oldPaper,0,oldPaper?-44:0),
     heldPaper:!!oldPaper,owner:paper?.parentNode.getAttribute('data-layer')??null});
   }
   return rows;
  },{ms,time});
 }
 async function view(page) {
  return page.evaluate(selector=>{
   const life=pixelPreview.getLife(),svg=document.getElementById('workstation');
   const visible=(el)=>{
    const style=getComputedStyle(el),rect=el.getBoundingClientRect();
    return style.display!=='none'&&style.visibility!=='hidden'&&+style.opacity>0&&rect.width>0&&rect.height>0;
   };
   const art=[...svg.querySelectorAll(selector)].map(el=>({
    tag:el.getAttributeNames().find(name=>name.startsWith('data-')&&name!=='data-story-id'),
    part:el.getAttribute('data-celebration')||el.getAttribute('data-office-story-part'),
    owner:el.getAttribute('data-hand-owned'),
    parent:el.parentNode.getAttribute('data-headwear-mount'),
    visible:visible(el),transform:el.getAttribute('transform')
   }));
   return {foreground:life.foreground,background:life.background,story:life.story,shot:life.shot,board:life.scoreboard,deskPops:life.deskPops,art,
    visibleEffects:Object.fromEntries(['data-confetti','data-firework-burst','data-ceiling-chip','data-pop-puff'].map(attr=>[attr,[...svg.querySelectorAll('['+attr+']')].filter(visible).length])),
    storyError:life.storyError,shotError:life.shotError,viewBox:svg.getAttribute('viewBox')};
  },artifactSelectors);
 }
 async function freeze(page,label) {
  const data=await page.locator('#workstation').screenshot({type:'jpeg',quality:90});
  return {label,data};
 }
 async function performance(page,character,room,[kind,duration,marks],pass=1) {
  const prefix=character+'-'+kind+(pass===1?'':'-'+pass),frames=[],snapshots=[],motion=[];
  await admit(page,kind);
  let time=0;
  for(const [at,label] of marks){
   if(kind==='popper')motion.push(...await advancePopper(page,at-time,time));
   else await advance(page,at-time);
   time=at;
   const frame=await freeze(page,at+' ms · '+label);
   if(['smoke-break','desk-pop','popper'].includes(kind)&&pass===1)await writeFile(path.join(output,prefix+'-'+at+'.jpg'),frame.data);
   frames.push(frame);
   snapshots.push({at,label,...await view(page)});
  }
  const remaining=Math.ceil((duration-time+192)/16)*16;
  if(kind==='popper')motion.push(...await advancePopper(page,remaining,time));
  else await advance(page,remaining);
  const end=await view(page);
  frames.push(await freeze(page,'Restored room'));
  if(kind==='popper'&&!baseline){
   const visible=motion.filter(frame=>frame.anchor);
   const first=visible[0];
   assert.ok(first&&visible.length>=100,'full detached paper flight');
   assert.equal(first.owner,'props','room owns released paper');
   const distance=(a,b)=>Math.hypot(a.x-b.x,a.y-b.y);
   assert.ok(distance(first.anchor,first.rim)<.001,'first visible paper starts from the actual rim');
   assert.ok(visible.every(frame=>distance(frame.anchor,first.anchor)<.001),'origin stays fixed');
   assert.ok(Math.max(...visible.map(frame=>distance(frame.rim,first.rim)))>60,'held tube lowers independently before the paper clears');
   assert.ok(visible.at(-1).opacity<.001,'paper fades completely before it is removed');
   assert.ok(motion.every(frame=>!frame.heldPaper),'no particle belongs to the moving hand');
  }
  await putSheet(prefix+'.jpg',frames);
  assert.equal(end.foreground,null,prefix);
  assert.equal(end.background,null,prefix);
  assert.equal(end.board.phase,'absent',prefix);
  assert.equal(end.art.length,0,prefix);
  assert.ok(snapshots.every(frame=>!frame.storyError&&!frame.shotError),prefix);
  result.cases.push({character,room,kind,pass,snapshots,end,sheet:prefix+'.jpg',...(motion.length?{motion}:{})});
  console.log(prefix);
 }
 for(const [character,room] of pairs){
  const {page,context}=await host.pageFor(version,{controlled:true,viewport:{width:1536,height:1000}});
  try {
   await ready(page,character,room);
   const initial=await facts(page);
   for(const scenario of cases)await performance(page,character,room,scenario);
   if(character==='pixel'){
    const desk=cases.find(([kind])=>kind==='desk-pop');
    for(const pass of [2,3])await performance(page,character,room,[desk[0],desk[1],desk[2].filter(([at])=>at===1872||at===1968||at===2704||at===5008)],pass);
   }
   assert.deepEqual(await facts(page),initial,character+' decorative previews alter work/discovery facts');
  }finally{await context.close();}
 }
 const cuts=[
  {kind:'smoke-break',cut:'work',at:12208,button:'play-cycle'},
  {kind:'smoke-break',cut:'hidden',at:4672},
  {kind:'desk-pop',cut:'stop-before-flash',at:1440,button:'stop-cycle',expect:0},
  {kind:'desk-pop',cut:'work-during-board',at:5008,button:'play-cycle',expect:1},
  {kind:'desk-pop',cut:'room-during-board',at:5008,expect:1},
  {kind:'hat',cut:'reduced-motion',at:4192},
  {kind:'popper',cut:'replace-with-blower',at:1856}
 ];
 if(!selected)for(const {kind,cut,at,button,expect} of cuts){
  const {page,context}=await host.pageFor(version,{controlled:true,viewport:{width:1536,height:1000}});
  try {
   await ready(page,'pixel','bright');
   await admit(page,kind);
   await advance(page,at);
   const before=await view(page),frames=[await freeze(page,kind+' · before '+cut)];
   assert.ok(before.art.some(a=>a.visible),cut+' must interrupt visible artwork');
   if(button)await page.evaluate(id=>document.getElementById(id).click(),button);
   else if(cut==='hidden')await page.evaluate(()=>{
    Object.defineProperty(document,'hidden',{configurable:true,value:true});
    document.dispatchEvent(new Event('visibilitychange'));
   });
   else if(cut==='room-during-board')await page.evaluate(()=>document.querySelector('[data-room="study"]').click());
   else if(cut==='reduced-motion')await page.evaluate(()=>{
    const input=document.getElementById('reduced-motion');
    input.checked=true;
    input.dispatchEvent(new Event('change',{bubbles:true}));
   });
   else if(cut==='replace-with-blower')await admit(page,'blower');
   await advance(page,128);
   const after=await view(page);
   frames.push(await freeze(page,'After '+cut));
   const stillHasOriginalArt=after.art.some(a=>a.part===kind||kind==='smoke-break'&&a.tag==='data-office-story-part');
   assert.equal(stillHasOriginalArt,false,cut);
   assert.equal(after.board.phase,'absent',cut);
   assert.ok(!after.art.some(a=>a.tag==='data-popper-confetti'),cut+' clears loose paper');
   if(Number.isInteger(expect))assert.equal(after.deskPops,expect,cut);
   await advance(page,16000);
   const settled=await view(page);
   assert.equal(settled.art.length,0,cut);
   if(Number.isInteger(expect))assert.equal(settled.deskPops,expect,cut);
   frames.push(await freeze(page,'After original event would have completed'));
   const file='cut-'+cut+'.jpg';
   await putSheet(file,frames);
   result.cuts.push({kind,cut,at,before,after,settled,sheet:file});
  }finally{await context.close();}
 }
 assert.deepEqual(host.errors,[]);
} finally {
 await writeFile(path.join(output,'report.json'),JSON.stringify({...result,served:host.sources[version],errors:host.errors},null,2)+'\n');
 await host.close();
}
