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
    assert.ok(cast.some(n=>n.attrs['data-boss-helmet']==='ivory-shell'));
    assert.ok(cast.some(n=>n.attrs['data-boss-eye-housing']==='double-optic'));
    assert.ok(cast.some(n=>n.attrs['data-boss-tie']==='brass'));
    assert.deepEqual(cast.filter(n=>n.attrs['data-boss-vest-band']).map(n=>n.attrs['data-boss-vest-band']),['rolling-base','jacket']);
    const ring=cast.find(n=>n.attrs['data-boss-speaker']),initial=[wheel.attrs.transform,palm.attrs.transform,ring.attrs.transform];
    bell.set({x:1084,y:535,scale:.75,travel:-36,point:1,reprimand:1});
    assert.equal(bell.node.attrs.transform,'translate(1084 535) scale(0.75)');
    assert.equal(bell.node.attrs['data-boss-reprimanding'],'true');
    assert.equal(palm.attrs.transform,'translate(-58 -86) rotate(-6)','art preserves the exact pointing contact');
    for(const [i,n] of [wheel,palm,ring].entries())assert.notEqual(n.attrs.transform,initial[i]);
    assert.equal(bell.node.attrs['data-boss-facing'],'left');
    assert.equal(profile.attrs.transform,'scale(1 1)');
    bell.set({x:1084,y:535,scale:.75,travel:-36,turn:.5});
    assert.match(profile.attrs.transform,/scale\(-0\.14 1\)/,'a side-on turn never detaches from the floor');
    bell.set({x:1120,y:535,scale:.75,travel:36,turn:1});
    assert.equal(bell.node.attrs['data-boss-facing'],'right');
    assert.equal(profile.attrs.transform,'scale(-1 1)');
    assert.match(wheel.attrs.transform,/rotate\(-/,'reflection compensates rolling direction');
    const tireTread=cast.filter(n=>n.attrs['stroke-dasharray']==='2 2.8');
    assert.equal(tireTread.length,2);
    assert.ok(tireTread.every(n=>n.attrs['stroke-dashoffset']==='48'),'tread follows the same mirrored distance as the wheels');
    assert.equal(cast.length,all(bell.node).length);
    bell.remove();assert.equal(root.children.length,0);
  }
  const first=mountBoss(root),second=mountBoss(root);
  const ids=all(root).filter(n=>n.attrs.id).map(n=>n.attrs.id);
  assert.equal(new Set(ids).size,ids.length,'simultaneous Bell instances never share paint IDs');
  for(const bell of [first,second]){
    const local=new Set(all(bell.node).filter(n=>n.attrs.id).map(n=>n.attrs.id));
    for(const n of all(bell.node))for(const val of Object.values(n.attrs)){
      const ref=/^url\(#([^)]+)\)$/.exec(val);
      if(ref)assert.ok(local.has(ref[1]),'paint resolves inside its owning Bell');
    }
  }
  first.remove();second.remove();assert.equal(root.children.length,0);
});
