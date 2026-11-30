import test from 'node:test';
import assert from 'node:assert/strict';
import {mountBoss} from './office-boss.mjs';
test('Bell rolls from actual travel, points, reprimands, wears an optional hat and leaves no actor',()=>{
  const doc={createElementNS(_ns,tag){return {tag,ownerDocument:doc,attrs:{},children:[],
    setAttribute(k,v){this.attrs[k]=String(v);},append(n){this.children.push(n);n.parentNode=this;},
    remove(){this.parentNode.children=this.parentNode.children.filter(n=>n!==this);}};}};
  const root=doc.createElementNS('','g'),all=n=>[n,...n.children.flatMap(all)];
  for(const country of [false,true]){
    const bell=mountBoss(root,{country}),cast=all(bell.node);
    assert.equal(cast.filter(n=>n.attrs['data-cowboy-hat']==='bell').length,country?1:0);
    const wheel=cast.find(n=>n.attrs['data-boss-wheel']),palm=cast.find(n=>n.attrs['data-boss-grip']);
    const profile=cast.find(n=>n.attrs['data-boss-profile']);
    const ring=cast.find(n=>n.attrs['data-boss-speaker']),initial=[wheel.attrs.transform,palm.attrs.transform,ring.attrs.transform];
    bell.set({x:1084,y:535,scale:.75,travel:-36,point:1,reprimand:1});
    assert.equal(bell.node.attrs.transform,'translate(1084 535) scale(0.75)');
    assert.equal(bell.node.attrs['data-boss-reprimanding'],'true');
    for(const [i,n] of [wheel,palm,ring].entries())assert.notEqual(n.attrs.transform,initial[i]);
    assert.equal(bell.node.attrs['data-boss-facing'],'left');
    assert.equal(profile.attrs.transform,'scale(1 1)');
    bell.set({x:1084,y:535,scale:.75,travel:-36,turn:.5});
    assert.match(profile.attrs.transform,/scale\(-0\.14 1\)/,'a side-on turn never detaches from the floor');
    bell.set({x:1120,y:535,scale:.75,travel:36,turn:1});
    assert.equal(bell.node.attrs['data-boss-facing'],'right');
    assert.equal(profile.attrs.transform,'scale(-1 1)');
    assert.match(wheel.attrs.transform,/rotate\(-/,'reflection compensates rolling direction');
    assert.equal(cast.length,all(bell.node).length);
    bell.remove();assert.equal(root.children.length,0);
  }
});
