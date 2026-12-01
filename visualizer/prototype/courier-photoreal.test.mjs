import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {COURIER_VARIANTS,courierFrame,mountCourier} from './receiving-couriers.mjs';
import {courierPhotoArmPose,courierPhotoHeadFacing,courierPhotoSource,inspectCourierPhoto} from './courier-photoreal.mjs';

const sources={
  bolt:'61e3d1ea951333f6cc6a341fef83ff6917b2e6ad587249d9fa5d2aff6e74aa4d',
  reginald:'fee71e7c6fafde602f4099a82227de877f45ce5727f7a882958d1375b5471f51',
  tank:'e132189dccf76190bdcabe185a86ca7b6c37ed1c193004b1f5750dc38e41f34d',
  zip:'de16c220b6019cf724a8fdd220e831c7fc758a9e4f422e3a35c5ab47e3a7f447'
};
class Node {
  constructor(doc,tag){this.ownerDocument=doc;this.tagName=tag;this.children=[];this.attrs={};this.events={};}
  setAttribute(key,value){this.attrs[key]=String(value);}
  addEventListener(name,fire){this.events[name]=fire;}
  append(child){child.remove();child.parentNode=this;this.children.push(child);}
  insertBefore(child,next){child.remove();child.parentNode=this;this.children.splice(this.children.indexOf(next),0,child);}
  remove(){if(this.parentNode) this.parentNode.children=this.parentNode.children.filter(e=>e!==this);this.parentNode=null;}
  get lastElementChild(){return this.children.at(-1);}
}
const tree=n=>[n,...n.children.flatMap(tree)];
function fixture(name){
  const loads=[];
  const doc={defaultView:{Image:class {
    set src(href){loads.push(href);doc.images.push(this);}
  }},images:[],createElementNS(ns,tag){return new Node(doc,tag);}};
  const rear=new Node(doc,'root'),front=new Node(doc,'root');
  const make=(variant='normal')=>mountCourier({actorLayer:rear,handLayer:front,feederClip:'url(#feeder)',courier:name,variant});
  return {rear,front,loads,doc,make,images:()=>[...tree(rear),...tree(front)].filter(e=>'data-photoreal-part' in e.attrs)};
}
const eventually=()=>new Promise(resolve=>setImmediate(resolve));

test('all photo courier elbow paths keep performance pinches and have a relaxed exit',()=>{
  for(const [courier,variants] of Object.entries(COURIER_VARIANTS)){
    for(const variant of Object.keys(variants)){
      let previous=null;
      for(let tick=0;tick<=500;tick++){
        const progress=tick/500,f=courierFrame({courier,variant,progress});
        const arms=[0,1].map(i=>courierPhotoArmPose(f,i));
        for(const [i,a] of arms.entries()){
          const sameAuthored=progress<.645||(courier==='bolt'&&variant==='funny-b'&&progress<=.728);
          if(sameAuthored)assert.deepEqual(a.hand,f.hands[i],courier+' '+variant+' at '+progress);
          const d=Math.hypot(a.wrist.x-a.shoulder.x,a.wrist.y-a.shoulder.y);
          const upper=Math.hypot(a.elbow.x-a.shoulder.x,a.elbow.y-a.shoulder.y);
          assert.ok(Number.isFinite(upper)&&upper<Math.max(d,3)*.66);
          if(progress>.77){
            assert.ok(a.wrist.y>a.elbow.y&&a.elbow.y>a.shoulder.y,'no raised elbows during walk-away');
            assert.ok(Math.abs(a.elbow.x-a.shoulder.x)<12,'no elbows jutting out in silhouette');
          }
          if(previous)assert.ok(Math.hypot(a.elbow.x-previous[i].elbow.x,a.elbow.y-previous[i].elbow.y)<8,'no elbow snap');
        }
        previous=arms;
      }
    }
  }
  const frame=progress=>courierFrame({courier:'zip',variant:'funny-b',progress});
  assert.equal(courierPhotoHeadFacing(frame(.26)).direction,1);
  assert.equal(courierPhotoHeadFacing(frame(.34)).direction,-1);
  assert.equal(courierPhotoHeadFacing(frame(.46)).direction,1);
  assert.equal(courierPhotoHeadFacing(frame(.8)).direction,-1);
});

