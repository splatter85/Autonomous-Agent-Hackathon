import test from 'node:test';
import assert from 'node:assert/strict';
import registration from './cast-registration.json' with {type:'json'};
import {createDeskProps} from './desk-props.mjs';
import {pixelContact} from './motion.js';

const cast = ['pixel','nexus','atlas','aureus'];
const props = ['desk-top','desk-keepsake'];

class Layer {
  constructor() {
    this.ownerDocument={createElementNS:()=>new Layer()};
    this.children=[];
    this.attrs={};
  }
  setAttribute(name,value) { this.attrs[name]=String(value); }
  appendChild(child) { child.remove(); this.children.push(child); child.parentNode=this; }
  insertBefore(child,reference) {
    child.remove(); this.children.splice(this.children.indexOf(reference),0,child); child.parentNode=this;
  }
  get nextSibling() {
    if (!this.parentNode) return null;
    return this.parentNode.children[this.parentNode.children.indexOf(this)+1]??null;
  }
  remove() {
    if (this.parentNode) this.parentNode.children=this.parentNode.children.filter(node=>node!==this);
    this.parentNode=null;
  }
}

function fixture(kind, character='pixel') {
  const scene={deskPropsLayer:new Layer(),storageLayer:new Layer()};
  const gripLayer=new Layer(), cues=[];
  const desk=createDeskProps({scene,onCue:(name,options)=>cues.push({name,...options})});
  assert.ok(desk.begin(kind,0,{id:'occurrence',character}));
  const art=scene.storageLayer.children[1], shadow=scene.storageLayer.children[0];
  function frame(now,base={}) {
    const pose=desk.sample(now,base);
    const grip=pixelContact({...base,...pose},'right');
    desk.updateContact(grip,gripLayer);
    return {state:desk.snapshot(),pose,grip};
  }
  return {scene,gripLayer,cues,desk,frame,art,shadow};
}

function linkReach(character,grip) {
  if (character==='pixel') return 0;
  const spec=registration.characters[character];
  const [shoulder,elbow,wrist,contact]=spec.right;
  const mountedShoulder={
    x:768+(shoulder[0]-spec.seat[0]-(character==='aureus'?15:0))*spec.scale,
    y:609+(shoulder[1]-spec.seat[1]+(character==='atlas'?20:0))*spec.scale
  };
  const handScale=spec.scale*(character==='aureus'?.67:1);
  const dx=(wrist[0]-contact[0])*handScale, dy=(wrist[1]-contact[1])*handScale;
  const angle=grip.angle*Math.PI/180;
  const wristX=grip.x+dx*Math.cos(angle)-dy*Math.sin(angle);
  const wristY=grip.y+dx*Math.sin(angle)+dy*Math.cos(angle);
  const distance=(a,b)=>Math.hypot(a[0]-b[0],a[1]-b[1]);
  const scale=spec.scale*(character==='aureus'?.78:1);
  const reach=(distance(shoulder,elbow)+distance(elbow,wrist))*scale;
  return Math.hypot(wristX-mountedShoulder.x,wristY-mountedShoulder.y)-reach;
}

test('registered cast paths acquire behind the opaque edge, keep exact pinch/support and leave no prop at rest',()=>{
  for (const character of cast) for (const kind of props) {
    const {scene,desk,gripLayer,cues,frame,art,shadow}=fixture(kind,character);
    assert.equal(desk.begin(kind,200,{id:'duplicate',character}),false);
    const visited=new Set();
    let previous=null;
    for (let now=0;now<11100;now+=20) {
      const {state,grip}=frame(now);
      visited.add(state.stage);
      const owner=state.owner;
      if (owner==='hand') {
        assert.equal(art.parentNode,gripLayer);
        assert.ok(Math.hypot(grip.x-state.position.x,grip.y-state.position.y)<.01);
      } else assert.equal(art.parentNode,owner==='desk'?scene.deskPropsLayer:scene.storageLayer);
      assert.equal(shadow.parentNode,art.parentNode);
      assert.equal(shadow.nextSibling,art);
      if (owner==='storage' || (owner==='hand' && state.depth==='behind'))
        assert.equal(shadow.attrs.display,'none');
      assert.ok(linkReach(character,grip)<2,character+' path exceeds native reach at '+now);
      if (owner==='storage') {
        assert.equal(state.visible,false);
        assert.ok(state.position.y-19>530);
      }
      if (previous && previous.depth!==state.depth) assert.ok(grip.y+27<530,'whole toy clears the desk at depth transfer');
      if (previous && previous.owner!==owner) {
        assert.ok(Math.hypot(state.position.x-previous.position.x,state.position.y-previous.position.y)<.7,'ownership changes without a jump');
      }
      if (owner==='desk') {
        assert.ok(state.position.x-17>920 && state.position.y+27<595,'entire top & shadow lie in bare-wood corridor');
        if (previous?.owner==='desk') assert.deepEqual(state.position,previous.position);
      }
      previous=state;
    }
    for (const stage of ['storage-reach','grasp','lift',kind==='desk-top'?'play':'inspect','put-away','empty-hand','rest']) assert.ok(visited.has(stage));
    assert.equal(cues.length,kind==='desk-top'?3:2);
    assert.ok(cues.every(cue=>cue.decorative && cue.name===(kind==='desk-top'?'top-contact':'keepsake-contact')));
    assert.equal(new Set(cues.map(cue=>cue.id)).size,cues.length);
    assert.deepEqual(frame(11100).pose,{});
    assert.equal(desk.snapshot(),null);
    assert.equal(scene.storageLayer.children.length+gripLayer.children.length+scene.deskPropsLayer.children.length,0);
  }
});

