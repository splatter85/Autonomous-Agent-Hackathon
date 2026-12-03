import test from 'node:test';
import assert from 'node:assert/strict';
import {AMBIENT_OFFICE_EVENTS as events,createAmbientOfficeEncounters} from './office-ambient-encounters.mjs';

function fixture(){
 class Element{
  constructor(){this.attrs={};this.children=[];this.ownerDocument=doc;this.ownerSVGElement=svg;}
  append(el){this.children.push(el);el.parent=this;}
  setAttribute(k,v){this.attrs[k]=String(v);}
  removeAttribute(k){delete this.attrs[k];}
  remove(){if(this.parent){this.parent.children=this.parent.children.filter(x=>x!==this);this.parent=null;}}
 }
 const doc={createElementNS:()=>new Element()},svg={querySelector(sel){
  if(sel==='[data-atmosphere-layer="window"]')return atmosphere;
  if(sel==='#workshop-atmosphere-bright')return true;
 }};
 const atmosphere=new Element(),outside=new Element();
 atmosphere.after=el=>outside.append(el);
 const scene={officeLayer:new Element(),propsLayer:new Element()},sound=[],clears=[];
 const r=createAmbientOfficeEncounters({scene,svg,onCue:(...args)=>sound.push(args),cancelCues:prefix=>clears.push(prefix)});
 function run(fn){
  const old=globalThis.document;
  globalThis.document=doc;
  try{fn({r,scene,sound,clears,outside});}finally{
   if(old===undefined)delete globalThis.document;else globalThis.document=old;
  }
 }
 return run;
}
const ctx={room:'bright',character:'pixel'};
const task=(kind,progress,variant=0)=>({id:kind,kind,progress,variant});
const attrs=(n,key)=>[n.attrs[key],...n.children.flatMap(child=>attrs(child,key))].filter(Boolean);

test('each ambient variant has one admitted renderer, phases, named props and a clean stop',()=>fixture()(({r,scene,outside})=>{
 for(const [kind,event] of Object.entries(events))for(let variant=0;variant<event.variants.length;variant++){
  const start=r.sample(task(kind,.12,variant),{...ctx,silent:true});
  const finish=r.sample(task(kind,.95,variant),{...ctx,silent:true});
  assert.equal(start.visible,true,kind);assert.ok(start.phase);
  assert.ok(start.pose);assert.equal(finish.payoff,true,kind);
  assert.equal(r.snapshot().variant,variant);
  assert.equal(r.sample(task(kind,.96,variant),{...ctx,busy:true}).visible,false);
  assert.equal(r.snapshot(),null);
  assert.deepEqual(attrs(scene.officeLayer,'data-ambient-encounter'),[]);
  assert.deepEqual(attrs(scene.propsLayer,'data-ambient-encounter-front'),[]);
  assert.deepEqual(attrs(outside,'data-ambient-encounter'),[]);
 }
 const cooldown=r.installCooler();
 assert.equal(attrs(scene.officeLayer,'data-oil-cooler').filter(s=>s==='fixture').length,1);
 assert.equal(r.installCooler(),cooldown);
 r.dispose();
 assert.equal(attrs(scene.officeLayer,'data-oil-cooler').length,0);
 assert.equal(outside.children.length,0);
}));

test('nap is visually sleepy before the chime, then types and accepts real hand solvers',()=>fixture()(({r,sound,clears})=>{
 const context={...ctx,solveHand(side,target){return {pose:{[side+'Contact']:target},error:0};}};
 assert.equal(r.sample(task('boss-nap',.28),context).pose.blink,true);
 const awake=r.sample(task('boss-nap',.40),context);
 assert.equal(awake.pose.blink,false);
 assert.equal(awake.phase,'wake');
 const type=r.sample(task('boss-nap',.51),context);
 assert.equal(type.phase,'typing-bare-wood');
 assert.ok(type.pose.rightContact);
 assert.equal(type.pose.leftContact,undefined,'the left hand remains the resting brace');
 assert.deepEqual(sound.map(([id])=>id),['wake-alarm','surprise','pen-tap','pen-tap']);
 r.sample(task('boss-nap',.51),context);
 assert.equal(sound.length,4);
 r.clear();
 assert.equal(clears.length,1);
}));

test('behind-glass clips are used and unknown rooms, replay drags and invalid tasks stay safe',()=>fixture()(({r,outside,sound})=>{
 assert.equal(r.sample(task('window-cleaner',.36),{...ctx,room:'lobby'}).visible,false);
 assert.equal(r.sample(task('window-cleaner',.36),ctx).visible,true);
 assert.deepEqual(attrs(outside,'mask'),['url(#workshop-atmosphere-bright)']);
 assert.equal(r.sample(task('window-cleaner',.85),{...ctx,scrubbing:true}).visible,true);
 assert.equal(sound.length,0);
 assert.equal(r.sample(task('window-cleaner',1),ctx).visible,false);
 assert.equal(r.sample(task('not-a-scene',.5),ctx).visible,false);
 assert.equal(r.sample(task('boss-nap',NaN),ctx).visible,false);
}));

