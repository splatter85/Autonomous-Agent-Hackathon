// Each test operates the visible page controls or a documented browser failure.
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import path from 'node:path';

export async function edges({openTab,out,resultFile,version,sleep}) {
  const filter=process.argv.includes('--edge')?process.argv[process.argv.indexOf('--edge')+1]:null;
  const prior=filter?JSON.parse(await readFile(path.join(out,'edges.json'),'utf8')).rows:[];
  const rows=prior.filter(r=>!r.name.includes(filter));
  const attempts=prior.filter(r=>r.name.includes(filter));
  async function check(name,fn){
    if(filter&&!name.includes(filter))return;
    const row={name,startUTC:new Date().toISOString()};
    try{row.evidence=await fn();row.pass=true;}catch(e){row.pass=false;row.finding=e.message;}
    rows.push(row);console.log('Edge',row.pass?'PASS':'FINDING',name);
    await resultFile('edges.json',{browser:version,rows,previousAttempts:attempts});
  }
  const tabs=[];
  const open=async(options)=>{const t=await openTab(options);tabs.push(t);return t;};
  const click=(t,id)=>t.js(`document.querySelector(${JSON.stringify('#'+id)}).click()`,true);
  const select=(t,config)=>t.js(`avQA.select(${JSON.stringify(config)})`);
  const motion=t=>t.js('pixelPreview.getMotion()'),sound=t=>t.js('pixelPreview.sound.snapshot()');
  const demo={robot:'atlas',room:'bright',outcome:'local',reduced:false};
  try{
    await check('short work, simulation pause, appearance change, stop, reset and repeated sound toggles',async()=>{
      const t=await open();await select(t,demo);await click(t,'play-cycle');
      await t.poll('Boolean(pixelPreview.getMotion().held.paper)',25000);
      await click(t,'pause-cycle');
      const held=(await motion(t)).props.paper;await sleep(160);
      assert.deepEqual((await motion(t)).props.paper,held);
      assert.equal((await sound(t)).active,0);
      await t.js("document.querySelector('[data-character=aureus]').click();document.querySelector('[data-room=study]').click()");
      await t.poll("pixelPreview.getMotion().character==='aureus'&&pixelPreview.getMotion().room==='study'");
      const after=await motion(t);
      assert.ok(Math.hypot(after.props.paper.x-held.x,after.props.paper.y-held.y)<1e-5);
      await click(t,'pause-cycle');await t.poll('!pixelPreview.getMotion().paused');
      await click(t,'stop-cycle');const stopped=await motion(t);await sleep(180);
      assert.deepEqual((await motion(t)).props.paper,stopped.props.paper);
      await click(t,'reset-preview');
      for(let i=0;i<8;i++)await click(t,'sound-toggle');
      await sleep(150);
      const result=await sound(t);assert.equal(result.active,0);assert.equal((await motion(t)).busy,false);
      assert.deepEqual(await t.js('pixelPreview.getState().received'),[]);
      return {holdBefore:held,holdAfter:after.props.paper,heldAfterStop:Object.keys(stopped.held),finalSound:result};
    });
    await check('long working cycle, overlapping intake and independent role bursts',async()=>{
      const t=await open();await select(t,{...demo,robot:'atlas',room:'study'});
      await t.js("document.querySelector('#long-work').checked=true");
      await click(t,'play-cycle');
      await t.poll("pixelPreview.getMotion().phase.startsWith('Writing with')",30000);
      const owner=await t.js('pixelPreview.getState().activeItem');
      await t.js("for(const id of ['demo-intake','demo-director','demo-continuity'])for(let i=0;i<4;i++)document.getElementById(id).click()");
      await t.poll('pixelPreview.getState().received.length===2');
      assert.equal(await t.js('pixelPreview.getState().activeItem'),owner);
      const during=await motion(t);assert.equal(during.held.pen.side,'right');
      await t.shot('atlas-long-work-overlap.jpg');
      await t.poll('!pixelPreview.getMotion().busy',125000);
      const result=await t.js('({state:pixelPreview.getState(),trace:pixelPreview.trace(),cues:pixelPreview.sound.trace()})');
      const state=result.state;
      assert.equal(state.completed.length,1);assert.equal(state.received.length,2);
      assert.equal(state.completed[0],owner);assert.equal(state.dispatched.length,0);
      const roleEvents=result.trace.filter(e=>e.kind==='event'&&e.event?.type==='role'&&e.event.active);
      assert.equal(roleEvents.filter(e=>e.event.role==='director').length,1);
      assert.equal(roleEvents.filter(e=>e.event.role==='continuity').length,1);
      const behaviors=[...new Set(result.trace.filter(e=>e.kind==='behavior').map(e=>e.behavior).filter(Boolean))];
      assert.ok(behaviors.some(b=>['look-up','thinking'].includes(b)),'Long work never glanced up or thought');
      return {workOwner:owner,heldAtQueuedReceipt:during.held,queued:state.received[1],behaviors,
        cues:result.cues.filter(e=>['director','continuity'].includes(e.name)),counts:[state.received.length,state.completed.length]};
    });
    await check('sideways Atlas gaze and nib contact on the same incoming frames',async()=>{
      const t=await open();await select(t,{...demo,room:'study'});await click(t,'play-cycle');
      await t.poll("pixelPreview.getMotion().phase.startsWith('Writing with')",30000);
      const resultPromise=t.js(`(async()=>{
        const app=pixelPreview,root=document.querySelector('#workstation');
        const ink=root.querySelector('[data-paper-shape="flat"] path:last-child'),lens=root.querySelector('[data-cast-part="moving-lens"]');
        const rows=[];const initial=app.getState().activeItem;let last=ink.getAttribute('d'),incomingAt=null;
        let peakGripError=0,peakNibError=0,maxOutstanding=0,ownership=true;
        const start=performance.now();
        while(performance.now()-start<5200){
          await new Promise(resolve=>requestAnimationFrame(resolve));
          const m=app.getMotion(),d=ink.getAttribute('d');
          const nextInk=d&&d!==last;last=d;
          if(incomingAt===null&&nextInk){
            document.querySelector('#demo-intake').click();incomingAt=performance.now();
          }
          if(incomingAt===null)continue;
          const pen=m.props.pen,h=m.held.pen,paper=m.props.paper;
          const state=app.getState();
          maxOutstanding=Math.max(maxOutstanding,state.received.length);
          if(nextInk&&h){
            const [x,y]=d.match(/[-.\\d]+[ ,]+[-.\\d]+$/)[0].split(/[ ,]+/).map(Number);
            const nibError=Math.hypot(x+paper.x-pen.x,y+paper.y-pen.y);
            const radians=pen.rotation*Math.PI/180,g=app.getAnchors()[h.side+'Grip'];
            const wx=pen.x+pen.scale*(h.point.x*Math.cos(radians)-h.point.y*Math.sin(radians));
            const wy=pen.y+pen.scale*(h.point.x*Math.sin(radians)+h.point.y*Math.cos(radians));
            const gripError=Math.hypot(wx-g.x,wy-g.y);
            ownership=ownership&&h.side==='right'&&state.activeItem===initial;
            peakGripError=Math.max(peakGripError,gripError);peakNibError=Math.max(peakNibError,nibError);
            if(m.props.incoming?.visible){
              const pose=app.getSensory().renderedPose;
              rows.push({afterIntakeStartMs:Math.round(performance.now()-incomingAt),nibError,gripError,
                gazeX:pose.gazeX,gazeY:pose.gazeY,lens:lens.getAttribute('transform'),incomingX:m.props.incoming.x,inkLength:d.length});
              if(pose.gazeX<-.55)window.avPairFrame=true;
            }
          }
          if(maxOutstanding===2&&rows.length&&performance.now()-incomingAt>1900)break;
        }
        return {initial,maxOutstanding,ownership,peakGripError,peakNibError,rows};
      })()`);
      let captureFailure;
      try{await t.poll('window.avPairFrame===true',6500);await t.shot('atlas-nib-intake-gaze.jpg');}
      catch(e){captureFailure=e.message;}
      const result=await resultPromise;
      assert.equal(captureFailure,undefined);
      assert.equal(result.maxOutstanding,2);assert.equal(result.ownership,true);
      assert.ok(result.rows.length>=3,'Need three independent stroke frames while capsule moves');
      assert.ok(new Set(result.rows.map(r=>r.lens)).size>=3,'No independent optic travel');
      assert.ok(result.peakGripError<1e-5&&result.peakNibError<1,'Nib or hand drift while looking at arrival');
      await click(t,'stop-cycle');
      return result;
    });
    await check('real browser hidden and visible transition, without replay',async()=>{
      const t=await open();await select(t,demo);await click(t,'play-cycle');
      await t.poll("pixelPreview.getMotion().phase.includes('travelling into')",12000);
      await t.js("window.avVisibility=[];document.addEventListener('visibilitychange',()=>avVisibility.push([document.visibilityState,performance.now()]));window.avCover=window.open('about:blank','av15-cover');true",true);
      let minimized;
      try{
        if(!await t.js('document.hidden')){
          const win=await t.send('Browser.getWindowForTarget',{targetId:t.id});
          minimized=win.windowId;await t.send('Browser.setWindowBounds',{windowId:minimized,bounds:{windowState:'minimized'}});
        }
        await t.poll('document.hidden',4500);
        await sleep(120);
        const before=await t.js('({m:pixelPreview.getMotion(),s:pixelPreview.sound.snapshot(),c:pixelPreview.sound.trace().length})');
        assert.equal(before.s.active,0);assert.equal(before.s.hidden,true);
        await sleep(240);
        const after=await t.js('({m:pixelPreview.getMotion(),c:pixelPreview.sound.trace().length})');
        assert.deepEqual(before.m.props,after.m.props);assert.equal(before.c,after.c);
        if(minimized)await t.send('Browser.setWindowBounds',{windowId:minimized,bounds:{windowState:'normal'}});
        await t.js('window.avCover?.close()');await t.send('Page.bringToFront');await t.poll('!document.hidden',4500);
        const received=await t.js('pixelPreview.getState().received.length');await click(t,'stop-cycle');
        return {visibility:await t.js('avVisibility'),receivedOnReturn:received,frozenCueCount:after.c};
      }finally{
        if(minimized)await t.send('Browser.setWindowBounds',{windowId:minimized,bounds:{windowState:'normal'}}).catch(()=>{});
        await t.js('window.avCover?.close()').catch(()=>{});
      }
    });
    await check('saved current, duplicate, gapped, reconnect and unknown cuts remain silent',async()=>{
      const t=await open();
      const results=await t.js(`(async()=>{
        const input=await(await fetch('./fixtures/observations-example.json')).json();
        const base={kind:'snapshot',seq:40,facts:{received:[],completed:[],reviews:['r1','r2'],dispatched:[],delivered:[],director:false,continuity:false,activity:{phase:'idle'}}};
        const gap={kind:'event',seq:44,type:'review.closed',review:'r1'};
        const joined={...base,seq:44,facts:{...base.facts,reviews:['r2']}};
        const load=packets=>{document.querySelector('#observation-json').value=JSON.stringify({...input,packets});document.querySelector('#load-observations').click();const v=pixelPreview.getObservation();return {count:v.reviewCount,quality:v.quality.reviews,source:document.querySelector('#source-mode').textContent};};
        const cuts=[load([...input.packets,input.packets.at(-1)]),load([base,gap]),load([base,gap,joined]),load([{kind:'snapshot',seq:0,facts:{}}])];
        return {cuts,played:pixelPreview.sound.trace().filter(c=>c.disposition==='played').length,active:pixelPreview.sound.snapshot().active};
      })()`);
      assert.deepEqual(results.cuts.map(c=>c.count),[2,2,1,null]);assert.equal(results.cuts[1].quality,'stale');
      assert.equal(results.played,0);assert.equal(results.active,0);
      assert.ok(results.cuts.every(c=>c.source.includes('Saved observations')));
      return results;
    });
    await check('queue arrival is removed when importing unknown saved state',async()=>{
      const t=await open();await select(t,demo);await click(t,'play-cycle');
      await t.poll("!document.querySelector('#demo-intake').disabled",20000);
      await click(t,'demo-intake');
      await t.poll("pixelPreview.getMotion().props.queued?.visible===true",10000);
      const before=await motion(t);
      const result=await t.js(`(async()=>{
        const file=await(await fetch('./fixtures/observations-example.json')).json();
        file.packets=[{kind:'snapshot',seq:0,facts:{}}];
        document.querySelector('#observation-json').value=JSON.stringify(file);
        document.querySelector('#load-observations').click();
        const el=document.querySelector('[data-prop="queued-paper"]');
        return {unknown:pixelPreview.getObservation().received,queuedVisible:pixelPreview.getMotion().props.queued?.visible,
          renderedDisplay:el?.getAttribute('display'),source:document.querySelector('#source-mode').textContent};
      })()`);
      assert.equal(result.unknown,null);assert.equal(result.queuedVisible,false);assert.equal(result.renderedDisplay,'none');
      assert.ok(result.source.includes('Saved observations'));
      return {visibleBeforeImport:before.props.queued.visible,...result};
    });
    await check('audio context denied; visual cycle still completes',async()=>{
      const t=await open({sound:false,intercept:async t=>t.send('Page.addScriptToEvaluateOnNewDocument',{source:"window.AudioContext=class{constructor(){throw new DOMException('QA simulated policy denial','NotAllowedError')}};"})});
      await click(t,'sound-toggle');await sleep(150);const blocked=await sound(t);
      assert.equal(blocked.enabled,false);assert.ok(blocked.failure);
      const row=await t.js(`avQA.runCase(${JSON.stringify({...demo,robot:'pixel',reduced:true})})`);
      assert.deepEqual(row.failures,[]);assert.deepEqual(row.counts,[1,1,0,0,0]);
      return {failure:blocked.failure,finalCounts:row.counts};
    });
    await check('browser-injected panner failure and explicit context closure update the sound button and permit one-click recovery',async()=>{
      const instrument=`const NativeAudio=window.AudioContext;
        window.avAudioContexts=[];
        window.AudioContext=class extends NativeAudio {
          constructor(...args){super(...args);window.avAudioContexts.push(this);}
          createStereoPanner(){
            if(window.avFailPanner){window.avFailPanner=false;throw new DOMException('QA simulated output failure','NotSupportedError');}
            return super.createStereoPanner();
          }
        };`;
      const t=await open({intercept:t=>t.send('Page.addScriptToEvaluateOnNewDocument',{source:instrument})});
      const status=()=>t.js(`({sound:pixelPreview.sound.snapshot(),pressed:document.querySelector('#sound-toggle').getAttribute('aria-pressed'),
        message:document.querySelector('#sound-status').textContent,contexts:avAudioContexts.map(context=>context.state)})`);
      const running="pixelPreview.sound.snapshot().context==='running'&&document.querySelector('#sound-toggle').getAttribute('aria-pressed')==='true'";
      async function failed(reason){
        await t.poll("pixelPreview.sound.snapshot().failure==="+JSON.stringify(reason)+"&&document.querySelector('#sound-toggle').getAttribute('aria-pressed')==='false'");
        const state=await status();
        assert.equal(state.sound.enabled,false);assert.match(state.message,/unavailable/i);
        return state;
      }
      await t.poll(running);
      await t.js('window.avFailPanner=true');await click(t,'play-cycle');
      const playbackFailure=await failed('NotSupportedError');
      await click(t,'stop-cycle');await click(t,'sound-toggle');await t.poll(running);
      await t.js('avAudioContexts.at(-1).close()');
      const closed=await failed('InvalidStateError');
      await click(t,'sound-toggle');await t.poll(running);
      await click(t,'reset-preview');await click(t,'play-cycle');
      await t.poll("pixelPreview.sound.trace().some(row=>row.epoch===pixelPreview.sound.snapshot().epoch&&row.name==='intake'&&row.disposition==='played')",10000);
      const recovered=await status();
      assert.deepEqual(recovered.contexts,['closed','closed','running']);
      await click(t,'stop-cycle');
      return {injected:'One transient stereo-panner failure, followed by explicit closure of a real browser AudioContext',
        playbackFailure,closed,recovered};
    });
    await check('blocked character image preserves the current appearance and retries the same selection',async()=>{
      const t=await open({intercept:async t=>{await t.send('Network.enable');await t.send('Network.setBlockedURLs',{urls:['*aureus-parts.png*']});}});
      await select(t,{...demo,robot:'pixel',room:'study',outcome:'review',reduced:true});
      const appearance=()=>t.js(`({character:pixelPreview.getMotion().character,room:pixelPreview.getMotion().room,
        selected:document.querySelector('[data-character][aria-pressed="true"]').dataset.character,
        warning:document.querySelector('#media-fallback').textContent,warningHidden:document.querySelector('#media-fallback').hidden,
        source:document.querySelector('#source-mode').textContent})`);
      const choose=()=>t.js("document.querySelector('[data-character=aureus]').click()");
      await choose();
      await t.poll("!document.querySelector('#media-fallback').hidden&&/retry/i.test(document.querySelector('#media-fallback').textContent)");
      const retained=await appearance();
      assert.equal(retained.character,'pixel');assert.equal(retained.selected,'pixel');assert.equal(retained.room,'study');
      assert.match(retained.warning,/aureus/i);assert.match(retained.source,/Demonstration/);
      await t.shot('missing-art-fallback.jpg');
      await t.send('Network.setBlockedURLs',{urls:[]});await choose();
      await t.poll("pixelPreview.getMotion().character==='aureus'&&document.querySelector('#media-fallback').hidden");
      const recovered=await appearance();
      assert.equal(recovered.selected,'aureus');assert.equal(recovered.room,'study');
      const row=await t.js(`avQA.runCase(${JSON.stringify({...demo,robot:'aureus',room:'study',outcome:'review',reduced:true})})`);
      assert.deepEqual(row.counts,[1,0,0,0,1]);assert.deepEqual(row.failures,[]);
      return {retained,recovered,finalCounts:row.counts};
    });
  }finally{await Promise.all(tabs.map(t=>t.close().catch(()=>{})));}
  return rows.filter(r=>!r.pass).length;
}
