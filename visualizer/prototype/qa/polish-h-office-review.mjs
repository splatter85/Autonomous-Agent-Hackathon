// Package H office and environment review against the production composition.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {mkdir, readFile, readdir, rename, writeFile} from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import {setup} from './polish-a-review-browser.mjs';

const [group, destination, commit='327ab5bd100454d3134db104f2b3f60189351dbd'] = process.argv.slice(2);
assert.ok(['office','courier','environment','lighting','native','weather-seam','popper-review'].includes(group) && destination,
  'Usage: node qa/polish-h-office-review.mjs office|courier|environment|lighting|native|weather-seam|popper-review EMPTY_DESTINATION [commit|current]');
const out=path.resolve(destination);
await mkdir(out,{recursive:true});
assert.deepEqual(await readdir(out),[]);
const version=commit==='current'?'current':'base';
const host=await setup({baseline:commit});
const report={group,commit,host:os.hostname(),browser:host.browser.version(),
  method:'Actual Chromium stage screenshots; forward RAF samples at 16 ms, no pose or application clock assignment',cases:[]};
const roomPairs=[['bright','pixel'],['study','nexus'],['observatory','atlas'],['conservatory','aureus']];
const shotSchedule={
  'passer-walking':[128,912,1680,1832,3360,4120,5240,6450,7920,8300],
  'passer-rolling':[128,912,1680,1832,3360,4120,5240,6450,7920,8300],
  coffee:[128,1904,3600,5300,7648,9940,12500,15900,19200,21200,23504],
  birthday:[128,1550,2500,5050,8400,10100,17300,30000,32400,36900,38100,42512],
  cleaner:[128,1200,2700,4400,6200,7750,8000,8500,10500,12100,13600,14304],
  'delivery-cart':[128,2200,4200,5550,7100,8500,9300,11200,12600,13900,14800],
  'cart-double-take-0':[128,4000,6200,7300,8300,9600,10900,13000,15100,17408],
  'cart-double-take-1':[128,4000,6200,7300,8300,9600,10900,13000,15100,17408]
};
const courierExtra={
 bolt:{'funny-a':[4100,4500],'funny-b':[5264,5472,5520,5680]},
 reginald:{normal:[5664,6016],'funny-a':[2864,3280],'funny-b':[2608,3072,3488,3856]},
 tank:{'funny-a':[2688,3024,3440,3680],'funny-b':[2944,4000]},
 zip:{'funny-a':[1440,1730,1950,2192],'funny-b':[2464,2912,3200,3552]}
};
const outdoor={
 bright:{balloon:15000,birds:7500},study:{leaf:10000,fireflies:14000},
 observatory:{satellite:14000,meteor:5200},conservatory:{butterfly:10000,dragonfly:7500}
};
const rects={office:[0,225,1536,370],courier:[0,390,285,176],environment:[0,0,1536,560],full:[0,0,1536,865]};
const digest=buffer=>createHash('sha256').update(buffer).digest('hex');
const rareRows=[];
try {
  const native=group==='native';
  const viewport={width:1536,height:865};
  const {context,page}=await host.pageFor(version,{viewport,controlled:!native,
    recordVideo:native?{dir:out,size:viewport}:undefined});
  await page.goto(new URL('index.html?studio=1',page.url()).href,{waitUntil:'networkidle'});
  await page.waitForFunction(()=>window.visualizerStudio?.status().ready,null,{polling:50});
  const sheets=await context.newPage();
  const advance=ms=>page.evaluate(ms=>window.__advance(ms,16),ms);

  async function saveSheet(name,frames,{tile=rects[group],columns=3}={}){
    const encoded=await sheets.evaluate(({frames,tile,columns,group})=>{
      const [x,y,w,h]=tile, width=group==='courier'?285:480;
      const height=Math.round(h*width/w);
      const c=document.createElement('canvas');c.width=Math.min(columns,frames.length)*width;
      c.height=Math.ceil(frames.length/columns)*(height+25);
      const g=c.getContext('2d');g.fillStyle='#182421';g.fillRect(0,0,c.width,c.height);
      g.fillStyle='#f7f1de';g.font='15px Arial';
      return Promise.all(frames.map(async ({label,bytes},i)=>{
        const im=new Image();im.src='data:image/png;base64,'+bytes;await im.decode();
        const a=(i%columns)*width,b=Math.floor(i/columns)*(height+25);
        g.fillText(label,a+7,b+17);g.drawImage(im,x,y,w,h,a,b+25,width,height);
      })).then(()=>c.toDataURL('image/jpeg',.9).split(',')[1]);
    },{frames:frames.map(f=>({...f,bytes:f.bytes.toString('base64')})),tile,columns,group});
    const bytes=Buffer.from(encoded,'base64'),file=name+'.jpg';
    await writeFile(path.join(out,file),bytes);return {file,hash:digest(bytes)};
  }
  const mark=()=>page.evaluate(()=>{
    const stage=document.querySelector('#workstation'),state=visualizerStudio.status();
    const read=(selector,fields)=>Array.from(stage.querySelectorAll(selector),node=>
      Object.fromEntries(fields.map(field=>[field,node.getAttribute(field)])));
    return {phase:state.phase,error:state.error,styles:state.styles,room:state.room,
      colleague:read('[data-colleague]',['data-colleague','transform','opacity']),
      shoe:read('[data-colleague-shoe]',['transform']),
      vehicle:read('[data-office-vehicle]',['data-office-vehicle','data-vehicle-phase','transform','display']),
      courier:read('[data-courier-actor]',['data-courier-actor','data-courier-phase','data-courier-beat','display']),
      weather:read('[data-weather-particles]',['opacity','display']),
      outdoors:read('[data-room-event]',['data-room-event','opacity','display'])};
  });
  async function sequence(id,settings,times,{suffix='',tile=rects[group],fullAt=null}={}){
    const status=await page.evaluate(({id,settings})=>visualizerStudio.run(id,settings),{id,settings});
    assert.equal(status.error,null,JSON.stringify(status));
    const frames=[],samples=[];
    let prior=0;
    for(const time of times){
      const target=Math.ceil(time/16)*16;
      if(target>prior)await advance(target-prior);
      prior=target;
      const sample=await mark();
      assert.equal(sample.error,null,JSON.stringify(sample));
      samples.push({time:target,...sample});
      const label=sample.courier[0]?.['data-courier-beat']??sample.vehicle[0]?.['data-vehicle-phase']??sample.phase??'';
      const bytes=await page.locator('#workstation').screenshot({type:'png',animations:'allow'});
      frames.push({label:target+' ms  '+label,bytes});
      if(fullAt===time)rareRows.push({label:settings.room+' '+id,bytes});
    }
    const name=settings.room+'-'+id.replace('.','-')+suffix;
    const capture=await saveSheet(name,frames,{tile});
    report.cases.push({id,settings,samples,capture});
    console.log(name);
  }

  if(group==='office'){
    for(const [room,character] of roomPairs)for(const [name,times] of Object.entries(shotSchedule)){
      const highlight={coffee:7648,birthday:17300,cleaner:6200,'delivery-cart':7100};
      await sequence('office.'+name,{room,character,speed:1,sound:false,reducedMotion:false},
        times,{fullAt:highlight[name]});
    }
    for(let i=0;i<rareRows.length;i+=4)await saveSheet('full-'+i/4,rareRows.slice(i,i+4),{tile:rects.full,columns:2});
  }
  if(group==='courier'){
    const variants=['normal','funny-a','funny-b'];
    for(const [i,name] of ['bolt','reginald','tank','zip'].entries())for(const [j,variant] of variants.entries()){
      const [room,character]=roomPairs[(i+j)%4];
      const moments=[128,1056,1712,2432,4112,4704,4928,5200,5488,5808,6078,6320,6976,7680,8384];
      await sequence('receiving.'+name+'-'+variant,{room,character,speed:1,sound:false,reducedMotion:false},
        [...new Set([...moments,...(courierExtra[name][variant]??[])])].sort((a,b)=>a-b));
    }
    for(const [room,character] of roomPairs){
      await sequence('receiving.email',{room,character,speed:1,sound:false,reducedMotion:false},
        [128,480,768,1100,1500,2000,2512,3100,4000,5000],{tile:[0,180,570,470]});
    }
    await sequence('receiving.reginald-funny-b',{room:'study',character:'nexus',speed:1,sound:false,reducedMotion:true},
      [128,480,768,1100,1400,1712,2000,2500,3000],{suffix:'-reduced'});
  }
  if(group==='environment'){
    for(const [room,character] of roomPairs){
      const settings={room,character,speed:1,sound:false,reducedMotion:false};
      for(const [name,duration] of Object.entries(outdoor[room])){
        await sequence('outdoors.'+name,settings,[128,.14,.32,.49,.68,.83,1.04].map(t=>t<128?t*duration:t));
      }
      for(const time of ['dawn','day','dusk','night'])
        await sequence('environment.time-'+time,settings,[192,1344]);
      const allowed=room==='observatory'?['cloudy']:['cloudy','rain','snow','storm',...(room==='study'?[]:['rainbow'])];
      for(const weather of allowed)
        await sequence('environment.weather-'+weather,settings,
          weather==='storm'?[128,3900,4080,4340,4540,4700,4860,5060,5800]:[128,912,1712,3100]);
    }
    const settings={room:'bright',character:'pixel',sound:false};
    for(const material of ['desk-slate','desk-maple','tube-copper','tube-nickel','machine-retro','machine-industrial','machine-smart',
      'inbound-classic','inbound-industrial','inbound-transit','outlet-classic','outlet-industrial','outlet-transit'])
      await sequence('environment.'+material,settings,[192],{tile:rects.full});
  }
  if(group==='lighting'){
    const sets=[
      ['bright','pixel','legacy','legacy','legacy'],
      ['study','nexus','retro','classic','industrial'],
      ['observatory','atlas','industrial','industrial','transit'],
      ['conservatory','aureus','smart','transit','classic']
    ];
    const lighting=()=>page.evaluate(()=>{
      const svg=document.querySelector('#workstation');
      const filter=selector=>getComputedStyle(svg.querySelector(selector)).filter;
      return {
        active:svg.getAttribute('data-atmosphere'),
        receiving:Object.fromEntries(Array.from(svg.querySelectorAll('[data-receiving-layer]'),node=>
          [node.getAttribute('data-receiving-layer'),getComputedStyle(node).filter])),
        rig:filter('[data-layer="robot-body"]'),office:filter('[data-life-layer="fixtures"]'),
        panels:filter('[data-layer="indicators"]')
      };
    });
    for(const [room,character,machine,inbound,outlet] of sets){
      const settings={room,character,machine,inbound,outlet,sound:false,reducedMotion:false};
      await sequence('environment.time-night',settings,[192,1344],{tile:rects.full});
      const night=await lighting();
      assert.equal(night.active,'on');
      if(version==='current')assert.match(night.office,/-cast-light/);
      else assert.equal(night.office,'none');
      assert.match(night.rig,/-cast-light/);
      assert.equal(night.panels,'none');
      for(const [layer,filter] of Object.entries(night.receiving)){
        if(version==='current')assert.match(filter,layer==='paper'?/-cast-light/ : /-plate-light/);
        else assert.equal(filter,'none');
      }
      await page.evaluate(()=>visualizerStudio.command('stop'));
      await advance(32);
      const stopped=await lighting();
      assert.equal(stopped.active,null);
      assert.equal(stopped.office,'none');
      assert.equal(stopped.panels,'none');
      assert.ok(Object.values(stopped.receiving).every(filter=>filter==='none'));
      const shot=report.cases.at(-1);
      Object.assign(shot,{night,stopped});
    }

    await page.evaluate(()=>visualizerStudio.run('receiving.bolt-normal',{
      room:'bright',character:'pixel',machine:'legacy',inbound:'legacy',outlet:'legacy',sound:false}));
    await page.evaluate(()=>{
      const change=(id,value)=>{
        const el=document.getElementById(id);
        if(el.type==='checkbox')el.checked=value;
        else el.value=value;
        el.dispatchEvent(new Event('change',{bubbles:true}));
      };
      change('atmosphere-enabled',true);
      change('atmosphere-time','night');
      change('atmosphere-weather','clear');
    });
    await advance(4800);
    const on=await page.evaluate(()=>{
      const computed=selector=>getComputedStyle(document.querySelector(selector)).filter;
      return {body:computed('[data-courier-actor]'),overlay:computed('[data-receiving-layer="paper"]')};
    });
    if(version==='current')assert.match(on.body,/-cast-light/);
    else assert.equal(on.body,'none');
    assert.equal(on.body,on.overlay);
    const nightContact=await page.locator('#workstation').screenshot({type:'png'});
    report.nightCourier={on,capture:await saveSheet('night-courier-contact',[
      {label:'Night / actual courier handoff',bytes:nightContact}
    ],{tile:[0,390,480,176]})};
  }
  if(group==='weather-seam'){
    report.method='Actual Chromium stage screenshots across an automatic weather schedule; forward RAF samples at 60 and 32 ms';
    await page.evaluate(()=>visualizerStudio.run('environment.weather-auto',{
      room:'bright',character:'pixel',sound:false,speed:1,reducedMotion:false}));
    await page.evaluate(()=>{
      const time=document.getElementById('atmosphere-time');
      time.value='day';time.dispatchEvent(new Event('change',{bubbles:true}));
      return window.__advance(700000,60);
    });
    const frames=[];
    for(const target of [707000,714000,719000,722000,723920,724080,726000,729000,734000]){
      const sample=await page.evaluate(async target=>{
        const elapsed=pixelPreview.getAtmosphere().roomElapsed;
        await window.__advance(Math.max(0,target-elapsed),32);
        const {roomElapsed,weather}=pixelPreview.getAtmosphere();
        const traces=[...document.querySelectorAll('[data-weather-particles] path')];
        return {roomElapsed,kind:weather.kind,strength:weather.strength,soundStrength:weather.soundStrength,
          peakStrokeOpacity:Math.max(...traces.map(node=>+node.getAttribute('opacity')))};
      },target);
      report.cases.push(sample);
      frames.push({label:sample.kind+' / '+sample.roomElapsed+' ms',bytes:await page.locator('#workstation').screenshot({type:'png'})});
    }
    const seam=report.cases.filter(row=>Math.abs(row.roomElapsed-724000)<120);
    assert.equal(seam.length,2);
    assert.ok(seam.every(row=>row.soundStrength>.99));
    assert.ok(seam.every(row=>version==='current'?row.peakStrokeOpacity>.68:row.peakStrokeOpacity<.001));
    report.capture=await saveSheet('automatic-storm-to-rain',frames,{tile:[568,0,402,338]});
  }
  if(group==='popper-review'){
    const points=()=>page.evaluate(()=>{
      const stage=document.querySelector('#workstation'),inverse=stage.getScreenCTM().inverse();
      const at=node=>{
        if(!node)return null;
        const {e:x,f:y}=inverse.multiply(node.getScreenCTM());
        return {x,y};
      };
      const group=stage.querySelector('[data-popper-confetti]');
      const pieces=Array.from(group?.querySelectorAll('[data-confetti]')??[],at);
      return {rim:at(stage.querySelector('[data-popper-rim]')),birth:at(group),
        sibling:group?.parentElement?.getAttribute('data-layer')??null,
        opacity:group?+group.getAttribute('opacity'):0,count:pieces.length,
        meanY:pieces.length?pieces.reduce((sum,piece)=>sum+piece.y,0)/pieces.length:null};
    });
    const distance=(a,b)=>Math.hypot(a.x-b.x,a.y-b.y);
    for(const [room,character] of roomPairs){
      await page.evaluate(({room,character})=>visualizerStudio.run('office.popper',{
        room,character,sound:false,speed:1,reducedMotion:false}),{room,character});
      const phaseTimes=[704,1392,1600,1840,2112,2432,2816,3024,3184,3728];
      const rows=[],frames=[];
      let prior=0;
      for(const time of phaseTimes){
        await advance(time-prior);prior=time;
        const sample=await points();
        rows.push({time,...sample});
        const bytes=await page.locator('#workstation').screenshot({type:'png',animations:'allow'});
        frames.push({label:character+' / '+time+' ms',bytes});
      }
      const [raised,release,,apex,,fall,fade,lower,,end]=rows;
      assert.equal(raised.count,0);
      assert.equal(release.count,12);
      assert.equal(release.sibling,'props');
      assert.ok(distance(release.rim,release.birth)<.2);
      assert.ok(rows.filter(row=>row.birth).every(row=>distance(row.birth,release.birth)<.02));
      assert.ok(apex.meanY<release.birth.y-40);
      assert.ok(fall.meanY>apex.meanY);
      assert.ok(fade.opacity<.5);
      assert.ok(distance(lower.rim,release.rim)>60);
      assert.equal(end.count,0);assert.equal(end.rim,null);
      await page.evaluate(({room,character})=>visualizerStudio.run('office.popper',{
        room,character,sound:false,speed:1,reducedMotion:false}),{room,character});
      await advance(1888);
      assert.equal((await points()).count,12);
      await page.evaluate(({room,character})=>visualizerStudio.run('office.blower',{
        room,character,sound:false,speed:1,reducedMotion:false}),{room,character});
      await advance(32);
      const replaced=await points();
      assert.equal(replaced.count,0);assert.equal(replaced.rim,null);
      report.cases.push({room,character,rows,replaced,capture:await saveSheet(room+'-popper-review',frames,{tile:[705,295,410,310]})});
    }
  }
  if(group==='native'){
    report.method='Real-time Chromium recording and screenshot samples; native RAF, 2x playback, no synthetic clock';
    const video=page.video();
    const began=performance.now();
    const actual=[
      ['office.passer-walking','bright','pixel',8000],
      ['office.passer-rolling','bright','pixel',8000],
      ['office.coffee','study','nexus',23000],
      ['office.birthday','conservatory','aureus',42000],
      ['office.cleaner','bright','pixel',14000],
      ['office.delivery-cart','bright','pixel',14500],
      ['office.cart-double-take-0','study','nexus',17000],
      ['office.cart-double-take-1','observatory','atlas',17000],
      ['receiving.zip-funny-a','bright','pixel',8200],
      ['receiving.reginald-funny-b','study','nexus',8200],
      ['outdoors.dragonfly','conservatory','aureus',7500]
    ];
    for(const [id,room,character,duration] of actual){
      const settings={room,character,speed:2,sound:false,reducedMotion:false};
      const status=await page.evaluate(({id,settings})=>visualizerStudio.run(id,settings),{id,settings});
      assert.equal(status.error,null,JSON.stringify(status));
      const start=Math.round(performance.now()-began);
      const frames=[];
      for(const fraction of [.12,.36,.56,.76]){
        const remain=start+duration*fraction/2-(performance.now()-began);
        if(remain>0)await page.waitForTimeout(remain);
        frames.push({label:id+' / '+Math.round(performance.now()-began-start)+' ms',
          bytes:await page.locator('#workstation').screenshot({type:'png',animations:'allow'})});
      }
      await page.waitForFunction(()=>!visualizerStudio.status().running,null,{timeout:duration/2+3000});
      const final=await mark();
      assert.ok(final.phase?.startsWith('Finished'),JSON.stringify(final));
      const tile=id.startsWith('receiving.')?rects.courier:id.startsWith('outdoors.')?rects.environment:rects.office;
      report.cases.push({id,settings,start,end:Math.round(performance.now()-began),
        final,capture:await saveSheet(room+'-'+id.replace('.','-'),frames,{tile,columns:2})});
      console.log(id);
    }
    await context.close();
    const movie=path.join(out,'office-native.webm');
    await rename(await video.path(),movie);
    const bytes=await readFile(movie);
    report.movie={file:path.basename(movie),hash:digest(bytes),bytes:bytes.length};
  }
  report.errors=host.errors;
  assert.deepEqual(host.errors,[]);
} finally {
  report.served=host.sources[version];
  await writeFile(path.join(out,'receipt.json'),JSON.stringify(report,null,2)+'\n');
  await host.close();
}
