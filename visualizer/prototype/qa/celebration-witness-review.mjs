import {setup} from './polish-a-review-browser.mjs';
import {mkdir,writeFile} from 'node:fs/promises';
import assert from 'node:assert/strict';
import path from 'node:path';
const dir=process.argv[2];assert.ok(dir);await mkdir(dir,{recursive:true});
const h=await setup(),results=[];
try{
 const {page,context}=await h.pageFor('current',{controlled:true,viewport:{width:1536,height:1100}});
 await page.evaluate(async()=>{for(const id of ['idle-motion','atmosphere-enabled','auto-rotate','reduced-motion'])document.getElementById(id).checked=false;document.getElementById('office-life').checked=true;await window.__advance(96,16);});
 const advance=ms=>page.evaluate(ms=>window.__advance(ms,16,true),ms);
 for(let i=0;i<3;i++){
  await page.evaluate(async()=>{document.getElementById('life-kind').value='desk-pop';document.getElementById('preview-life').click();await window.__advance(16,16);});
  const frames=[];let previous=0;
  for(const ms of [960,1760,1968,2176,2608,3712,4096,13920]){
   await advance(ms-previous);previous=ms;
   const state=await page.evaluate(()=>{const l=pixelPreview.getLife(),w=document.querySelector('#workstation'),a=w.querySelector('[data-desk-pop-witness]');return {variant:l.shot?.variant,shot:l.shot?.fired,age:l.shot?.shotAge,count:l.deskPops,board:l.scoreboard.phase,foreground:l.foreground,witness:a?{variant:a.getAttribute('data-desk-pop-witness'),transform:a.getAttribute('transform'),bounds:JSON.stringify(a.getBoundingClientRect()),head:a.querySelector('[data-colleague-part="head"]')?.getAttribute('transform')}:null};});
   if(ms!==13920)await page.locator('#workstation').screenshot({type:'jpeg',quality:92,path:path.join(dir,'variant-'+i+'-'+ms+'.jpg')});
   frames.push({ms,...state});
  }
  assert.equal(frames.at(-1).board,'absent');assert.equal(frames.at(-1).foreground,null);assert.equal(frames.at(-1).witness,null);
  assert.equal(frames.at(-1).count,i+1);
  assert.ok(frames.some(f=>f.shot));
  assert.ok(frames[0].variant===i);
  assert.equal(frames.some(f=>f.witness!==null),i!==0);
  results.push({variant:i,frames});console.log('variant',i,'passed');
 }
 await context.close();
 assert.deepEqual(h.errors,[]);
}finally{await writeFile(path.join(dir,'receipt.json'),JSON.stringify({results,errors:h.errors},null,2));await h.close();}
