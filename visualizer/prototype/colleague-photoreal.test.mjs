import test from 'node:test';
import assert from 'node:assert/strict';
import {photoMatrix,mountColleaguePart,mountColleagueBone} from './colleague-photoreal.mjs';

test('registration uses local source boundaries and can mirror separately from the rig',()=>{
  const target=[-5,-12,17,31],box=[20,40,5,10];
  const check=(settings,first,last)=>{
    const [a,b,c,d,e,f]=photoMatrix({box,...settings},target);
    const project=(x,y)=>[a*x+c*y+e,b*x+d*y+f].map(Math.round);
    assert.deepEqual(project(20,40),first);
    assert.deepEqual(project(25,50),last);
  };
  check({},[-5,-12],[12,19]);
  check({mirror:true},[12,-12],[-5,19]);
  check({axis:true},[-5,-12],[12,19]);
});

function fixture(){
  const doc={documentElement:{},createElementNS(_ns,tag){
    return {tag,attrs:new Map(),handlers:new Map(),ownerDocument:doc,children:[],
      append(n){this.children.push(n);},setAttribute(k,v){this.attrs.set(k,String(v));},
      removeAttribute(k){this.attrs.delete(k);},addEventListener(name,fn){this.handlers.set(name,fn);}};
  }};
  const root=doc.createElementNS(null,'g'),native=doc.createElementNS(null,'g');
  root.append(native);
  const find=(tag,node)=>node.tag===tag?node:node.children.map(c=>find(tag,c)).find(Boolean);
  return {root,native,find};
}

test('each real photo has its own registration and failing parts preserve native artwork',()=>{
  const {root,native,find}=fixture();
  const head=mountColleaguePart(root,'lark','head',[-31,-161,64,43],native);
  const body=mountColleaguePart(root,'lark','torso',[-23,-125,47,82]);
  const hi=find('image',head.root),bi=find('image',body.root);
  assert.equal(hi.attrs.get('data-photoreal-part'),'head');
  assert.match(hi.attrs.get('href'),/assets\/photoreal-background\/lark\.webp$/);
  assert.equal(bi.attrs.get('data-photoreal-part'),'torso');
  assert.notEqual(hi.attrs.get('clip-path'),bi.attrs.get('clip-path'));
  assert.equal(head.ready(),false);assert.equal(native.attrs.has('visibility'),false);
  hi.handlers.get('error')();
  assert.equal(head.root.attrs.get('data-photoreal-load'),'failed');
  assert.equal(native.attrs.has('visibility'),false);
  bi.handlers.get('load')();
  assert.equal(body.ready(),true);assert.equal(body.root.attrs.get('opacity'),'1');
  assert.equal(native.attrs.has('visibility'),false);
  const good=mountColleaguePart(root,'bell','head',[-40,-140,80,47],native);
  find('image',good.root).handlers.get('load')();
  assert.equal(native.attrs.get('visibility'),'hidden');
});

test('a photographic forearm follows its own solved endpoints',()=>{
  const {root,find}=fixture();
  const update=mountColleagueBone(root,'bell','forearm',10);
  update({x:1,y:2},{x:1,y:32});
  assert.equal(root.children.at(-1).attrs.get('transform'),'translate(1 2) rotate(90) scale(0.3 1)');
  update({x:4,y:5},{x:44,y:5});
  assert.equal(root.children.at(-1).attrs.get('transform'),'translate(4 5) rotate(0) scale(0.4 1)');
  assert.equal(find('image',root).attrs.get('data-photoreal-part'),'forearm');
});
