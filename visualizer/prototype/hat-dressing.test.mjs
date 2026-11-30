import test from 'node:test';
import assert from 'node:assert/strict';
import {pixelContact} from './motion.js';
import {mountDressingClip, planHatDressing} from './hat-dressing.mjs';

const crown = {x:768,y:206.8};
const distance = (a,b) => Math.hypot(a.x-b.x,a.y-b.y);

for (const [label,brim] of [['party',{x:34,y:0}],['cowboy',{x:127,y:3}]]) {
  test(label+' hat seats continuously, releases the tool, and can be reclaimed',()=>{
    const plan=planHatDressing({crown,brim});
    assert.ok(plan);
    let previous, transfer=0, maxGripStep=0, maxHatStep=0, maxLength=0;
    for(let i=0;i<=1500;i++){
      const frame=plan.sample(i/1500);
      const grip=pixelContact(frame.pose,'right');
      const place=frame.placement(grip,crown);
      const materialPoint={x:place.hat.x+brim.x,y:place.hat.y+brim.y};
      assert.deepEqual(place.handle,{x:grip.x,y:grip.y});
      if(frame.headOwned) assert.equal(distance(place.hat,crown),0);
      else assert.ok(distance(place.tip,materialPoint)<1e-8);
      maxLength=Math.max(maxLength,distance(place.tip,place.handle));
      if(previous){
        maxGripStep=Math.max(maxGripStep,distance(grip,previous.grip));
        maxHatStep=Math.max(maxHatStep,distance(place.hat,previous.place.hat));
        if(previous.frame.headOwned!==frame.headOwned){
          transfer++;
          assert.ok(distance(place.tip,materialPoint)<.02);
          assert.ok(frame.closed>.999);
        }
      }
      previous={frame,grip,place};
    }
    assert.equal(transfer,2);
    assert.ok(maxLength<194,'Telescopic stroke '+maxLength);
    assert.ok(maxGripStep<15,'Joint path discontinuity '+maxGripStep);
    assert.ok(maxHatStep<15,'Brim path discontinuity '+maxHatStep);
    const waiting=plan.sample(.52);
    assert.equal(waiting.headOwned,true);
    assert.equal(waiting.clipVisible,false);
    assert.equal(waiting.pose.rightGripAmount,0);
    const moved={x:crown.x+3,y:crown.y+4};
    assert.equal(distance(waiting.placement(pixelContact(waiting.pose,'right'),moved).hat,moved),0);
  });
}

test('invalid or unreachable configurations preserve refusal',()=>{
  assert.throws(()=>planHatDressing({crown:{x:NaN,y:140}}),TypeError);
  assert.equal(planHatDressing({crown:{x:1400,y:80}}),null);
  assert.equal(planHatDressing({crown,brim:{x:-280,y:0}}),null);
});

test('clip uses one mounted handle, telescoping spindle and two pivoted jaws',()=>{
  const doc={createElementNS(_ns,tag){return {tag,ownerDocument:doc,attrs:{},children:[],
    setAttribute(k,v){this.attrs[k]=String(v);},append(node){this.children.push(node);},
    remove(){this.removed=true;}};}};
  const parent=doc.createElementNS('','g'),clip=mountDressingClip(parent);
  const parts=clip.node.children;
  const [shaft,fork]=parts;
  const counts=parts.map(p=>p.children.length);
  clip.set({visible:true,closed:1,handle:{x:120,y:80},tip:{x:150,y:22}});
  assert.equal(clip.node.attrs['data-clamped'],'true');
  assert.equal(fork.attrs.transform,'translate(150 22)');
  assert.equal(shaft.children[0].attrs.x2,String(Math.hypot(39,-56.5)));
  clip.set({visible:true,closed:0,handle:{x:120,y:80},tip:{x:150,y:22}});
  assert.equal(clip.node.attrs['data-clamped'],'false');
  assert.notEqual(fork.children[0].attrs.transform,fork.children[1].attrs.transform);
  assert.deepEqual(parts.map(p=>p.children.length),counts);
  clip.set({visible:false});
  assert.equal(clip.node.attrs.display,'none');
  clip.remove();
  assert.equal(clip.node.removed,true);
});
