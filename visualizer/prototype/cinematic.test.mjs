import test from 'node:test';
import assert from 'node:assert/strict';
import registration from './cast-registration.json' with {type:'json'};
import {installCastFingers,installSeatedSupport} from './cinematic-rig.js';
import {installSceneFinishing} from './scene-finishing.js';

class Node {
  constructor(){this.attrs={};this.children=[];}
  setAttribute(key,value){this.attrs[key]=String(value);}
  append(child){this.children.push(child);}
  insertBefore(child,before){
    this.children=this.children.filter(c=>c!==child);
    this.children.splice(this.children.indexOf(before),0,child);
  }
}
globalThis.document={createElementNS:()=>new Node()};
function sprite(parent,key){const node=new Node();node.sprite=key;parent.append(node);return node;}

test('six cast hands retain the exact original at rest, and articulate each registered digit',()=>{
  for(const [character,spec] of Object.entries(registration.characters))for(const side of ['left','right']){
    const curl=new Node(),defs=new Node();
    const update=installCastFingers({character,side,curl,defs,sprite,spec,uid:character});
    const [original,group]=curl.children;
    assert.equal(original.sprite,side+'Fingers');
    assert.equal(group.children.length,character==='atlas'?3:4);
    assert.equal(defs.children.length,group.children.length);
    assert.equal(new Set(defs.children.map(n=>n.attrs.id)).size,defs.children.length);
    for(const mode of ['sheet','pen','capsule']){
      update(mode,.7);
      assert.equal(group.attrs.display,'inline');
      assert.equal(original.attrs.display,'none');
      const folds=group.children.map(n=>n.attrs.transform.match(/scale\(1 ([^)]*)\)/)[1]);
      assert.equal(new Set(folds).size,folds.length);
      assert.ok(folds.every(f=>Number(f)>.65&&Number(f)<1));
      update(mode,0);
      assert.equal(original.attrs.display,'inline');
      assert.equal(group.attrs.display,'none');
    }
  }
});

test('seated brass torso retains registered source art and the other torsos remain single sprites',()=>{
  for(const character of Object.keys(registration.characters)){
    const trunk=new Node(),defs=new Node();
    installSeatedSupport({character,trunk,defs,sprite,uid:character});
    if(character==='aureus'){
      assert.equal(trunk.children[0].attrs['data-cast-part'],'seated-lap');
      assert.equal(trunk.children[0].children.length,3);
      assert.equal(defs.children.length,4);
    } else assert.deepEqual(trunk.children.map(n=>n.sprite),['torso']);
  }
});

test('light follows visible tube travel and shadows stay on the desk under their actual props',()=>{
  const deskPropsLayer=new Node(),propsLayer=new Node(),defs=new Node();
  const props={incoming:new Node(),cap:new Node()};
  deskPropsLayer.append(props.cap);propsLayer.append(props.incoming);
  const {update}=installSceneFinishing({defs,deskPropsLayer,propsLayer,props,id:n=>'test-'+n});
  const [floor]=deskPropsLayer.children;
  const [tube]=propsLayer.children;
  assert.equal(floor.attrs['data-detail'],'desk-contact-shadows');
  assert.equal(tube.attrs['clip-path'],'url(#test-tube-shells)');
  const pose={visible:true,x:796,y:603,scale:1};
  update('cap',pose);assert.equal(floor.children[3].attrs.display,'inline');
  update('cap',{...pose,y:550},'left');assert.equal(floor.children[3].attrs.display,'none');
  update('capsule',{...pose,x:1140,y:455},'right');assert.equal(tube.children[1].attrs.display,'none');
  update('capsule',{...pose,x:1140,y:455});assert.equal(tube.children[1].attrs.display,'inline');
  update('capsule',{visible:false});assert.equal(tube.children[1].attrs.display,'none');
  update('incoming',{...pose,x:150,y:250});assert.equal(tube.children[0].attrs.display,'inline');
  update('incoming',{...pose,x:150,y:250},'left');assert.equal(tube.children[0].attrs.display,'none');
});
