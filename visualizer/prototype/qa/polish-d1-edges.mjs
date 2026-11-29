// Targeted regressions found by independent D1 review.
import assert from 'node:assert/strict';
import {mkdir,readFile,writeFile} from 'node:fs/promises';
import path from 'node:path';
import {setup} from './polish-a-review-browser.mjs';
import {advance,assertWide,begin,check,click,configure,provenance,read,sha} from './polish-d1-browser.mjs';

const out=process.argv[2]&&path.resolve(process.argv[2]);
if(!out)throw Error('Usage: node qa/polish-d1-edges.mjs OUTPUT');
await mkdir(out,{recursive:true});
const h=await setup(),pin=await provenance(),checks=[];
pin.harness['polish-d1-edges.mjs']=sha(await readFile(new URL(import.meta.url)));
let completed=false,failure=null;
async function waitHold(page){
  for(let i=0;i<100;i++){
    const s=await read(page);if(s.c.phase==='hold')return s;
    await advance(page,96);
  }
  throw Error('Expected a visible held shot');
}
async function rawSvg(){
  const {page,context}=await h.pageFor('current',{controlled:true,seed:.69,viewport:{width:1920,height:1080}});
  try{
    await configure(page,'nexus');await click(page,'cinema-toggle');await advance(page,20544);
    await begin(page,'desk-keepsake');const before=await waitHold(page);
    assert.equal(before.desk.canInteract,true);
    const point=await page.evaluate(()=>{
      const prop=document.querySelector('[data-desk-prop]'),rect=prop.getBoundingClientRect();
      const button=document.querySelector('#desk-object-action').getBoundingClientRect();
      for(let y=Math.max(0,Math.floor(rect.y));y<rect.bottom;y++){
        for(let x=Math.max(0,Math.floor(rect.x));x<rect.right;x++){
          const px=x+.5,py=y+.5;
          if(px>=button.left&&px<button.right&&py>=button.top&&py<button.bottom)continue;
          const painted=document.elementFromPoint(px,py);
          if(painted?.closest('[data-desk-prop]')===prop)return {x:px,y:py,tag:painted.tagName};
        }
      }
      return null;
    });
    assert.ok(point,'painted prop is exposed outside its HTML target');
    const count=()=>page.evaluate(()=>pixelPreview.trace().filter(e=>e.kind==='desk.interact').length);
    const prior=await count();await page.mouse.move(point.x,point.y);await page.mouse.down();
    const down=await read(page);assert.equal(down.view,before.view);assert.equal(down.c.interactionActive,true);
    await advance(page,96);assert.equal((await read(page)).view,before.view);
    await page.mouse.up();assertWide(await read(page));assert.equal(await count(),prior+1);
    checks.push({kind:'raw-svg-activation',point,heldView:before.view,activated:1});
  }finally{await context.close();}
}
async function workRole(role){
  const {page,context}=await h.pageFor('current',{controlled:true,seed:.69});
  try{
    await configure(page,'pixel');await advance(page,20544);await begin(page,'work');
    await page.evaluate(async()=>{
      for(let i=0;i<1000;i++){
        if(pixelPreview.getMotion().phase.startsWith('Writing with the nib'))return;
        await window.__advance(16,16);
      }
      throw Error('Writing passage unavailable');
    });
    if(role)await click(page,'demo-'+role);
    return await page.evaluate(async role=>{
      const frames=[];
      for(let i=0;i<165;i++){
        const c=pixelPreview.getCamera();
        frames.push({t:pixelPreview.getSensory().animationTime,role:role?pixelPreview.getState()[role]:false,phase:c.phase});
        await window.__advance(16,16);
      }
      return frames;
    },role);
  }finally{await context.close();}
}
async function roles(){
  const control=await workRole(null),open=control.find(f=>f.phase==='enter');
  assert.ok(open,'matched unchallenged work owns an actual shot');
  for(const role of ['director','continuity']){
    const frames=await workRole(role),active=frames.filter(f=>f.role);
    assert.ok(active.length>45&&active[0].t<=open.t&&active.at(-1).t>=open.t,'visible opportunity coincides with role');
    assert.ok(active.every(f=>f.phase==='wide'),'role keeps writing wide');
    checks.push({kind:role,unblockedAdmission:open.t,activeFrames:active.length,first:active[0].t,last:active.at(-1).t});
  }
}
async function artwork(){
  const {page,context}=await h.pageFor('current',{controlled:true,seed:.69});
  try{
    await configure(page,'pixel');await advance(page,20544);await begin(page,'duck-squeak');
    const active=await waitHold(page);
    const face=page.locator('[data-part="pixel-head"] image[href*="pixel-front-expression-study-v1"]').first();
    const response=page.waitForResponse(r=>r.url().endsWith('/d1-test-missing-face.png'));
    await face.evaluate(n=>n.setAttribute('href','./d1-test-missing-face.png'));
    const status=(await response).status();assert.equal(status,404);
    await page.waitForFunction(()=>!document.querySelector('#media-fallback').hidden&&
      document.querySelector('#media-fallback').textContent.includes('Pixel artwork could not load'),null,{polling:40});
    const missing=await read(page);assert.equal(missing.time,active.time);assertWide(missing);assert.equal(missing.c.reason,'missing-artwork');
    await check(page,'office-life',false);await advance(page,58000);await begin(page,'wrist-check');await advance(page,1500);
    const guarded=await read(page);assert.equal(guarded.desk.kind,'wrist-check');assertWide(guarded);
    await advance(page,2400);await page.locator('#media-fallback button').evaluate(b=>b.click());
    await page.waitForFunction(()=>document.querySelector('#media-fallback').hidden&&!pixelPreview.getIdle().appearanceLoading,null,{polling:40});
    await advance(page,256);await begin(page,'duck-squeak');const restored=await waitHold(page);
    assert.equal(restored.c.shot,'duck-squeak');
    for(const s of [missing,guarded,restored]){assert.deepEqual(s.facts,active.facts);assert.deepEqual(s.journal,active.journal);}
    checks.push({kind:'active-artwork-loss-and-retry',status,at:active.time,blockedAt:guarded.time,restoredAt:restored.time});
  }finally{await context.close();}
}
try{
  await rawSvg();await roles();await artwork();
  assert.equal(h.errors.length,1);assert.match(h.errors[0],/^404 .*d1-test-missing-face\.png$/);completed=true;
}catch(e){failure=e.stack;throw e;}finally{
  try{await writeFile(path.join(out,'reported-defects.json'),JSON.stringify({completed,failure,...pin,browser:h.browser.version(),
    method:'Trusted physical mouse over exposed SVG, matched controlled role routes, real native SVG load error and ordinary Retry.',checks,sources:h.sources.current,expected404:h.errors},null,2)+'\n');}
  finally{await h.close();}
}
console.log(JSON.stringify({checks:checks.length}));
