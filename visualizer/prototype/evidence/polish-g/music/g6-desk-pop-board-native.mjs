import assert from 'node:assert/strict';
import {writeFile} from 'node:fs/promises';
import {setup} from '../../../qa/polish-a-review-browser.mjs';
const host=await setup(),{context,page}=await host.pageFor('current',{controlled:false,viewport:{width:1536,height:1000}});
const report={browser:host.browser.version(),clock:'continuous native animation frames, normal Workshop, original Pixel, quiet demo'};
try{
 const result=await page.evaluate(()=>new Promise((resolve,reject)=>{
  const svg=document.querySelector('#workstation'),button=document.getElementById('stop-cycle');
  const change=(id,v)=>{const n=document.getElementById(id);n.checked=v;n.dispatchEvent(new Event('change'));};
  for(const [id,v]of [['idle-motion',false],['auto-rotate',false],['office-life',true],['atmosphere-enabled',false]])change(id,v);
  const operational=JSON.stringify(pixelPreview.getState()),discoveries=JSON.stringify(pixelPreview.getDiscoveries());
  document.getElementById('life-kind').value='desk-pop';document.getElementById('preview-life').click();
  const start=performance.now(),rows=[],positions=[],counts=[];let prev='',first=null,frames=0,released,tailFrames=0,disabledTails=0,error=0;
  function tick(t){
   frames++;const life=pixelPreview.getLife(),b=life.scoreboard,now=pixelPreview.getSensory().animationTime,board=svg.querySelector('[data-desk-pop-board]');
   const label=document.getElementById('desk-pop-count').textContent;
   if(b.phase!==prev){rows.push({phase:b.phase,sceneTime:now,realTime:t-start,visible:b.visible,y:b.position?.y,display:label});prev=b.phase;}
   if(counts.at(-1)?.count!==life.deskPops)counts.push({count:life.deskPops,time:now,label});
   if(life.shot?.fired&&!first)first={shot:life.shot,board:b,sceneTime:now,realTime:t-start};
   if(board&&b.phase!=='absent'){
    if(!life.foreground&&b.phase==='retracting'){tailFrames++;if(button.disabled)disabledTails++;}
    if(frames%8===0){
     const inv=svg.getScreenCTM().inverse();
     const pos=n=>{const m=inv.multiply(n.getScreenCTM());return new DOMPoint(n.cx?.baseVal.value??0,n.cy?.baseVal.value??0).matrixTransform(m);};
     for(const side of ['left','right']){
      const chain=pos(board.querySelector('[data-board-chain-end="'+side+'"]')),lug=pos(board.querySelector('[data-board-lug="'+side+'"]'));
      error=Math.max(error,Math.hypot(chain.x-lug.x,chain.y-lug.y));
     }
     if(b.phase==='holding')positions.push(b.position.y);
    }
   }
   if(first&&!board&&b.phase==='absent'){
    resolve({frames,rows,counts,first,tailFrames,disabledTails,maxChainGap:error,
      holdYRange:Math.max(...positions)-Math.min(...positions),count:life.deskPops,foreground:life.foreground,
      residual:svg.querySelectorAll('[data-celebration="desk-pop"],[data-desk-pop-effects],[data-desk-pop-casing],[data-desk-pop-board],[data-ceiling-impact]').length,
      workIntact:operational===JSON.stringify(pixelPreview.getState()),discoveriesIntact:discoveries===JSON.stringify(pixelPreview.getDiscoveries())});return;
   }
   if(t-start>19500){reject(Error('Panel did not finish '+JSON.stringify(rows)));return;}requestAnimationFrame(tick);
  }requestAnimationFrame(tick);
 }));
 report.result=result;
 assert.deepEqual(result.rows.map(r=>r.phase),['absent','descending','holding','retracting','absent']);
 assert.deepEqual(result.counts.map(r=>r.count),[0,1]);assert.equal(result.counts[1].label,'Desk pops 1');
 assert.equal(result.first.board.started,result.first.shot.shotTime);
 const [,entry,hold,up,gone]=result.rows;assert.ok(Math.abs(hold.sceneTime-entry.sceneTime-800)<40);
 assert.ok(Math.abs(up.sceneTime-hold.sceneTime-10000)<40&&Math.abs(gone.sceneTime-up.sceneTime-760)<40);
 assert.ok(result.tailFrames>30&&result.disabledTails===0);assert.ok(result.maxChainGap<.1&&result.holdYRange===0);
 assert.ok(result.count===1&&result.residual===0&&!result.foreground&&result.workIntact&&result.discoveriesIntact);
 assert.deepEqual(host.errors,[]);report.complete=true;
}finally{report.served=host.sources.current;report.errors=host.errors;await writeFile(new URL('./g6-desk-pop-board-native.json',import.meta.url),JSON.stringify(report,null,2)+'\n');
 await context.close();await host.close();}
