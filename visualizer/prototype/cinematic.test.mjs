import test from 'node:test';
import assert from 'node:assert/strict';
import registration from './cast-registration.json' with {type:'json'};
import {installCastFingers,installSeatedSupport} from './cinematic-rig.js';
import {installSceneFinishing} from './scene-finishing.js';

class Node {
  constructor(){this.attrs={};this.children=[];}
  setAttribute(key,value){this.attrs[key]=String(value);}
  removeAttribute(key){delete this.attrs[key];}
  append(child){
    child.remove();
    this.children.push(child);
    child.parentNode=this;
  }
  remove(){
    if(!this.parentNode)return;
    this.parentNode.children.splice(this.parentNode.children.indexOf(this),1);
    this.parentNode=null;
  }
  get previousSibling(){return this.parentNode?.children[this.parentNode.children.indexOf(this)-1];}
  before(child){this.parentNode.insertBefore(child,this);}
  insertBefore(child,before){
    child.remove();
    this.children.splice(this.children.indexOf(before),0,child);
    child.parentNode=this;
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
    const brass=character==='aureus';
    const sonnyPen=character==='nexus'&&side==='right';
    const atlasPopper=character==='atlas'&&side==='right';
    // Hinged fingers add two partial plate clips per digit.
    assert.equal(defs.children.length,group.children.length*(brass||sonnyPen||atlasPopper?3:1));
    assert.equal(new Set(defs.children.map(n=>n.attrs.id)).size,defs.children.length);
    for(const mode of ['sheet','pen','capsule']){
      update(mode,.7);
      assert.equal(group.attrs.display,'inline');
      assert.equal(original.attrs.display,'none');
      if(sonnyPen && mode==='pen'){
        for(const digit of group.children){
          assert.equal(digit.children[0].children[0].attrs.display,'none');
          assert.equal(digit.children[1].attrs.display,'inline');
          assert.equal(digit.attrs.transform,undefined);
          assert.match(digit.children[1].children[0].attrs.transform,/rotate\([-.\d]+\) scale\(1 [\d.]+\)/);
        }
        update(mode,0);
        assert.equal(original.attrs.display,'inline');
        assert.equal(group.attrs.display,'none');
        continue;
      }
      const folds=group.children.map(n=>n.attrs.transform.match(/scale\(1 ([^)]*)\)/)[1]);
      assert.equal(new Set(folds).size,folds.length);
      if(brass && mode==='sheet'){
        assert.ok(folds.every(f=>Number(f)>.58&&Number(f)<.75));
        for(const digit of group.children){
          assert.equal(digit.children[1].attrs.display,'inline');
          assert.equal(digit.children[0].children[0].attrs.display,'none');
        }
      } else {
        assert.ok(folds.every(f=>Number(f)>.65&&Number(f)<1));
        if(brass)for(const digit of group.children){
          assert.equal(digit.children[1].attrs.display,'none');
          assert.equal(digit.children[0].children[0].attrs.display,'inline');
        }
      }
      update(mode,0);
      assert.equal(original.attrs.display,'inline');
      assert.equal(group.attrs.display,'none');
    }
    if(brass){
      const descendants=n=>[n,...n.children.flatMap(descendants)];
      const installed=[...descendants(curl),...descendants(defs)];
      const draw=amount=>{
        update('sheet',amount);
        return group.children.map(d=>{
          const m=d.children[1].children[0].attrs.transform;
          const [,hx,hy,angle,length,nx,ny]=m.match(/translate\(([-.\d]+) ([-.\d]+)\) rotate\(([-.\d]+)\) scale\(1 ([-.\d]+)\) translate\(([-.\d]+) ([-.\d]+)\)/).map(Number);
          assert.equal(hx,-nx);assert.equal(hy,-ny);
          return {hx,hy,angle,length};
        });
      };
      const half=draw(.5),closed=draw(1),opening=draw(.5);
      assert.deepEqual(half,opening);
      const inside=side==='left'?closed.at(-1):closed[0];
      const outside=side==='left'?closed[0]:closed.at(-1);
      assert.ok(Math.abs(inside.angle)<70 && Math.abs(outside.angle)>100);
      for(const [i,f] of closed.entries()){
        assert.equal(f.hx,half[i].hx);assert.equal(f.hy,half[i].hy);
        assert.equal(f.angle,2*half[i].angle);
        assert.ok(f.length>.5 && f.length<1);
        assert.ok(Math.abs((1-f.length)-2*(1-half[i].length))<1e-8);
      }
      update('sheet',0);assert.equal(original.attrs.display,'inline');
      update('capsule',1);update('thumbs-up',1);
      assert.ok(group.children.every(d=>d.children[1].attrs.display==='none'));
      const finalNodes=[...descendants(curl),...descendants(defs)];
      assert.equal(installed.length,finalNodes.length);
      assert.ok(installed.every((node,i)=>node===finalNodes[i]));
    }
  }
});