test('oil cabinet and visiting cast share the real aisle floor and the pour stays registered to the enlarged spout',()=>fixture()(({r,scene})=>{
 const fixture=r.installCooler();
 assert.equal(fixture.g.attrs.transform,'translate(1009 550) rotate(0) scale(1.26)');
 assert.equal(fixture.g.children.length,2,'the cabinet has no shadow painted onto the trim');
 const f=r.sample(task('oil-cooler',.41,0),{...ctx,silent:true});
 assert.equal(f.phase,'fill');
 const ink=scene.officeLayer.children.at(-1);
 const visitor=ink.children.find(el=>el.attrs['data-colleague']==='pip');
 assert.match(visitor.attrs.transform,/^translate\(955 550\)/);
 const x=1009-8*1.26,y=550-77*1.26;
 const [stream]=ink.children.filter(el=>el.attrs['data-oil-cooler']==='stream');
 const cup=ink.children.find(el=>el.attrs['data-oil-cooler']==='cup');
 assert.equal(stream.attrs.d,'M'+x+' '+(y+1)+' V'+(y+28));
 assert.equal(stream.attrs.opacity,'1');
 assert.match(cup.attrs.transform,new RegExp('^translate\\('+x+' '+(y+27)+'\\)'));
 r.clear();
 assert.equal(fixture.lever.attrs.transform,undefined);
 assert.equal(scene.officeLayer.children.length,1);
}));

test('Employee of the Month uses the name the worker picker actually displays',()=>fixture()(({r,scene})=>{
 for(const [id,display] of Object.entries({pixel:'Pixel',nexus:'Sonny',aureus:'C-3PO',atlas:'Atlas'})){
  r.clear();
  r.sample(task('boss-awards',.66,3),{...ctx,character:id});
  assert.ok(attrs(scene.propsLayer,'data-ambient-caption').includes(display+' wins!'),id);
 }
}));

test('oil visitors enter from and return to the wings, with no center-stage spawn or pop-out',()=>fixture()(({r,scene})=>{
 for(const variant of [0,1,2,3]){
  r.clear();
  for(const t of [0,.999]){
   r.sample(task('oil-cooler',t,variant),ctx);
   const actor=scene.officeLayer.children.at(-1).children.find(el=>el.attrs['data-colleague']);
   const x=Number(actor.attrs.transform.match(/^translate\(([-.\d]+)/)[1]);
   assert.ok(x < -65 || x > 1601,'visible visitor at scene boundary: '+variant+': '+x);
  }
 }
}));

test('giant props leave the window between beats rather than popping off at the end',()=>fixture()(({r,outside})=>{
 const all=(n,k,v)=>[...(n.attrs[k]===v?[n]:[]),...n.children.flatMap(c=>all(c,k,v))];
 for(const t of [.56,.999]){
  r.sample(task('giant-window',t),ctx);
  const paneRight=930;
  for(const [prop,margin] of [['finger',50],['keypad',124]]){
   const [node]=all(outside,'data-ambient-giant',prop);
   const x=Number(node.attrs.transform.match(/^translate\(([-.\d]+)/)[1]);
   assert.ok(x>paneRight+margin,prop+' remains over window at '+t+': '+x);
  }
 }
}));

test('interruption cancels only sounds emitted by this exact ambient occurrence',()=>fixture()(({r,sound,clears})=>{
 const run=id=>r.sample({...task('boss-nap',.35),id},ctx);
 run('desk');run('desk:2');
 const [first,second]=sound.map(([,opts])=>opts.id);
 assert.equal(clears.length,1);
 assert.ok(first.startsWith(clears[0]));
 assert.ok(!second.startsWith(clears[0]));
 assert.ok(!('receiving-session'.startsWith(clears[0])));
 r.clear();assert.ok(second.startsWith(clears[1]));
}));

test('seat winner trophy paints above photographic foreground hands, others stay in the aisle',()=>fixture()(({r,scene})=>{
 scene.armLayer=new scene.officeLayer.constructor();
 r.sample(task('boss-awards',.66,3),ctx);
 assert.deepEqual(attrs(scene.armLayer,'data-trophy'),['employee-of-month']);
 assert.deepEqual(attrs(scene.officeLayer,'data-trophy'),[]);
 r.clear();assert.deepEqual(attrs(scene.armLayer,'data-trophy'),[]);
 r.sample(task('boss-awards',.66,1),ctx);
 assert.deepEqual(attrs(scene.officeLayer,'data-trophy'),['employee-of-month']);
 assert.deepEqual(attrs(scene.armLayer,'data-trophy'),[]);
}));
