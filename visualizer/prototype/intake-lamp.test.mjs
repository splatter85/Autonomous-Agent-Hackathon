import assert from 'node:assert/strict';
import test from 'node:test';
import {createIntakeLamp,paintIntakeLamp,PREVIEW_PULSE_MS} from './intake-lamp.mjs';

const makeLive=(phase='reading')=>({source:{provenance:'producer'},status:'current',now:1000,
 observation:{phase:'idle',receivedItems:['000003'],intakeActivity:{phase,item:'000003',deadline:2000}}});

test('intake evidence follows the same current captured item after its delivery',()=>{
 const lamp=createIntakeLamp();
 const live=makeLive();
 assert.equal(lamp(live).phase,'reading');
 assert.equal(lamp({...live,deliveryPending:n=>n==='000003'}).phase,'');
 assert.equal(lamp({...live,deliveryPending:n=>n==='000004'}).phase,'reading');
 assert.equal(lamp(makeLive('waiting')).phase,'waiting');
 assert.equal(lamp(makeLive('checked')).phase,'checked');
 assert.deepEqual(lamp({...makeLive('flagged'),reduced:true}),{phase:'flagged',steady:true,label:'Intake flagged'});
 for(const status of ['stale','unavailable','connecting'])assert.equal(lamp({...live,status}).phase,'');
 for(const phase of ['stopped','stopped.owner'])assert.equal(lamp({...live,observation:{...live.observation,phase}}).phase,'');
 assert.equal(lamp({...live,observation:{...live.observation,receivedItems:['000004']}}).phase,'');
 assert.equal(lamp({...live,now:2000}).phase,'');
 assert.equal(lamp({...live,hidden:true}).phase,'');
 assert.equal(lamp({...live,source:{provenance:'fixture'}}).phase,'');
 assert.equal(lamp({...live,source:null}).phase,'');
});

test('the demo indicator lasts for three quick pulses, and cannot bleed over into an import or live feed',()=>{
 const lamp=createIntakeLamp();
 const state={intake:'green',phase:'intake',received:['job-1']};
 assert.equal(lamp({state,now:100}).phase,'demo-checked');
 assert.equal(lamp({state:{...state,intake:'off',phase:'working'},now:100+PREVIEW_PULSE_MS-1}).phase,'demo-checked');
 assert.equal(lamp({state:{...state,intake:'off'},now:100+PREVIEW_PULSE_MS}).phase,'');
 const red={intake:'red',phase:'intake',received:['job-1','job-2']};
 assert.equal(lamp({state:red,now:5000}).phase,'demo-flagged');
 assert.equal(lamp({state:{...red,intake:'off',phase:'stopped'},now:5001}).phase,'');
 const next={...red,received:[...red.received,'job-3']};
 assert.equal(lamp({state:next,now:5100}).phase,'demo-flagged');
 assert.equal(lamp({source:{provenance:'producer'},status:'connecting',state:next,now:5110}).phase,'');
 assert.equal(lamp({observation:{phase:'idle'},state:next,now:5120}).phase,'');
 assert.equal(lamp({state:{...next,intake:'off'},now:5130}).phase,'');
});

test('visual lamp updates only attributes and exposes no new visible floating label',()=>{
 const attributes=new Map();
 const el={setAttribute:(k,v)=>attributes.set(k,v),getAttribute:k=>attributes.get(k)??null,
  removeAttribute:k=>attributes.delete(k)};
 paintIntakeLamp(el,{phase:'flagged',steady:false,label:'Intake flagged'});
 assert.equal(attributes.get('display'),'inline');
 assert.equal(attributes.get('aria-label'),'Intake flagged');
 assert.equal(attributes.get('data-intake-steady'),'false');
 paintIntakeLamp(el,{phase:'flagged',steady:true,label:'Intake flagged'});
 assert.equal(attributes.get('data-intake-steady'),'true');
 paintIntakeLamp(el,{phase:'',steady:true,label:''});
 assert.deepEqual([...attributes],[['display','none']]);
});
