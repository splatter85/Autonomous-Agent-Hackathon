import test from 'node:test';
import assert from 'node:assert/strict';
import {createCountryWardrobe} from './country-wardrobe.mjs';
import {cowboyHatSpec} from './cowboy-hats.mjs';
import {pixelContact,solveContact} from './motion.js';

const doc={createElementNS(_ns,tag){
  return {tag,ownerDocument:doc,parentNode:null,children:[],attrs:new Map(),
    setAttribute(k,v){this.attrs.set(k,String(v));},getAttribute(k){return this.attrs.get(k)??null;},
    append(node){node.remove();this.children.push(node);node.parentNode=this;},
    insertBefore(node,before){node.remove();this.children.splice(this.children.indexOf(before),0,node);node.parentNode=this;},
    remove(){if(this.parentNode){const a=this.parentNode.children;a.splice(a.indexOf(this),1);this.parentNode=null;}}};
}};
const group=()=>doc.createElementNS('','g');
const crowns={pixel:[768,206.8],nexus:[769.62,130.68],atlas:[769.56,360.28],aureus:[775.29,172.26]};

function fixture(character){
  const storageLayer=group(),headLayer=group(),handLayer=group();
  const wardrobe=createCountryWardrobe({scene:{storageLayer}});
  const [x,y]=crowns[character],m={a:1,b:0,c:0,d:1,e:x,f:y},right={layer:handLayer,grip:pixelContact({},'right')};
  const attachments={character,crown:{x,y},head:{layer:headLayer,matrix:m},right};
  const solve=character==='atlas'?solveContact:(_side,target)=>({error:0,pose:{rightContact:target}});
  const base={wanted:true,canHandle:true,attachments,character,basePose:{},resolveContact:solve};
  function tick(t,changes={}){
    const result=wardrobe.sample(t,{...base,...changes}),p=result.pose;
    right.grip=p.rightContact??pixelContact(p,'right');
    wardrobe.updateContacts(attachments);
    const hat=[...headLayer.children,...handLayer.children].find(n=>n.getAttribute('data-cowboy-hat'));
    return {hat,result,state:wardrobe.snapshot(),clip:handLayer.children.find(n=>n.getAttribute('data-hat-dressing'))};
  }
  return {wardrobe,headLayer,handLayer,storageLayer,right,attachments,tick};
}

for(const character of Object.keys(crowns))test(character+' seats, stows the free hand, waits through work and takes the hat off',()=>{
  const {tick,headLayer,handLayer,storageLayer}=fixture(character);
  let hand=false,head=false,clip=false,retained;
  for(let t=0;t<=3200;t+=16){
    const row=tick(t);retained??=row.hat;
    assert.equal(row.hat,retained,'one physical hat');
    hand||=row.state.owner==='right';head||=row.state.owner==='head';clip||=!!row.clip;
    if(row.state.owner==='head')assert.equal(row.hat.parentNode,headLayer);
    if(row.state.owner==='right'&&t>0 && character!=='pixel'){
      const m=row.hat.getAttribute('transform').slice(7,-1).split(' ').map(Number);
      const brim=cowboyHatSpec(character).brim,grip=row.result.pose.rightContact??pixelContact(row.result.pose,'right');
      assert.ok(Math.hypot(m[0]*brim.x+m[2]*brim.y+m[4]-grip.x,m[1]*brim.x+m[3]*brim.y+m[5]-grip.y)<.001);
    }
  }
  assert.ok(hand&&head);assert.equal(clip,character==='pixel');
  assert.equal(handLayer.children.length,0,'empty tool stowed');
  let row=tick(6000,{wanted:false,canHandle:false});
  assert.deepEqual([row.state.state,row.state.pendingRemoval,row.result.handling],['worn',true,false]);
  assert.deepEqual(row.result.pose,{});
  assert.equal(row.hat,retained);assert.equal(row.hat.parentNode,headLayer);
  for(let t=6200;t<=9432;t+=16)row=tick(t,{wanted:false});
  assert.equal(row.state.state,'absent');
  assert.deepEqual([headLayer.children.length,handLayer.children.length,storageLayer.children.length],[0,0,0]);
});

test('reversal keeps the same physical occurrence, work preemption and lifecycle cuts retire its owned art',()=>{
  const {tick,wardrobe,headLayer,handLayer,storageLayer}=fixture('pixel');
  tick(0);const before=tick(900);
  const after=tick(916,{wanted:false});
  assert.equal(after.hat,before.hat);
  assert.ok(after.state.progress<before.state.progress);
  const interrupted=tick(932,{canHandle:false});
  assert.equal(interrupted.state.state,'absent');assert.deepEqual(interrupted.result.pose,{});
  tick(1990);tick(2000);tick(4400);
  const work=tick(4416,{canHandle:false});
  assert.equal(work.state.state,'worn');assert.equal(work.hat.parentNode,headLayer);
  const cut=tick(4432,{blocked:true});assert.equal(cut.state.state,'absent');
  assert.deepEqual([headLayer.children.length,handLayer.children.length,storageLayer.children.length],[0,0,0]);
  wardrobe.dispose();assert.equal(tick(5000).state.state,'absent');
});

test('an unreachable external brim starts no hand or artwork',()=>{
  const {tick,handLayer,storageLayer}=fixture('nexus');
  const row=tick(0,{resolveContact:()=>({error:8})});
  assert.equal(row.state.state,'absent');assert.equal(row.result.handling,false);
  assert.equal(handLayer.children.length+storageLayer.children.length,0);
});
