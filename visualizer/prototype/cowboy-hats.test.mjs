import test from 'node:test';
import assert from 'node:assert/strict';
import {COWBOY_HAT_DESIGNS,cowboyHatSpec,colleagueHatFrame,mountCowboyHat} from './cowboy-hats.mjs';
import {mountColleague} from './background-colleagues.mjs';

function svgDocument(){
  const doc={createElementNS(_ns,name){return {name,ownerDocument:doc,attrs:{},children:[],parentNode:null,
    append(child){child.remove();this.children.push(child);child.parentNode=this;},
    remove(){if(this.parentNode)this.parentNode.children=this.parentNode.children.filter(n=>n!==this);this.parentNode=null;},
    setAttribute(k,v){this.attrs[k]=String(v);}};}};
  return doc;
}
const all=n=>[n,...n.children.flatMap(all)];
test('seven identities and optional Bell each have original crowned art and real brim grips',()=>{
  const doc=svgDocument(),stage=doc.createElementNS('','g'),ids=new Set(),brims=new Map(),crowns=new Map();
  assert.deepEqual(COWBOY_HAT_DESIGNS,['pixel','nexus','atlas','aureus','lark','spool','pip']);
  for(const name of [...COWBOY_HAT_DESIGNS,'bell','spool']){
    const spec=cowboyHatSpec(name),hat=mountCowboyHat(stage,name);
    assert.ok(Object.isFrozen(spec.grips.right));
    assert.ok(spec.grips.left.x<0&&spec.grips.right.x>0);
    hat.set({x:1,y:2,angle:11});assert.equal(hat.node.attrs.transform,'translate(1 2) rotate(11) scale(1 1)');
    const painted=all(hat.node);
    brims.set(name,painted.find(n=>n.attrs['data-hat-surface']==='brim').attrs.d);
    crowns.set(name,painted.find(n=>n.attrs['data-hat-surface']==='crown').attrs.d);
    for(const n of all(hat.node))if(n.attrs.id){assert.ok(!ids.has(n.attrs.id));ids.add(n.attrs.id);}
    hat.remove();assert.equal(stage.children.length,0);
  }
  assert.equal(new Set(brims.values()).size,8);assert.equal(new Set(crowns.values()).size,8);
  assert.throws(()=>cowboyHatSpec('unknown'),RangeError);
});

const rigs={
  lark:{shoulder:[20,-94],hip:47,neck:-111,crown:{x:4,y:-159}},
  spool:{shoulder:[29,-80],hip:35,neck:-98,crown:{x:-2,y:-134}},
  pip:{shoulder:[23,-83],hip:34,neck:-98,crown:{x:-1,y:-144}}
};
const distance=(a,b)=>Math.hypot(a.x-b.x,a.y-b.y);
function rot(p,angle){const a=angle*Math.PI/180;return{x:p.x*Math.cos(a)-p.y*Math.sin(a),y:p.x*Math.sin(a)+p.y*Math.cos(a)};}
for(const [design,s] of Object.entries(rigs))test(design+' keeps both finite arms within their 60-unit links and both transfers registered',()=>{
  for(const side of ['left','right']){
    const sign=side==='left'?-1:1,brim=cowboyHatSpec(design).grips[side];
    const shoulder={x:s.shoulder[0]*sign,y:s.shoulder[1]},rest={x:sign*(s.shoulder[0]+7),y:s.shoulder[1]+39};
    let previous,ownerChanges=0;
    for(let i=0;i<=1500;i++){
      const f=colleagueHatFrame({...s,design,side,progress:i/1500,rest,baseTilt:4});
      const wrist={x:f.grip.x-3*sign,y:f.grip.y-1};
      assert.ok(distance(shoulder,wrist)<60,design+' '+side+' reach '+distance(shoulder,wrist));
      let material;
      if(f.owner==='head'){
        const q=rot({x:s.crown.x+brim.x,y:s.crown.y+brim.y-s.neck},f.tilt);
        material={x:q.x,y:q.y+s.neck};
      }else{
        const q=rot({x:brim.x*f.place.scaleX,y:brim.y},f.place.angle);
        material={x:f.place.x+q.x+(f.owner===side?f.grip.x:0),y:f.place.y+q.y+(f.owner===side?f.grip.y:0)};
      }
      if(f.owner===side)assert.ok(distance(f.grip,material)<1e-8);
      if(previous&&previous.owner!==f.owner){ownerChanges++;assert.ok(distance(material,previous.material)<.015);}
      previous={owner:f.owner,material};
    }
    assert.equal(ownerChanges,2);
  }
});

test('duplicate Spools respect original cup/pole hands, transfer to independent heads, reverse and tear down',()=>{
  const previous=globalThis.document,doc=svgDocument();globalThis.document=doc;
  try{
    const stage=doc.createElementNS('','g'),a=mountColleague(stage,'spool'),b=mountColleague(stage,'spool',{service:true});
    const update=(actor,time,wanted,freeHands=['left','right'])=>actor.countryHat({time,wanted,freeHands});
    a.arm('right',{x:33,y:-57},'cup');a.arm('left',{x:-35,y:-90},'grip');
    assert.equal(update(a,0,true).state,'stowed');
    a.arm('left');
    assert.equal(update(a,1,true).side,'left');
    assert.equal(update(b,1,true).side,'right');
    for(let time=17;time<=1953;time+=16){update(a,time,true);update(b,time,true);}
    const ha=all(a.g).find(n=>n.attrs['data-cowboy-hat']),hb=all(b.g).find(n=>n.attrs['data-cowboy-hat']);
    assert.equal(ha.parentNode,a.head);assert.equal(hb.parentNode,b.head);assert.notEqual(ha,hb);
    assert.equal(update(a,2100,false,[]).state,'worn');
    update(a,2200,false,['left']);for(let t=2216;t<=4200;t+=16)update(a,t,false,['left']);
    assert.equal(ha.parentNode,null);assert.equal(hb.parentNode,b.head);
    assert.equal(all(a.g).find(n=>n.attrs['data-colleague-grip']==='right').attrs['data-grip-mode'],'cup');
    b.clearCountryHat();assert.equal(hb.parentNode,null);
  }finally{if(previous===undefined)delete globalThis.document;else globalThis.document=previous;}
});

test('admission forecast defers a new don or doff while an available claimed hand finishes its pass',()=>{
  const before=globalThis.document,doc=svgDocument();globalThis.document=doc;
  try{
    const actor=mountColleague(doc.createElementNS('','g'),'pip');
    const at=(time,wanted,canStart)=>actor.countryHat({time,wanted,canStart,freeHands:['right']});
    assert.equal(at(0,true,false).state,'stowed');
    assert.equal(at(1000,true,true).state,'donning');
    assert.equal(at(1700,true,false).owner,'right');
    assert.equal(at(3000,true,false).state,'worn');
    assert.equal(at(4000,false,false).state,'worn');
    assert.equal(at(4100,false,true).state,'removing');
    assert.equal(at(5000,false,false).state,'removing');
    assert.equal(at(6100,false,false).state,'stowed');
  }finally{if(before===undefined)delete globalThis.document;else globalThis.document=before;}
});
