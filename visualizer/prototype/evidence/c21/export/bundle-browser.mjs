import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFile,writeFile} from 'node:fs/promises';
import {createServer} from 'node:http';
import {createRequire} from 'node:module';
import path from 'node:path';
import {pathToFileURL} from 'node:url';
const [repo, release, output] = process.argv.slice(2);
const {chromium}=createRequire(import.meta.url)(process.env.PLAYWRIGHT_MODULE || 'playwright');
const {configure}=await import(pathToFileURL(path.join(repo,'visualizer/prototype/qa/polish-d1-browser.mjs')));
const manifest=JSON.parse(await readFile(path.join(release,'viewer-release.json'),'utf8'));
const mime={'.json':'application/json','.mjs':'text/javascript','.js':'text/javascript','.html':'text/html',
  '.css':'text/css','.png':'image/png','.jpg':'image/jpeg','.jpeg':'image/jpeg','.webp':'image/webp'};
const served=new Set(),errors=[];
const server=createServer(async(req,res)=>{
  try{
    const pathname=new URL(req.url,'http://127.0.0.1').pathname;
    const key=pathname.slice(1)+(pathname.endsWith('/')?'index.html':'');
    if(!['GET','HEAD'].includes(req.method)||!Object.hasOwn(manifest.files,key)){
      if(key!=='favicon.ico')errors.push('unexpected request '+key);
      res.writeHead(404).end();return;
    }
    const bytes=await readFile(path.join(release,key));
    assert.equal(createHash('sha256').update(bytes).digest('hex'),manifest.files[key].sha256);
    served.add(key);res.writeHead(200,{'Content-Type':mime[path.extname(key)],'Cache-Control':'no-store'}).end(bytes);
  }catch(err){errors.push(err.message);res.writeHead(500).end();}
});
await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
const origin='http://127.0.0.1:'+server.address().port;
const browser=await chromium.launch({headless:true,args:['--mute-audio']});
const selections=[];
try{
  for(const cast of ['pixel','nexus','atlas','aureus']){
    const context=await browser.newContext({viewport:{width:1440,height:900}});
    context.on('page',p=>p.on('pageerror',e=>errors.push(e.message)));
    await context.route('**/*',route=>new URL(route.request().url()).origin===origin ? route.continue() : (errors.push('external request'),route.abort()));
    const page=await context.newPage();
    try{
      await page.goto(origin+'/prototype/',{waitUntil:'networkidle'});
      await page.waitForFunction(()=>!!window.pixelPreview);
      assert.match(await page.locator('#source-mode').innerText(),/Demonstration.*No live connection/i);
      await configure(page,cast);
      const motion=await page.evaluate(()=>{const {character,room}=pixelPreview.getMotion();return {character,room};});
      assert.equal(motion.character,cast);selections.push(motion);
      if(cast==='pixel'){
        for(const [id,choices] of [['desk',['slate','maple']],['tube',['nickel','copper']]]){
          for(const val of choices){
            await page.selectOption('#'+id+'-style',val);
            await page.waitForFunction(([k,v])=>document.querySelector('#workstation').getAttribute('data-'+k)===v,[id,val]);
          }
        }
        await page.locator('#load-example').evaluate(e=>e.click());
        await page.waitForFunction(()=>!!pixelPreview.getObservation());
        assert.match(await page.locator('#source-mode').innerText(),/Saved observations.*Not live/i);
        await page.goto(origin+'/prototype/music-setup.html',{waitUntil:'networkidle'});
        const controls=await page.locator('#groups fieldset').count();
        assert.equal(controls,3);
        assert.deepEqual(await page.locator('#groups fieldset p').allTextContents(),Array(3).fill('0 saved tracks'));
        assert.ok(await page.locator('#save').isEnabled());
      }
    }finally{await context.close();}
  }
  assert.deepEqual(errors,[]);
  const missing=Object.keys(manifest.files).filter(key=>!served.has(key));
  assert.deepEqual(missing,[]);
  await writeFile(output,JSON.stringify({sourceCommit:manifest.sourceCommit,browser:browser.version(),
    source:'exported runtime on fresh numeric loopback; no canonical source files served',
    selectedCastAndRooms:selections,materialChoices:['slate','maple','nickel','copper'],
    savedExample:'Saved observations / Not live',musicSetupGroups:3,configuredTracks:0,
    checkedRequestBodies:served.size,files:[...served].sort(),errors},null,2)+'\n');
} finally {await browser.close();await new Promise(r=>server.close(r));}
