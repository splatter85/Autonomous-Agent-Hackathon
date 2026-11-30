// Quick deterministic art-registration witness. Continuous native recordings provide timing evidence.
import assert from 'node:assert/strict';
import {mkdir,readdir,writeFile} from 'node:fs/promises';
import path from 'node:path';
import {setup} from './polish-a-review-browser.mjs';

const [destination]=process.argv.slice(2);
assert.ok(destination,'Pass an empty private evidence directory.');
const out=path.resolve(destination);
await mkdir(out,{recursive:true});
assert.deepEqual(await readdir(out),[]);
const host=await setup({headed:true});
const report={method:'Actual visible Chromium paint at fixed Studio clock checkpoints. These stills select candidate staging for normal-clock native recording.',rows:[]};
const cases=[
 ['solo-atlas','solo','atlas','observatory','.17'],
 ['solo-lark-nexus','solo','nexus','study','.1'],
 ['solo-pip-aureus','solo','aureus','conservatory','.8'],
 ['solo-pixel','solo','pixel','bright','.17'],
 ['wrong-count-nexus','wrong-count','nexus','study','.17'],
 ['bell-join-atlas','bell-join','atlas','observatory','.17']
];
try{
 const {page,context}=await host.pageFor('current',{controlled:true,entry:'index.html?studio=1',viewport:{width:1536,height:1000}});
 try{
  await page.waitForFunction(()=>window.visualizerStudio?.status().ready,null,{polling:40});
  for(const [label,story,character,room,seed] of cases){
   await page.evaluate(async({story,character,room,seed})=>{
    await visualizerStudio.run('dance.story-'+story,{character,room,sound:false,speed:1,seed:'audit:'+seed+':0'});
    await window.__advance(4800,16,true);
   },{story,character,room,seed});
   let t=4800;
   for(const ms of [4800,6250,7400,8800]){
    if(ms>t)await page.evaluate(delta=>window.__advance(delta,16,true),ms-t);
    t=ms;
    const p=await page.evaluate(()=>{
     const s=pixelPreview.getMusicPerformance();
     return {phase:s.phase,variation:s.variation,event:s.event?.phase,beat:s.scoreBeat,recipe:s.effects?.recipe,
      slots:[...document.querySelectorAll('[data-dance-slot]')].map(n=>{const r=n.getBoundingClientRect();return [n.dataset.danceSlot,r.x,r.y,r.width,r.height];})};
    });
    assert.equal(p.variation,story);assert.ok(p.slots.length>0);
    const file=label+'-'+ms;
    await page.screenshot({path:path.join(out,file+'-aisle.png'),clip:{x:1290,y:455,width:246,height:190}});
    if(ms===6250)await page.screenshot({path:path.join(out,file+'-full.jpg'),type:'jpeg',quality:82});
    report.rows.push({file,character,room,ms,...p});
   }
   await page.evaluate(()=>visualizerStudio.command('reset'));
  }
 }finally{await context.close();}
 report.sources=host.sources.current;
 assert.deepEqual(host.errors,[]);
}finally{await host.close();await writeFile(path.join(out,'floor.json'),JSON.stringify(report,null,2)+'\n');}
