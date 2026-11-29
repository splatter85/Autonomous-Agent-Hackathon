import test from 'node:test';
import assert from 'node:assert/strict';
import {deskSourceEligible} from './desk-policy.mjs';

const demo=()=>({phase:'idle',activeItem:null,queued:[],reviews:[],director:false,continuity:false});
const observed=()=>({phase:'idle',activeItem:null,reviewCount:0,director:false,continuity:false,
  quality:{activity:'current',reviews:'current',director:'current',continuity:'current'},
  workload:{pendingQuality:'current',pending:0}});
test('ready labeled demonstrations can play only with clear hands and role/review facts',()=>{
  const state=demo();assert.equal(deskSourceEligible({demoState:state}),true);
  for(const [key,value] of [['phase','working'],['activeItem','job'],['queued',['job']],['reviews',['review']],['director',true],['continuity',true]])
    assert.equal(deskSourceEligible({demoState:{...state,[key]:value}}),false,key);
  assert.deepEqual(state,demo());assert.equal(deskSourceEligible({demoState:state,attached:true}),false);
});
test('only a connected, current idle cut with known inactive roles and zero reviews is eligible',()=>{
  const observation=observed(),args={observation,attached:true,feedCurrent:true};
  assert.equal(deskSourceEligible(args),true);
  assert.equal(deskSourceEligible({...args,attached:false}),false);
  assert.equal(deskSourceEligible({...args,feedCurrent:false}),false);
  for(const facet of ['activity','reviews','director','continuity'])for(const value of ['stale','unavailable',undefined])
    assert.equal(deskSourceEligible({...args,observation:{...observation,quality:{...observation.quality,[facet]:value}}}),false,facet+'/'+value);
  for(const [key,value] of [['phase','waiting'],['activeItem','job'],['reviewCount',1],['director',true],['continuity',true]])
    assert.equal(deskSourceEligible({...args,observation:{...observation,[key]:value}}),false,key);
  assert.equal(deskSourceEligible({...args,observation:{...observation,workload:{pendingQuality:'stale',pending:0}}}),false);
  assert.equal(deskSourceEligible({...args,observation:{...observation,workload:{pendingQuality:'current',pending:1}}}),false);
  assert.deepEqual(observation,observed());
});
