// Same Windows Chromium and synthetic F music fixture, real running AudioContexts and Web Locks.
import assert from 'node:assert/strict';
import {mkdir,writeFile} from 'node:fs/promises';
import path from 'node:path';
import {setup} from './polish-a-review-browser.mjs';
import {openMusicFixture} from './polish-f-music-check.mjs';

const baseline='f388f7965dcf217788f050db7e75ed5bad653961';
const out=path.resolve(process.argv[2]??'evidence/polish-g/music');
const host=await setup({baseline});
const cases=[];
await mkdir(out,{recursive:true});

async function verifyMotif(version,block,expected){
  const {page,context}=await openMusicFixture(host,{version,phase:'idle'});
  try{
    if(block){
      // A second, same-origin tab really owns the Web Lock. Selection and user
      // volume stay positive in the Workshop while its output is unavailable.
      const owner=await context.newPage();
      const url=new URL('qa-lock-owner',page.url()).href;
      await owner.route(url,route=>route.fulfill({contentType:'text/html',body:'<title>QA music lock</title>'}));
      await owner.goto(url);
      await owner.evaluate(()=>{
        navigator.locks.request('operator-workshop.automatic-dj.v1',()=>new Promise(()=>{
          window.holdsMusicLock=true;
        }));
      });
      await page.evaluate(()=>pixelPreview.dj.setVolume(0));
      await owner.waitForFunction(()=>window.holdsMusicLock);
      await page.evaluate(()=>pixelPreview.dj.setVolume(.8));
      await page.waitForFunction(()=>pixelPreview.dj.getState().status==='other');
    }
    await page.bringToFront();
    await page.locator('#sound-toggle').click();
    await page.waitForFunction(()=>pixelPreview.sound.enabled&&pixelPreview.sound.snapshot().context==='running');
    await page.evaluate(()=>document.querySelector('[data-room="observatory"]').click());
    await page.waitForFunction(()=>pixelPreview.getMotion().room==='observatory');
    await page.evaluate(()=>{
      for(const [id,value] of [['atmosphere-enabled',true],['office-life',true],['atmosphere-time','night'],['atmosphere-weather','clear']]){
        const input=document.getElementById(id);
        if(input.type==='checkbox')input.checked=value;else input.value=value;
        input.dispatchEvent(new Event('change',{bubbles:true}));
      }
    });
    await page.waitForFunction(()=>!document.getElementById('preview-atmosphere-event').disabled);
    const before=await page.evaluate(()=>pixelPreview.getObservation());
    await page.evaluate(()=>{
      document.getElementById('atmosphere-event').value='meteor';
      document.getElementById('preview-atmosphere-event').click();
    });
    await page.waitForFunction(()=>pixelPreview.sound.trace().some(row=>row.id.startsWith('punctuation-room-meteor-')),null,{timeout:12000});
    const data=await page.evaluate(()=>({
      source:pixelPreview.getObservation(),event:pixelPreview.getAtmosphere()?.event,
      state:pixelPreview.dj.getState(),audibleTrack:pixelPreview.dj.getAudibleTrack?.()??null,
      motif:pixelPreview.sound.trace().find(row=>row.id.startsWith('punctuation-room-meteor-'))
    }));
    assert.deepEqual(data.source,before);
    assert.equal(data.state.ownsPlayback,!block);
    assert.ok(data.state.volume>0);
    assert.equal(data.motif.name,expected);
    assert.equal(data.motif.disposition,'played');
    if(version==='current')assert.equal(Boolean(data.audibleTrack),!block);
    cases.push({version,blockedByOtherTab:block,expected,sourceUnchanged:true,
      sourcePhase:data.source.phase,visibleEvent:data.event,state:data.state,
      audibleTrack:data.audibleTrack,motif:data.motif});
    console.log(version,data.state.status,data.motif.name,data.motif.disposition);
  }finally{await context.close();}
}

try{
  await verifyMotif('base',true,'motif-rhythm');
  await verifyMotif('current',true,'motif-wonder');
  await verifyMotif('current',false,'motif-rhythm');
  assert.deepEqual(host.errors,[]);
  await writeFile(path.join(out,'g1-motif.json'),JSON.stringify({complete:true,baseline,browser:host.browser.version(),
    speakerOutput:'muted at browser launch; cue scheduling and graph ownership verified',cases,served:host.sources,errors:host.errors},null,2)+'\n');
}finally{await host.close();}