test('every cast right hand closes around the narrow party popper at its own digit hinges',()=>{
  for(const [character,spec] of Object.entries(registration.characters)){
    const curl=new Node(),defs=new Node();
    const update=installCastFingers({character,side:'right',curl,defs,sprite,spec,uid:character+'-popper'});
    const [original,group]=curl.children;
    const bends=amount=>{
      update('popper',amount);
      assert.equal(original.attrs.display,'none');
      return group.children.map(digit=>{
        const [straight,fold]=digit.children;
        assert.equal(straight.children[0].attrs.display,'none');
        assert.equal(fold.attrs.display,'inline');
        const distal=fold.children[0];
        const [,angle,scale]=distal.attrs.transform.match(/rotate\(([-.\d]+)\) scale\(1 ([-.\d]+)\)/).map(Number);
        const [native,cap]=distal.children;
        assert.equal(native.attrs.display,'none','unturned atlas tip is not layered over the wrap');
        assert.equal(cap?.attrs.display,'inline');
        assert.ok(cap.children.some(segment=>segment.attrs['stroke-linecap']==='round'),'inset plate uses a rounded edge');
        const pivot=distal.attrs.transform.match(/^translate\(([-.\d]+) ([-.\d]+)\)/).slice(1).map(Number);
        assert.equal(cap.attrs.transform,'translate('+pivot.join(' ')+')','the squashed pad remains mounted on its native hinge');
        return {angle,scale,pivot};
      });
    };
    const half=bends(.5),full=bends(1);
    for(const [i,f] of full.entries()){
      assert.equal(f.angle,half[i].angle*2);
      assert.deepEqual(f.pivot,half[i].pivot);
      const delta=f.pivot[0]-spec.right[3][0], expectedDirection=Math.sign(delta)||1;
      assert.equal(Math.sign(f.angle),expectedDirection,'the hinge bends toward the actual grip, not the neighboring finger');
      assert.equal(Math.abs(f.angle),62+18*i/(full.length-1));
      const expectedProjection=1-(.28+.16*i/(full.length-1));
      assert.ok(Math.abs(f.scale-expectedProjection)<.00001);
      assert.ok(Math.abs(f.scale-(2*half[i].scale-1))<.00001,'foreshortening eases from the open finger');
    }
    assert.ok(full.some(f=>f.angle<0)&&full.some(f=>f.angle>0),'digits close from both sides of the tube');
    update('capsule',1);
    assert.ok(group.children.every(d=>d.children[1].attrs.display==='none'),'carrier grip does not inherit the popper fold');
    update('open',0);
    assert.equal(original.attrs.display,'inline');
    assert.equal(group.attrs.display,'none');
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
  const deskPropsLayer=new Node(),propsLayer=new Node(),defs=new Node(),storage=new Node();
  const props={incoming:new Node()};
  for(const name of ['paper','note','pen','cap','capsule','stamp']){
    props[name]=new Node();
    deskPropsLayer.append(props[name]);
  }
  propsLayer.append(props.incoming);
  const {update,placeShadow}=installSceneFinishing({defs,deskPropsLayer,propsLayer,props,id:n=>'test-'+n});
  const [floor]=deskPropsLayer.children;
  const [tube]=propsLayer.children;
  assert.equal(floor.attrs['data-detail'],'desk-contact-shadows');
  assert.equal(tube.attrs['clip-path'],'url(#test-tube-shells)');
  const pose={visible:true,x:796,y:603,scale:1};
  const capShadow=props.cap.previousSibling;
  assert.equal(capShadow.attrs['data-prop-shadow'],'cap');
  update('cap',pose);assert.equal(capShadow.attrs.display,'inline');
  update('cap',{...pose,y:550},'left');assert.equal(capShadow.attrs.display,'none');
  const storedShadow=props.capsule.previousSibling;
  storage.append(props.capsule);
  placeShadow('capsule');
  update('capsule',{...pose,x:894,y:606});
  assert.deepEqual(storage.children,[storedShadow,props.capsule]);
  assert.ok(!deskPropsLayer.children.includes(storedShadow));
  update('capsule',{...pose,x:1140,y:455},'right');assert.equal(tube.children[1].attrs.display,'none');
  update('capsule',{...pose,x:1140,y:455});assert.equal(tube.children[1].attrs.display,'inline');
  update('capsule',{visible:false});assert.equal(tube.children[1].attrs.display,'none');
  update('incoming',{...pose,x:150,y:250});assert.equal(tube.children[0].attrs.display,'inline');
  update('incoming',{...pose,x:150,y:250},'left');assert.equal(tube.children[0].attrs.display,'none');
});

test('cast contact shadows follow visible arm depth and clear stale anchors',()=>{
  const deskPropsLayer=new Node(),propsLayer=new Node(),defs=new Node();
  const props={incoming:new Node()};
  for(const name of ['paper','note','pen','cap','capsule','stamp']){
    props[name]=new Node();deskPropsLayer.append(props[name]);
  }
  propsLayer.append(props.incoming);
  const {setCastContact}=installSceneFinishing({defs,deskPropsLayer,propsLayer,props,id:n=>'test-'+n});
  const [body,left,right]=deskPropsLayer.children[0].children[0].children;
  const anchors={seat:{x:768},leftGrip:{x:650,y:610},rightGrip:{x:890,y:606},rightFingertip:{x:900,y:610}};
  setCastContact(anchors,{leftArmDepth:'front',rightArmDepth:'front'});
  assert.deepEqual([body,left,right].map(n=>n.attrs.display),['inline','inline','inline']);
  setCastContact(anchors,{leftArmDepth:'front',rightArmDepth:'behind'});
  assert.deepEqual([body,left,right].map(n=>n.attrs.display),['inline','inline','none']);
  setCastContact(anchors,{armDepth:'behind',rightArmDepth:'front'});
  assert.deepEqual([body,left,right].map(n=>n.attrs.display),['inline','none','inline']);
  setCastContact(anchors,{},true);
  assert.deepEqual([body,left,right].map(n=>n.attrs.display),['none','none','none']);
  setCastContact(anchors,{});
  assert.deepEqual([body,left,right].map(n=>n.attrs.display),['inline','inline','inline']);
  setCastContact({});
  assert.deepEqual([body,left,right].map(n=>n.attrs.display),['none','none','none']);
});
