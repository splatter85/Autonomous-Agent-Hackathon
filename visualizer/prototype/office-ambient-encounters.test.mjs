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
 const r=createAmbientOfficeEncounters({scene,svg,onCue:(...args)=>sound.push(args),cancelCues:()=>clears.push(true)});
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
