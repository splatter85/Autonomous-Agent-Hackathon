import {writeFile} from 'node:fs/promises';
import path from 'node:path';
import {pathToFileURL} from 'node:url';
const [repo, output] = process.argv.slice(2);
const qa = path.join(repo, 'visualizer/prototype/qa');
const {setup} = await import(pathToFileURL(path.join(qa, 'polish-a-review-browser.mjs')));
const {configure} = await import(pathToFileURL(path.join(qa, 'polish-d1-browser.mjs')));
const browser = await setup();
const centers = {intake:[369,663.5],completed:[1283.5,54],dispatch:[1142.5,482],
  review:[1033,735],director:[457,64],continuity:[1078,64]};
const rows = [];
try {
  for (const cast of ['pixel','nexus','atlas','aureus']) {
    const {page, context} = await browser.pageFor('current',{controlled:false, viewport:{width:1440,height:900}});
    try {
      // Native RAF is needed to distinguish a prepaint sample from a presented frame.
      await configure(page,cast);
      await page.evaluate(centers=>{
        const svg = document.querySelector('#workstation');
        const samples = window.__samples = [];
        let start;
        const measure = label => {
          const m=svg.getScreenCTM();
          const miss=Object.entries(centers).filter(([key,[x,y]])=>{
            const p=new DOMPoint(x,y).matrixTransform(m);
            const el=document.querySelector('[data-status-target="'+key+'"]');
            const r=el.getBoundingClientRect();
            return el.hidden||p.x<r.left||p.x>r.right||p.y<r.top||p.y>r.bottom;
          }).map(([key])=>key);
          samples.push({label,ms:performance.now()-start,miss});
        };
        const observer = new ResizeObserver(()=>{ if(start!==undefined)measure('resize-observer') });
        observer.observe(document.querySelector('.stage-wrap'));
        document.addEventListener('click',e=>{
          if(!e.target.closest('#cinema-toggle'))return;
          start=performance.now();measure('click-bubble');
          queueMicrotask(()=>measure('microtask'));
          requestAnimationFrame(()=>{measure('prepaint-1');requestAnimationFrame(()=>{measure('prepaint-2');
            requestAnimationFrame(()=>measure('prepaint-3'));});});
        },{once:true});
      },centers);
      await page.locator('#cinema-toggle').click();
      await page.waitForFunction(()=>window.__samples.some(s=>s.label==='prepaint-3'),null,{polling:10});
      const samples = await page.evaluate(()=>window.__samples);
      const file='native-cinema-'+cast+'.jpg';
      await page.locator('#workstation').screenshot({path:path.join(output,file),type:'jpeg',quality:92});
      rows.push({cast,file,samples,selected:await page.evaluate(()=>{const {character,room}=pixelPreview.getMotion();return {character,room}})});
    } finally { await context.close(); }
  }
  await writeFile(path.join(output,'native-cinema-paints.json'),JSON.stringify({browser:browser.browser.version(),rows,sources:browser.sources.current,errors:browser.errors},null,2)+'\n');
} finally { await browser.close(); }