test('a work interruption from every ownership phase stows before the hand is needed, with no further play or sound',()=>{
  for (const kind of props) for (const start of [240,1100,1680,2280,3100,4100,4500,5750,7000,7500,8150,8760,9460,9920,10600]) {
    const {desk,frame,cues,art,shadow}=fixture(kind);
    const initial=frame(start).state;
    const n=cues.length;
    assert.ok(desk.interrupt(start));
    assert.equal(desk.interrupt(start),false);
    assert.equal(desk.interact(start),false);
    let previous=initial;
    const currentWorkPose={rightShoulder:11,rightElbow:-9,rightWrist:6};
    let lastPose,ended=false;
    for (let elapsed=0;elapsed<=750;elapsed+=2) {
      const {state,pose}=frame(start+elapsed,currentWorkPose);
      if (!state) { ended=true; break; }
      assert.equal(shadow.parentNode,art.parentNode);
      assert.equal(shadow.nextSibling,art);
      for (const key of ['shiftX','lean','recline','gazeX']) assert.equal(key in pose,false);
      assert.ok(state.interrupted && !state.canInteract);
      assert.ok(Math.hypot(state.position.x-previous.position.x,state.position.y-previous.position.y)<5,
        kind+' interrupted hand/prop jump at '+start+'+'+elapsed);
      previous=state;
      lastPose=pose;
    }
    assert.equal(ended,true);
    assert.equal(previous.owner,'storage');
    assert.ok(Math.abs(lastPose.rightShoulder-currentWorkPose.rightShoulder)<.05);
    assert.equal(cues.length,n);
  }
});

test('eligible taps react once, and hard lifecycle cleanup is idempotent in every phase',()=>{
  for (const kind of props) {
    const {desk,frame,art,scene,gripLayer,cues}=fixture(kind);
    frame(1000);
    assert.equal(desk.interact(1000),false);
    assert.ok(frame(6000).state.canInteract);
    assert.ok(desk.interact(6000));
    assert.ok(!cues.some(cue=>cue.id==='occurrence-interact'));
    frame(6000);
    assert.ok(!cues.some(cue=>cue.id==='occurrence-interact'));
    assert.equal(desk.interact(6001),false);
    assert.equal(frame(6200).state.canInteract,false);
    assert.match(art.children[0].attrs.transform,/rotate/);
    assert.equal(cues.filter(cue=>cue.id==='occurrence-interact').length,1);
    desk.cancel(); desk.dispose();
    assert.equal(scene.deskPropsLayer.children.length+scene.storageLayer.children.length+gripLayer.children.length,0);
    assert.deepEqual(desk.sample(6500),{});
    assert.equal(desk.interact(6500),false);
  }
});

test('a rendered support transition emits once even when the rig refreshes more than once in a frame',()=>{
  const {frame,cues}=fixture('desk-top');
  frame(4380); frame(4400); frame(4400);
  assert.deepEqual(cues.map(c=>c.id),['occurrence-pickup','occurrence-placement']);
  frame(9000); frame(9270); frame(9270);
  assert.deepEqual(cues.map(c=>c.id),['occurrence-pickup','occurrence-placement','occurrence-return']);
});

test('interruption before a touch is rendered cancels its pending sound',()=>{
  const {desk,frame,cues}=fixture('desk-keepsake');
  frame(5600);
  assert.ok(desk.interact(5600));
  desk.interrupt(5600);
  frame(5632);
  assert.ok(!cues.some(cue=>cue.id==='occurrence-interact'));
});

test('a carried top tips about its knob, goes upright at support, and gold inspects clear of its chest',()=>{
  for (const character of cast) {
    const {art,frame}=fixture('desk-top',character);
    const {state}=frame(3519);
    assert.equal(state.owner,'hand');
    const tilt=Number(art.children[0].attrs.transform.match(/^rotate\(([-.\d]+)\)$/)[1]);
    if (character==='nexus'||character==='atlas')assert.ok(tilt<=-30);
    if (character==='aureus') {
      assert.ok(tilt>=30);
      assert.ok(state.position.x>900 && state.position.y>490 && state.position.y+27<530);
    }
    frame(4400);
    assert.equal(art.children[0].attrs.transform,'rotate(0 0 27)');
  }
});
