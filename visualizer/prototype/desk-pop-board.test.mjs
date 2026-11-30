import test from 'node:test';
import assert from 'node:assert/strict';
import {createDeskPopBoard} from './desk-pop-board.mjs';

function fixture(){
  const doc={createElementNS(_ns,tag){return {tag,ownerDocument:doc,attrs:{},children:[],
    setAttribute(k,v){this.attrs[k]=String(v);},append(child){child.parentNode=this;this.children.push(child);},
    remove(){this.parentNode.children=this.parentNode.children.filter(n=>n!==this);}};}};
  const parent=doc.createElementNS('','svg');
  return {parent,board:createDeskPopBoard({parent})};
}
const nodes=n=>[n,...n.children.flatMap(nodes)];
const has=(n,key)=>Object.hasOwn(n.attrs,key);

test('one witnessed count pulls a linked case into each room, holds ten seconds and withdraws',()=>{
  for(const room of ['bright','study','observatory','conservatory']){
    const {parent,board}=fixture();
    assert.equal(parent.children.length,0);assert.equal(board.snapshot().phase,'absent');
    for(const bad of [{id:'',count:3,time:0},{id:'a',count:0,time:0},{id:'a',count:1.5,time:0},{id:'a',count:1,time:Infinity},{id:'a',count:1,time:0,room:'unknown'}]){
      assert.equal(board.record(bad),false);
    }
    assert.equal(board.record({id:'shot-1',count:9,time:100,room}),true);
    const first=board.snapshot(),all=nodes(parent);
    assert.equal(first.phase,'descending');assert.equal(first.visible,false);
    assert.equal(first.started,100);assert.equal(first.holdUntil,10900);
    assert.equal(all.filter(n=>has(n,'data-desk-pop-board')).length,1);
    assert.deepEqual(all.filter(n=>has(n,'data-board-chain-end')).map(n=>n.attrs['data-board-chain-end']),['left','right']);
    assert.deepEqual(all.filter(n=>has(n,'data-board-lug')).map(n=>n.attrs['data-board-lug']),['left','right']);
    assert.equal(all.find(n=>has(n,'data-board-count')).textContent,'9');
    assert.equal(all.filter(n=>has(n,'data-board-digit')).length,4);
    const partial=board.sample(500),landed=board.sample(900);
    assert.ok(first.position.y<partial.position.y&&partial.position.y<landed.position.y);
    assert.equal(landed.phase,'holding');assert.equal(landed.visible,true);
    for(const side of ['left','right']){
      const {roof,lug}=landed.anchors[side];
      assert.equal(roof.x,lug.x);assert.ok(roof.y<lug.y);assert.equal(lug.y,landed.position.y-5);
    }
    assert.equal(board.sample(10899).position.y,landed.position.y);
    assert.equal(board.sample(10900).phase,'retracting');
    const up=board.sample(11280);assert.ok(up.position.y<landed.position.y);
    assert.equal(nodes(parent).length,all.length);
    assert.equal(board.sample(11660).phase,'absent');assert.equal(parent.children.length,0);
    assert.equal(board.record({id:'shot-1',count:9,time:12000,room}),false);
  }
});

test('new shots update one face, retain the descent and reverse retraction without a position jump',()=>{
  const {parent,board}=fixture(),shot=(n,t)=>board.record({id:'shot-'+n,count:n,time:t,room:'study'});
  shot(1,0);const root=parent.children[0],total=nodes(parent).length;
  board.sample(400);assert.equal(shot(2,400),true);assert.equal(board.snapshot().started,0);
  assert.equal(board.snapshot().holdUntil,10800);assert.equal(board.sample(800).phase,'holding');
  assert.equal(shot(3,9000),true);assert.equal(board.snapshot().holdUntil,19000);
  assert.equal(shot(3,11000),false);assert.equal(shot(2,12000),false);
  const partiallyUp=board.sample(19320).position.y;
  assert.equal(shot(4,19320),true);assert.equal(board.snapshot().position.y,partiallyUp);
  assert.equal(board.snapshot().phase,'descending');assert.ok(board.sample(19520).position.y>partiallyUp);
  const full=board.sample(20500);assert.equal(full.phase,'holding');assert.equal(full.count,4);
  assert.equal(parent.children[0],root);assert.equal(nodes(parent).length,total);
  assert.equal(board.record({id:'many',count:10037,time:20600,room:'study'}),true);
  assert.equal(nodes(parent).find(n=>has(n,'data-board-count')).textContent,'9999+');
  assert.equal(root.attrs['aria-label'],'Desk pops, 10037');
  board.cancel();assert.equal(parent.children.length,0);assert.equal(board.snapshot().visible,false);
  assert.equal(board.record({id:'many',count:10037,time:20601,room:'study'}),false);
  assert.equal(board.record({id:'new-scope',count:1,time:20,room:'bright'}),true);
  board.dispose();assert.equal(parent.children.length,0);assert.equal(shot(2,40),false);
});
