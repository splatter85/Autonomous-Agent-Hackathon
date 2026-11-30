import test from 'node:test';
import assert from 'node:assert/strict';
import {createScenePolish,createCountTracker,createMicroActing,validatedPreferences,createPreferences,takeVariation,fatiguePolicy,synthesizeAmbience,duckDuration} from './polish.mjs';
test('count effects require consecutive current observations in one scope',()=>{
 const track=createCountTracker(),q={received:'current',completed:'current',reviews:'current'};
 assert.deepEqual(track('a',{received:3},q,true),[]);
 assert.deepEqual(track('a',{received:4},q,true),['received']);
 assert.deepEqual(track('a',{received:5},{...q,received:'stale'},true),[]);
 assert.deepEqual(track('a',{received:7},q,true),[]);
 assert.deepEqual(track('b',{received:9},q,true),[]);
 assert.deepEqual(track('b',{received:10},q,false),[]);
});
test('receiving keeps its tube lights and leaves the machine face free of an overlay plate',()=>{
 const document={createElementNS:(_ns,tag)=>element(tag)};
 function element(tag){
  return {tag,ownerDocument:document,attrs:{},children:[],
   setAttribute(key,value){this.attrs[key]=String(value);},
   append(child){this.children.push(child);},prepend(){},remove(){}};
 }
 const scene={propsLayer:element('g'),officeLayer:element('g')};
 const machineLayer=element('g');
 const svg={querySelector:()=>machineLayer};
 const polish=createScenePolish(svg,scene,{intakeRoute:[[0,0],[10,10]]},
   (_route,t)=>({x:t*10,y:t*10,rotation:0}));
 polish.travel('intake',.4,false);polish.tick(100,'bright');
 const guide=scene.propsLayer.children[0];
 assert.equal(guide.attrs.display,'inline');
 assert.equal(guide.children.length,4);
 assert.deepEqual(machineLayer.children,[]);
 polish.clear();
 assert.equal(guide.attrs.display,'none');
 polish.dispose();
});
test('micro performances require eligibility and exclude the gold robot',()=>{
 const act=createMicroActing(),a={identity:'test',character:'pixel',eligible:true,quiet:true};
 act({...a,time:0});assert.deepEqual(act({...a,time:20000,beat:{phase:.5}}),{});
 assert.equal(act({...a,time:57050}).view,'front');
 assert.deepEqual(act({...a,time:57051,character:'aureus'}),{});
 const waiting=createMicroActing();waiting({...a,time:0,waiting:true});
 assert.ok(waiting({...a,time:12000,waiting:true}).gazeX<0);
 assert.deepEqual(waiting({...a,time:12001,waiting:true,eligible:false}),{});
});
test('appearance preferences validate and tolerate blocked storage',()=>{
 assert.deepEqual(validatedPreferences({room:'study',desk:'bogus',sound:true,cinema:true}),{room:'study',cinema:true});
 let saved='{}';const store={getItem:()=>saved,setItem:(_,v)=>saved=v};
 createPreferences(store).save({character:'nexus',tube:'nickel'});
 assert.deepEqual(createPreferences(store).get(),{character:'nexus',tube:'nickel'});
 createPreferences(store).save({autoCinematics:false,cinema:true});
 assert.deepEqual(createPreferences(store).get(),{character:'nexus',tube:'nickel',autoCinematics:false,cinema:true});
 assert.deepEqual(validatedPreferences({autoCinematics:'true',cinema:false}),{cinema:false});
 const blocked=createPreferences({getItem(){throw Error()},setItem(){throw Error()}});
 blocked.save({room:'bright'});assert.equal(blocked.get().room,'bright');
});
test('foley variation is bounded; fatigue preserves role cues',()=>{
 assert.deepEqual(takeVariation('director','a',1),{gain:1,cents:0});
 const v=takeVariation('paper','a',1);assert.deepEqual(v,takeVariation('paper','a',1));
 assert.ok(v.gain>=.94&&v.gain<=1.06&&Math.abs(v.cents)<=20);
 assert.deepEqual(fatiguePolicy(1,1),{gain:1,spacing:1});
 assert.ok(fatiguePolicy(100,1800000).gain<1);
 assert.equal(duckDuration('director'),850);assert.equal(duckDuration('nib'),0);
});
test('room ambience has clean loop edges, finite distinct low-level samples',()=>{
 const a=synthesizeAmbience('bright'),b=synthesizeAmbience('observatory');
 assert.equal(a.length,96000);assert.equal(a[0],0);assert.ok(Math.abs(a.at(-1))<.001);
 assert.ok(a.every(x=>Number.isFinite(x)&&Math.abs(x)<.2));
 assert.notDeepEqual(a,b);
});
