// Each recipe runs in a fresh Studio session served by the immutable standalone G export.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {createServer} from 'node:http';
import {createRequire} from 'node:module';
import {mkdir,readFile,readdir,realpath,writeFile} from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';

const {chromium}=createRequire(import.meta.url)(process.env.PLAYWRIGHT_MODULE||'playwright');
const [releaseArg,outArg,pin,extraRecipe]=process.argv.slice(2);
assert.ok(extraRecipe===undefined||['--desk-pop','--celebrations'].includes(extraRecipe),'Unknown recipe option');
if(!releaseArg||!outArg||!/^[0-9a-f]{40}$/.test(pin??''))throw new Error('Usage: node qa/polish-g-export-recipes.mjs STANDALONE EMPTY_OUTPUT SOURCE_COMMIT');
const release=await realpath(releaseArg),out=path.resolve(outArg),sha=b=>createHash('sha256').update(b).digest('hex');
assert.ok(out!==release&&!out.startsWith(release+path.sep));await mkdir(out,{recursive:true});assert.deepEqual(await readdir(out),[]);
const manifestBytes=await readFile(path.join(release,'viewer-release.json')),m=JSON.parse(manifestBytes);
assert.equal(m.sourceCommit,pin);
const report={pin,release,manifestSha256:sha(manifestBytes),served:{},cases:[],errors:[]};
const types={'.html':'text/html','.js':'text/javascript','.mjs':'text/javascript','.css':'text/css','.json':'application/json','.png':'image/png','.svg':'image/svg+xml','.jpg':'image/jpeg','.webp':'image/webp'};
const server=createServer(async(req,res)=>{
  try{
    const name=decodeURIComponent(new URL(req.url,'http://localhost').pathname.slice(1));
    if(name==='favicon.ico'){res.writeHead(204).end();return;}
    assert.ok(Object.hasOwn(m.files,name),name);const file=await realpath(path.join(release,name));assert.ok(file.startsWith(release+path.sep));
    const b=await readFile(file),h=sha(b);assert.equal(h,m.files[name].sha256);assert.equal(b.length,m.files[name].bytes);
    report.served[name]=h;res.writeHead(200,{'Content-Type':types[path.extname(name)]??'application/octet-stream','Cache-Control':'no-store'}).end(b);
  }catch(error){report.errors.push(String(error));res.writeHead(404).end();}
});
await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
const origin='http://127.0.0.1:'+server.address().port,browser=await chromium.launch({headless:true,args:['--mute-audio']});report.browser=browser.version();
async function caseRun({id,character,room,marks,still}){
  const context=await browser.newContext({viewport:{width:1536,height:960},deviceScaleFactor:1,reducedMotion:'no-preference',serviceWorkers:'block'}),requests=[];
  try{
    await context.route('**/*',async route=>{
      const url=new URL(route.request().url());
      if(url.protocol==='blob:'||url.protocol==='data:')return route.continue();
      requests.push(url.pathname);
      if(url.origin!==origin||/observation-source|automatic-dj\.config|\/music\/|maintained-observation/.test(url.pathname)){
        report.errors.push('Unexpected Studio request '+url);return route.abort();
      }
      return route.continue();
    });
    await context.addInitScript(()=>{
      window.proof={storage:[],audio:0};
      for(const [target,names] of [[Storage.prototype,['getItem','setItem','removeItem','clear']],[IDBFactory.prototype,['open','deleteDatabase']],[LockManager.prototype,['request']]]){
        for(const name of names){const fn=target[name];target[name]=function(...args){window.proof.storage.push(name);return Reflect.apply(fn,this,args);};}
      }
      const Audio=window.AudioContext;
      window.AudioContext=new Proxy(Audio,{construct(target,args,newTarget){window.proof.audio++;return Reflect.construct(target,args,newTarget);}});
    });
    const page=await context.newPage();page.on('pageerror',e=>report.errors.push(e.message));
    page.on('requestfailed',r=>report.errors.push(r.failure()?.errorText+' '+r.url()));
    page.on('response',r=>{if(r.status()>=400)report.errors.push(r.status()+' '+r.url());});
    await page.goto(origin+'/prototype/test-studio.html',{waitUntil:'networkidle'});
    await page.waitForFunction(()=>!document.getElementById('context').disabled);
    assert.equal(await page.locator('[data-event-id="'+id+'"]').count(),1);
    const frame=await (await page.locator('#viewer').elementHandle()).contentFrame(),rows=[];
    for(const [i,ms] of marks.entries()){
      if(!i)await frame.evaluate(({id,character,room,ms})=>visualizerStudio.run(id,{character,room,sound:false,speed:2,captureAtMs:ms}),{id,character,room,ms});
      else await frame.evaluate(ms=>visualizerStudio.command('capture-next',ms),ms);
      await frame.waitForFunction(()=>visualizerStudio.status().capture?.reached||visualizerStudio.status().error,null,{timeout:18000});
      const info=await frame.evaluate(()=>{
        const s=visualizerStudio.status();
        return {event:s.activeId,phase:s.phase,clock:s.capture,story:s.story,wardrobe:s.wardrobe,deskPop:s.deskPop,rocket:pixelPreview.getLife().rocket,source:s.source,observation:pixelPreview.getObservation(),paused:s.paused,error:s.error};
      });
      assert.equal(info.error,null);assert.equal(info.event,id);assert.equal(info.source,'synthetic-only');assert.equal(info.observation,null);
      assert.ok(info.paused);assert.ok(Math.abs(info.clock.elapsedMs-ms)<1e-6);
      if(info.story){
        assert.ok(Math.abs(info.story.elapsedMs-ms)<1e-6);
        if(ms===4680)assert.ok(info.story.lit&&info.story.contacts.flameGap<3);
        if(ms===7580)assert.ok(info.story.dragged&&info.story.contacts.mouthGap<3);
        if(ms===12200)assert.ok(info.story.boss&&info.story.payoff);
        if(ms===15050)assert.ok(info.story.extinguished&&info.story.contacts.trayGap<3);
        if(ms===18400)assert.deepEqual(info.story.owners,{tray:'storage',cigarette:'storage',lighter:'storage'});
      }else if(id==='office.desk-pop'){
        const d=info.deskPop;
        assert.ok(d?.witness&&Math.abs(d.elapsedMs-ms)<1e-6);
        assert.equal(d.witness.id,d.id);assert.equal(d.count,1);
        const expected=ms<2650?'descending':ms<12650?'holding':ms<13500?'retracting':'absent';
        assert.equal(d.scoreboard.phase,expected);
        const boardMounted=await frame.locator('[data-desk-pop-board]').count();
        assert.equal(boardMounted,expected==='absent'?0:1);
        if(ms>=5000)assert.equal(d.shot,null);
      }else if(id==='office.fireworks'){
        assert.ok(info.rocket&&Math.abs(info.rocket.elapsedMs-ms)<1e-6);
        assert.equal(info.rocket.launched,ms>=2800);assert.equal(info.rocket.reported,ms>=3300);
      }else{
        assert.ok(Math.abs(info.wardrobe.elapsedMs-ms)<1e-6);assert.equal(info.wardrobe.owner,ms===1600||ms===8000?'right':ms===9600?null:'head');
      }
      if(ms===still){
        const file=character+'-'+(info.story?'bell':info.deskPop?'scoreboard':info.rocket?'rocket':'country')+'.jpg';
        const shot=await frame.locator('#workstation').screenshot({path:path.join(out,file),type:'jpeg',quality:90});info.still={file,sha256:sha(shot)};
        const png=await frame.evaluate(async()=>{
          const x=await visualizerStudio.capture(),bitmap=await createImageBitmap(x.blob),c=document.createElement('canvas');
          c.width=64;c.height=36;const g=c.getContext('2d');g.drawImage(bitmap,0,0,64,36);const p=g.getImageData(0,0,64,36).data;let bright=0,dark=0;
          for(let i=0;i<p.length;i+=4){const max=Math.max(p[i],p[i+1],p[i+2]);if(max>175)bright++;if(max<80)dark++;}
          const result={metadata:x.metadata,bytes:x.blob.size,width:bitmap.width,height:bitmap.height,bright,dark};
          bitmap.close();return result;
        });
        assert.equal(png.width,1536);assert.equal(png.height,865);assert.ok(png.bright>90&&png.dark>90&&png.bytes>15000);
        assert.equal(png.metadata.targetMs,ms);assert.equal(png.metadata.eventId,id);
        if(info.story)assert.equal(png.metadata.ownership.story.id,info.story.id);
        else if(info.deskPop)assert.equal(png.metadata.ownership.deskPop.witness.id,info.deskPop.id);
        else if(info.rocket)assert.equal(png.metadata.eventId,'office.fireworks');
        else assert.equal(png.metadata.ownership.wardrobe.owner,'head');
        info.png=png;
      }
      rows.push(info);
    }
    await frame.evaluate(()=>visualizerStudio.command('stop'));
    const cleanup=await frame.evaluate(()=>({running:visualizerStudio.status().running,ready:visualizerStudio.status().capabilities.capture,
      nodes:document.querySelectorAll('[data-office-story-part],[data-cowboy-hat],[data-hat-dressing="clip"],[data-desk-pop-board],[data-celebration="desk-pop"],[data-desk-pop-casing],[data-ceiling-impact],[data-rocket],[data-rocket-lighter],[data-rocket-effects],[data-pistol-palm],[data-desk-pop-witness]').length,proof:window.proof}));
    assert.deepEqual(cleanup,{running:false,ready:false,nodes:0,proof:{storage:[],audio:0}});
    assert.deepEqual(await page.evaluate(()=>window.proof),{storage:[],audio:0});
    return {id,character,room,rows,cleanup,requestCount:requests.length};
  }finally{await context.close();}
}
try{
  if(extraRecipe!=='--celebrations'){
  report.cases.push(await caseRun({id:'office.smoke-break',character:'pixel',room:'bright',marks:[2300,4680,7580,8620,12200,15050,18400],still:12200}));
  report.cases.push(await caseRun({id:'office.country-hat',character:'aureus',room:'study',marks:[1600,2400,4600,8000,9600],still:4600}));
  }
  if(extraRecipe==='--celebrations'){
    report.cases.push(await caseRun({id:'office.fireworks',character:'pixel',room:'bright',marks:[720,1568,2400,2912,3312,4160],still:3312}));
    report.cases.push(await caseRun({id:'office.desk-pop',character:'nexus',room:'study',marks:[1880,1970,2050,3300,5000,12300,13000,13800],still:5000}));
    for(const module of ['celebration-reach.mjs','rocket-performance.mjs','desk-pop-shot.mjs','desk-pop-board.mjs'])assert.ok(report.served['prototype/'+module]);
  }
  if(extraRecipe==='--desk-pop'){
    report.cases.push(await caseRun({id:'office.desk-pop',character:'atlas',room:'observatory',
      marks:[1880,1970,2050,3300,5000,12300,13000,13800],still:5000}));
    for(const module of ['desk-pop-shot.mjs','desk-pop-board.mjs'])assert.ok(report.served['prototype/'+module]);
  }
  assert.deepEqual(report.errors,[]);report.passed=true;
}finally{
  report.driverSha256=sha(await readFile(fileURLToPath(import.meta.url)));
  await writeFile(path.join(out,'receipt.json'),JSON.stringify(report,null,2)+'\n');await browser.close();await new Promise(resolve=>server.close(resolve));
}
console.log('Passed cold standalone G recipes in',report.cases.length,'fresh Studio sessions.');