test('the exact four approved concept files feed 17 independently clipped moving layers',async ()=>{
  for(const [name,digest] of Object.entries(sources)){
    const url=courierPhotoSource(name);
    assert.match(new URL(url).pathname,new RegExp('/assets/photoreal-courier/'+name+'-concept[.]png$'));
    const bytes=await readFile(new URL(url));
    assert.equal(createHash('sha256').update(bytes).digest('hex'),digest);
    assert.deepEqual(inspectCourierPhoto(name),{width:1122,height:1402,parts:17,allClipped:true});
  }
});
test('photo layers wait for verified natural dimensions and do not replace the sheet or its feeder mask',async ()=>{
  for(const name of Object.keys(sources)){
    const {rear,front,doc,loads,make,images}=fixture(name),rig=make();
    const ar=rear.children[0],ov=front.children[0];
    assert.equal(ar.attrs['data-courier-sprite'],'loading');
    assert.ok(images().every(e=>!e.attrs.href));
    assert.equal(loads.length,1);
    const image=doc.images[0];image.naturalWidth=1122;image.naturalHeight=1402;image.onload();
    await eventually();
    assert.equal(ar.attrs['data-courier-sprite'],'ready');
    assert.equal(ov.attrs['data-courier-sprite'],'ready');
    assert.equal(images().length,17);
    assert.ok(images().every(e=>e.attrs.href===loads[0]&&e.attrs['clip-path'].startsWith('url(#')));
    const sheet=tree(ov).find(e=>e.attrs['data-courier-paper']==='true');
    assert.equal(sheet.parentNode.attrs['clip-path'],'url(#feeder)');
    const phase=.60, holding=rig.sample(phase), actor=tree(ar).find(e=>e.attrs['data-courier-photoreal']==='rear');
    assert.equal(holding.paper.owner,'courier');
    assert.ok(tree(actor).some(e=>e.attrs['data-photo-planted']==='true'));
    assert.ok(actor.children.findIndex(e=>e.attrs['data-photoreal-grip']==='far')<actor.children.findIndex(e=>e.attrs['data-photoreal-motion']==='shell'));
    const grip=tree(ov).find(e=>e.attrs['data-photoreal-grip']==='near');
    assert.ok(ov.children.indexOf(sheet.parentNode)<ov.children.indexOf(grip.parentNode),'near hand over the clipped page');
    assert.equal(grip.attrs['data-photo-pinch'],'true');
    const cap=tree(grip).find(e=>e.attrs['data-photoreal-part']==='arm-1-digits');
    assert.match(cap.attrs.transform,/translate\(0 0\)/);
    assert.equal(rig.sample(.665).paper.owner,'rollers');
    assert.equal(grip.attrs['data-photo-pinch'],'false');
    const open=cap.attrs.transform;
    rig.sample(.73);rig.sample(.665);
    assert.equal(cap.attrs.transform,open,'seeking does not change open-grip geometry');
    rig.sample(.79);assert.equal(actor.attrs['data-photo-facing'],'-1');
    rig.dispose();assert.equal(images().length,0);
  }
});

test('the Reginald gag closes around the cloth, not a page already held by the far gripper',async()=>{
  const {rear,front,doc,make}=fixture('reginald'),rig=make('funny-b');
  Object.assign(doc.images[0],{naturalWidth:1122,naturalHeight:1402}).onload();
  await eventually();
  const f=rig.sample(.405);
  const far=tree(rear).find(e=>e.attrs['data-photoreal-grip']==='far');
  const near=tree(front).find(e=>e.attrs['data-photoreal-grip']==='near');
  assert.equal(f.paper.owner,'courier');
  assert.equal(far.attrs['data-photo-grasp'],'paper');
  assert.equal(near.attrs['data-photo-pinch'],'false');
  assert.equal(near.attrs['data-photo-grasp'],'cloth');
  rig.sample(.60);
  assert.equal(near.attrs['data-photo-grasp'],'paper');
  rig.dispose();
});

test('a failed decode or image error keeps transparent vector fallback and clears correctly',async ()=>{
  for(const problem of ['decode','dimensions','after-ready','disposed-before-ready']){
    const {rear,front,doc,make,images}=fixture('bolt'),rig=make();
    const ar=rear.children[0],ov=front.children[0],image=doc.images[0];
    if(problem==='decode')image.onerror();
    else {
      image.naturalWidth=problem==='dimensions'?16:1122;image.naturalHeight=1402;
      if(problem==='disposed-before-ready')rig.dispose();
      image.onload();
    }
    await eventually();
    if(problem==='disposed-before-ready'){
      assert.equal(images().length,0);continue;
    }
    if(problem==='after-ready'){
      assert.equal(ar.attrs['data-courier-sprite'],'ready');
      images()[0].events.error();
    }
    assert.equal(ar.attrs['data-courier-sprite'],'fallback');
    assert.equal(ov.attrs['data-courier-sprite'],'fallback');
    assert.ok([...tree(ar),...tree(ov)].filter(e=>e.attrs['data-courier-photoreal']).every(el=>el.attrs.display==='none'));
    assert.ok(tree(ar).filter(e=>e.attrs.visibility).every(e=>e.attrs.visibility==='visible'));
    rig.dispose();
  }
});
