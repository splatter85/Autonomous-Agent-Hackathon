import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {RECEIVING_GEOMETRY as G,MACHINE_CHOICES,PIPE_CHOICES,DEFAULT_RECEIVING_STYLE_PRESET,RECEIVING_STYLE_PRESETS,installReceivingEquipment} from './receiving-equipment.mjs';

// A minimal SVG tree exercises the production installer, mounts, and removals.
class Element {
  constructor(tag,doc){this.tag=tag;this.ownerDocument=doc;this.attrs={};this.children=[];this.handlers={};}
  setAttribute(name,value){this.attrs[name]=String(value);}
  getAttribute(name){return this.attrs[name]??null;}
  addEventListener(name,fn){this.handlers[name]=fn;}
  append(el){el.remove();el.parent=this;this.children.push(el);}
  remove(){
    if(this.parent){this.parent.children=this.parent.children.filter(node=>node!==this);this.parent=null;}
  }
  insertBefore(node,at){
    node.remove();node.parent=this;
    const index=this.children.indexOf(at);assert.notEqual(index,-1);this.children.splice(index,0,node);
  }
  get parentNode(){return this.parent??null;}
  get nextSibling(){
    if(!this.parent)return null;
    return this.parent.children[this.parent.children.indexOf(this)+1]??null;
  }
  replaceChildren(){for(const child of [...this.children])child.remove();}
  querySelector(query){
    const [,name,value]=/^\[([^=\]]+)(?:="([^"]*)")?\]$/.exec(query);
    for(const child of this.children){
      if(Object.hasOwn(child.attrs,name)&&(value===undefined||child.attrs[name]===value))return child;
      const nested=child.querySelector(query);if(nested)return nested;
    }
    return null;
  }
}
function workstation(){
  const doc={createElementNS:(_ns,tag)=>new Element(tag,doc)};
  const svg=doc.createElementNS(null,'svg'),tree=doc.createElementNS(null,'g');
  tree.setAttribute('data-scene','workstation');svg.append(tree);
  for(const name of ['machine-indicators','props','near-tray-lips','foreground-arms','indicators']){
    const layer=doc.createElementNS(null,'g');layer.setAttribute('data-layer',name);tree.append(layer);
  }
  const rims=tree.querySelector('[data-layer="near-tray-lips"]');
  const pending=doc.createElementNS(null,'g');pending.setAttribute('data-indicator','pending-label');rims.append(pending);
  const dispatch=doc.createElementNS(null,'g');dispatch.setAttribute('data-status-engraving','dispatch');rims.append(dispatch);
  return {svg,tree};
}
test('receiving geometry registers the existing routes/pickup and oblique new feeder once',()=>{
  const calibration=JSON.parse(readFileSync(new URL('./scene-calibration.json',import.meta.url),'utf8'));
  for(const key of ['intake','outlet','intakeRoute','outboundRoute'])assert.deepEqual(G[key],calibration.anchors[key]);
  assert.deepEqual([G.tubeMouth.x,G.tubeMouth.y],G.intakeRoute.at(-1));
  assert.equal((G.feederBack.x+G.feederNear.x)/2,G.feeder.x);
  assert.equal((G.feederBack.y+G.feederNear.y)/2,G.feeder.y);
  assert.ok(G.paperLength>G.pinchBehindLeadingEdge);
  assert.deepEqual(G.feedDirection,{x:1,y:0});
  assert.ok(Object.isFrozen(G.feeder)&&Object.isFrozen(G.intakeRoute[0]));
});
test('combined intake and pipe presets expose the four supported style families',()=>{
  assert.deepEqual(RECEIVING_STYLE_PRESETS,[
    {id:'legacy',label:'Original',machine:'legacy',inbound:'legacy',outlet:'legacy'},
    {id:'retro',label:'Retro Mechanical',machine:'retro',inbound:'classic',outlet:'classic'},
    {id:'industrial',label:'Industrial',machine:'industrial',inbound:'industrial',outlet:'industrial'},
    {id:'smart',label:'Futuristic',machine:'smart',inbound:'transit',outlet:'transit'}
  ]);
  assert.equal(DEFAULT_RECEIVING_STYLE_PRESET,'retro');
  assert.ok(Object.isFrozen(RECEIVING_STYLE_PRESETS));
  for(const preset of RECEIVING_STYLE_PRESETS){
    assert.ok(Object.isFrozen(preset));
    assert.ok(MACHINE_CHOICES.some(choice=>choice.id===preset.machine));
    assert.ok(PIPE_CHOICES.some(choice=>choice.id===preset.inbound));
    assert.ok(PIPE_CHOICES.some(choice=>choice.id===preset.outlet));
  }
});
test('27 registered style combinations preserve each active paper mount and paint the intended family',()=>{
  const {svg,tree}=workstation(),ui=installReceivingEquipment(svg);
  const pending=svg.querySelector('[data-indicator="pending-label"]');
  const tray=svg.querySelector('[data-receiving-layer="tray-lip"]');
  const pendingLayer=svg.querySelector('[data-receiving-layer="pending-label"]');
  const roller=svg.querySelector('[data-receiving-layer="roller-lip"]');
  const paper=svg.ownerDocument.createElementNS(null,'g');
  ui.paperLayer.append(paper);
  const mounted=[...tree.children];
  let checked=0;
  for(const machine of MACHINE_CHOICES.slice(1))for(const inbound of PIPE_CHOICES.slice(1))for(const outlet of PIPE_CHOICES.slice(1)){
    ui.setActivity({approach:.8,hatch:1,feed:.47,scan:.25,outlet:.4});
    ui.setStyles({machine:machine.id,inbound:inbound.id,outlet:outlet.id});
    assert.ok(svg.querySelector('[data-machine-shell="'+machine.id+'"]'));
    assert.equal(svg.querySelector('[data-pipe-shell="inbound"]').attrs['data-pipe-style'],inbound.id);
    assert.equal(svg.querySelector('[data-pipe-shell="outlet"]').attrs['data-pipe-style'],outlet.id);
    assert.equal(paper.parent,ui.paperLayer);
    assert.equal(pending.parent,pendingLayer);
    assert.ok(tree.children.indexOf(tray)<tree.children.indexOf(pendingLayer));
    assert.ok(tree.children.indexOf(pendingLayer)<tree.children.indexOf(ui.paperLayer));
    assert.ok(tree.children.indexOf(ui.paperLayer)<tree.children.indexOf(roller));
    assert.deepEqual(tree.children,mounted);
    assert.notEqual(svg.querySelector('[data-equipment-motion="scan"]').attrs.opacity,'0.00');
    checked++;
  }
  assert.equal(checked,27);
  const front=svg.querySelector('[data-receiving-layer="roller-lip"]');
  assert.ok(tree.children.indexOf(ui.paperLayer)<tree.children.indexOf(front));
  assert.ok(tree.children.indexOf(front)<tree.children.indexOf(svg.querySelector('[data-layer="foreground-arms"]')));
});
test('selection validation is atomic, lifecycle is idempotent, and style switches keep source count',()=>{
  const {svg,tree}=workstation(),original=[...tree.children];
  const pending=svg.querySelector('[data-indicator="pending-label"]');
  const pendingParent=pending.parent;
  const pendingNext=pending.nextSibling;
  const ui=installReceivingEquipment(svg);
  assert.match(ui.feederClip,/feed-plane\)$/);
  assert.throws(()=>ui.setStyles({machine:'retro',inbound:'invalid'}),RangeError);
  assert.ok(svg.querySelector('[data-machine-shell="legacy"]'));
  ui.setReceived(3);
  ui.setStyles({machine:'retro',inbound:'classic'});
  const count=svg.querySelector('[data-equipment-count]');
  assert.equal(count.textContent,'0003');
  ui.setStyles({outlet:'industrial'});
  assert.equal(count,svg.querySelector('[data-equipment-count]'));
  ui.setReceived(-1);assert.equal(count.textContent,'—');
  ui.setActivity({scan:.5,hatch:1});
  ui.reset();assert.equal(svg.querySelector('[data-equipment-motion="scan"]').attrs.opacity,'0.00');
  ui.dispose();ui.dispose();
  assert.deepEqual(tree.children,original);
  assert.equal(pending.parent,pendingParent);
  assert.equal(pending.nextSibling,pendingNext);
});
const tick=()=>new Promise(resolve=>setImmediate(resolve));
test('matched presets point at registered packaged artwork while mixed styling restores vectors',async()=>{
  const {svg,tree}=workstation(),photo=svg.ownerDocument.createElementNS(null,'image');
  photo.setAttribute('data-equipment-photo','');
  photo.setAttribute('data-equipment-photo-base','../assets/equipment-photographic/');
  tree.append(photo);
  const ui=installReceivingEquipment(svg,{loadPhoto:()=>Promise.resolve()}),paper=svg.ownerDocument.createElementNS(null,'g');
  ui.paperLayer.append(paper);
  const manifest=readFileSync(new URL('../release-files.txt',import.meta.url),'utf8').split(/\r?\n/);
  for(const {id,machine,inbound,outlet} of RECEIVING_STYLE_PRESETS){
    ui.setStyles({machine,inbound,outlet});
    await tick();
    assert.equal(photo.getAttribute('href'),'../assets/equipment-photographic/'+id+'.webp');
    assert.equal(photo.getAttribute('display'),'inline');
    assert.equal(svg.querySelector('[data-pipe-shell="inbound"]').getAttribute('data-pipe-style'),inbound);
    assert.equal(svg.querySelector('[data-pipe-shell="outlet"]').getAttribute('data-pipe-style'),outlet);
    assert.ok(manifest.includes('assets/equipment-photographic/'+id+'.webp'));
    assert.equal(readFileSync(new URL('../assets/equipment-photographic/'+id+'.webp',import.meta.url)).subarray(8,12).toString(),'WEBP');
    assert.equal(paper.parentNode,ui.paperLayer);
  }
  ui.setStyles({inbound:'classic'});
  assert.equal(photo.getAttribute('display'),'none');
  assert.equal(svg.querySelector('[data-pipe-shell="inbound"]').getAttribute('data-pipe-style'),'classic');
  ui.dispose();
  assert.equal(photo.getAttribute('display'),'none');
});
test('an unavailable or superseded plate never takes down the registered machine or its work',async()=>{
  const {svg,tree}=workstation(),photo=svg.ownerDocument.createElementNS(null,'image');
  photo.setAttribute('data-equipment-photo','');
  photo.setAttribute('data-equipment-photo-base','../assets/equipment-photographic/');
  tree.append(photo);
  const requests=new Map();
  const ui=installReceivingEquipment(svg,{loadPhoto:url=>new Promise((resolve,reject)=>requests.set(url.split('/').at(-1),{resolve,reject}))});
  const paper=svg.ownerDocument.createElementNS(null,'g');ui.paperLayer.append(paper);
  const choice=id=>{const {machine,inbound,outlet}=RECEIVING_STYLE_PRESETS.find(p=>p.id===id);ui.setStyles({machine,inbound,outlet});};
  const count=()=>svg.querySelector('[data-equipment-count]').textContent;
  ui.setReceived(12);
  ui.setActivity({scan:.5,feed:.5});
  choice('retro');await tick();
  assert.equal(photo.getAttribute('data-equipment-photo-state'),'loading');
  assert.equal(photo.getAttribute('display'),'none');
  assert.ok(svg.querySelector('[data-machine-shell="retro"]').children.length>1);
  requests.get('retro.webp').reject(new Error('fixture 404'));await tick();
  assert.equal(photo.getAttribute('data-equipment-photo-state'),'failed');
  assert.equal(count(),'0012');
  choice('industrial');await tick();
  choice('smart');await tick();
  requests.get('industrial.webp').resolve();requests.get('legacy.webp').resolve();await tick();
  assert.equal(photo.getAttribute('data-equipment-photo-state'),'loading');
  assert.ok(svg.querySelector('[data-machine-shell="smart"]'));
  assert.equal(photo.getAttribute('display'),'none');
  requests.get('smart.webp').resolve();await tick();
  assert.equal(photo.getAttribute('data-equipment-photo-state'),'ready');
  assert.match(photo.getAttribute('href'),/smart\.webp$/);
  assert.equal(count(),'0012');
  photo.handlers.error();
  assert.equal(photo.getAttribute('data-equipment-photo-state'),'failed');
  assert.equal(photo.getAttribute('display'),'none');
  choice('retro');await tick();
  requests.get('retro.webp').reject(new Error('still missing'));await tick();
  assert.equal(count(),'0012');
  assert.equal(paper.parentNode,ui.paperLayer);
  assert.notEqual(svg.querySelector('[data-equipment-motion="scan"]').getAttribute('opacity'),'0.00');
});
