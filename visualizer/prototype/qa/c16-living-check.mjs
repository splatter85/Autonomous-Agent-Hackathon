// Exercise living-workshop controls, truthful intake and real scene nodes.
import assert from 'node:assert/strict';
import {bootTestApplication, renderedTransform} from './application-test-fixture.mjs';

const {app,stage,controls,control,click,tick} = await bootTestApplication({clock:true});
const select = (attribute, value) => controls.find(el => el.dataset[attribute] === value).dispatchEvent(new Event('click'));
const find = selector => stage.querySelector(selector);
const nodes = selector => stage.querySelectorAll(selector);
const pending = () => find('[data-prop="pending-stack"]').children.filter(el=>el.getAttribute('display')==='inline').length;
const clipboard = control('observation-json');
const prop = kind => find('[data-celebration="'+kind+'"]');

async function advance(ms) {
  for (let remaining=ms; remaining>0; remaining-=50) await tick(Math.min(50,remaining));
}
async function until(satisfied) {
  for (let i=0;i<3000;i++) {
    if (satisfied()) return;
    await tick(50);
  }
  assert.fail('Timed out during '+app.getMotion().phase);
}
function preview(kind) {
  control('life-kind').value = kind;
  click('preview-life');
}
function reduced(value) {
  control('reduced-motion').checked=value;
  control('reduced-motion').dispatchEvent(new Event('change'));
}
async function newDemo() {
  click('reset-preview');
  control('office-life').checked=true;
  control('idle-motion').checked=false;
  reduced(false);
  await tick();
}
function workFacts() { return app.getState(); }

await newDemo();
control('outcome').value='local';
control('long-work').checked=true;
click('play-cycle');
await until(()=>!control('demo-intake').disabled);
const activeItem=workFacts().activeItem;
assert.ok(activeItem);
for(let count=1;count<=5;count++){
  click('demo-intake');
  await until(()=>!control('demo-intake').disabled);
  assert.equal(workFacts().activeItem,activeItem);
  assert.equal(workFacts().queued.length,count);
  assert.equal(workFacts().received.length,count+1);
  assert.equal(workFacts().completed.length,0);
  assert.equal(pending(),count);
}
click('stop-cycle');
assert.equal(pending(),5,'Stop changed independently accepted pending work');
console.log('Five authored arrivals increased pending while one active Worker retained its identity.');

const scope={source:'authored-living-smoke',run:'run',worker:'worker',queue:'review'};
const queueId='worker-pending';
const observation=(seq,type,fields)=>({kind:'event',seq,type,...fields});
const order=index=>({submission:'order-'+index,item:'job-'+index,revision:1});
const queue=(seq,type,index,revision)=>observation(seq,'queue.'+type,{queueKind:'worker',queueId,...order(index),
  ...(revision===undefined?{}:{revision})});
const packets=[{kind:'snapshot',seq:0,facts:{received:['active'],activity:{phase:'working',item:'active'},
  workerQueue:{queueId,pending:[]}}}];
for(let index=1;index<=5;index++)packets.push(queue(index,'enter',index));
packets.push(queue(6,'enter',2,2),queue(7,'enter',1),queue(8,'claim',1));
function importPackets(version, data){
  clipboard.value=JSON.stringify({version,scope,packets:data});
  click('load-observations');
}
const epochBeforeImport=app.sound.snapshot().epoch;
importPackets(2,packets.slice(0,8));
assert.equal(pending(),5);
assert.equal(app.getObservation().workload.pending,5);
assert.equal(app.getObservation().pending.find(order=>order.item==='job-2').revision,2);
assert.equal(app.getObservation().activeItem,'active');
importPackets(2,packets);
assert.equal(pending(),4);
assert.equal(app.getObservation().activeItem,'active','Queue claim fabricated activity');
assert.equal(app.getObservation().received,1,'Queue claim incremented the accepted-work counter');
await advance(50);
assert.ok(!app.sound.trace().some(row=>row.epoch>epochBeforeImport),'A hydrated queue generated a workshop cue');
const initial=packets[0];
const overflow={...initial,facts:{...initial.facts,workerQueue:{queueId,pending:Array.from({length:11},(_,i)=>order(i))}}};
importPackets(2,[overflow]);
assert.equal(pending(),8);
assert.equal(app.getObservation().workload.pending,11);
assert.match(control('count-summary').textContent,/Pending 11/);
importPackets(2,[overflow,{kind:'disconnect'}]);
assert.equal(pending(),8);
assert.match(control('count-summary').textContent,/Pending 11 \(last known\)/);
importPackets(1,[{...initial,facts:{received:['active'],activity:{phase:'working',item:'active'}}}]);
assert.equal(pending(),0);
assert.equal(app.getObservation().workload.pending,null);
assert.match(control('count-summary').textContent,/Pending — \(unknown\)/);
console.log('v2 admission, duplicate/revision, specific claim, unknown v1 and stale/overflow pile passed.');

await newDemo();
const initialFacts=workFacts();
preview('hat');
await advance(1550);
const heldHat=prop('hat');
assert.ok(heldHat,'Hat was not rendered during supported reach');
assert.equal(heldHat.getAttribute('data-hand-owned'),'right');
assert.equal(heldHat.parentNode.dataset.gripLayer,'right');
const low = renderedTransform(heldHat);
const right = app.getAnchors().rightGrip;
const brim = low.transformPoint({x:34,y:0});
assert.ok(Math.hypot(brim.x-right.x,brim.y-right.y) < .0001,'Held brim missed the composed right grip');
function ancestor(el, predicate) {
  for (let current=el.parentNode; current; current=current.parentNode) if (predicate(current)) return current;
}
assert.ok(ancestor(heldHat,el=>el.dataset.layer==='robot-body'),'Low hat appeared in front of the desk mask');
await advance(1800);
const raised = prop('hat');
assert.ok(raised);
assert.ok(renderedTransform(raised).f < low.f - 90,'Hat did not rise from under the desk');
console.log('Hat contact/layer at low grip and raised '+raised.getAttribute('data-hand-owned')+' mount passed.');
await advance(5600);
assert.equal(prop('hat'),undefined,'Hat remained after stow');
assert.deepEqual(workFacts(),initialFacts);
console.log('Hat hands-off teardown and unchanged operational facts passed.');

await newDemo();
select('character','atlas');
await until(()=>app.getMotion().character==='atlas');
preview('hat');
await advance(2900);
let hatPrevious = renderedTransform(prop('hat')), owner = prop('hat').getAttribute('data-hand-owned');
const handoffs = [];
for(let i=0;i<64;i++){
  await tick(50);
  const item = prop('hat'), matrix = renderedTransform(item), next = item.getAttribute('data-hand-owned');
  if(next!==owner){
    const shift = Math.hypot(matrix.e-hatPrevious.e,matrix.f-hatPrevious.f);
    assert.ok(shift<4,'Atlas hat moved '+shift+' px at its '+owner+' to '+next+' transfer');
    handoffs.push([next,shift]);
  }
  hatPrevious=matrix;owner=next;
}
assert.deepEqual(handoffs.map(([next])=>next),['head','right']);
console.log('Atlas hat hand-to-crown/crown-to-hand planar shifts',handoffs.map(([,shift])=>shift.toFixed(3)).join('/'),'px.');
select('character','pixel');
await until(()=>app.getMotion().character==='pixel');

for(const [kind,ms] of [['popper',1700],['blower',1700],['fireworks',1800],['desk-pop',2000],['passer',2000],['coffee',12000]]){
  await newDemo();
  const facts=workFacts(),before=app.getLife().deskPops;
  preview(kind);
  await advance(ms);
  if(['passer','coffee'].includes(kind))assert.ok(nodes('[data-office-extra]').length);
  else assert.ok(prop(kind),kind+' was not rendered');
  reduced(true);
  await tick();
  assert.equal(nodes('[data-celebration]').length,0,kind+' did not clean foreground after hot reduced motion');
  assert.equal(nodes('[data-office-extra]').length,0,kind+' did not clean rear after hot reduced motion');
  assert.equal(app.getLife().foreground,null);
  assert.equal(app.getLife().background,null);
  assert.deepEqual(workFacts(),facts,'Decoration changed work facts');
  assert.equal(app.getLife().deskPops,before+Number(kind==='desk-pop'));
}

await newDemo();
preview('thumbs');
await advance(1250);
assert.equal(app.getSensory().renderedPose.rightGrip,'thumbs-up');
assert.ok(find('[data-grip="thumbs-up"]'),'Thumbs-up pose did not reach the rendered grip');
assert.equal(find('[data-vector-thumb="true"]').getAttribute('display'),'inline','Pixel did not extend the registered visual thumb');
assert.ok(find('[data-expression="delighted"]'),'Delighted face was not rendered');
await advance(1600);
assert.equal(find('[data-grip="thumbs-up"]'),undefined);
assert.deepEqual(workFacts(),initialFacts);

await newDemo();
preview('coffee');
await advance(900);
const walking = find('[data-office-extra="walking"]');
assert.ok(walking);
const feet = () => walking.children.slice(1,3).map(leg=>[leg.getAttribute('transform'),leg.getAttribute('d')]);
const earlyFeet = feet();
await advance(350);
assert.notDeepEqual(feet(),earlyFeet,'Walking extra was translated without moving either leg');
await advance(6500);
const settledFeet = feet();
await advance(350);
assert.deepEqual(feet(),settledFeet,'Coffee extra kept cycling its gait while standing');
console.log('Rendered thumbs-up, delighted face, and coffee extra stride/stand passed.');

for(const ms of [2100,6500,10500,20000,31000,36500,41500]){
  await newDemo();
  preview('birthday');
  await advance(ms);
  assert.equal(app.getLife().background,'birthday');
  assert.equal(nodes('[data-office-extra]').length,4);
  assert.equal(nodes('[data-office-prop="cake"]').length,1);
  assert.equal(nodes('[data-office-prop="birthday-banner"]').length,1);
  assert.equal(find('[data-office-prop="cake"]').getAttribute('display')==='inline',ms>2520&&ms<40740);
  assert.equal(find('[data-office-prop="birthday-banner"]').getAttribute('display')==='inline',ms>7560&&ms<34860);
  select('room',app.getMotion().room==='bright'?'study':'bright');
  await until(()=>app.getLife().background===null);
  assert.equal(nodes('[data-office-extra]').length,0);
  assert.equal(nodes('[data-office-prop="cake"]').length,0);
  assert.equal(nodes('[data-office-prop="birthday-banner"]').length,0);
}
await newDemo();
preview('birthday');
await advance(42100);
assert.equal(app.getLife().background,null);
assert.equal(nodes('[data-office-extra]').length,0);
assert.equal(nodes('[data-office-prop="cake"]').length,0);
console.log('Birthday entrance, setup, dwell, teardown and complete playback remove all scene nodes.');

await newDemo();
await advance(44900);
assert.equal(nodes('[data-office-extra]').length,0,'Office life started before its sparse spacing');
document.hidden=true;
document.dispatchEvent(new Event('visibilitychange'));
await advance(15000);
document.hidden=false;
document.dispatchEvent(new Event('visibilitychange'));
await advance(1000);
assert.equal(nodes('[data-office-extra]').length,0,'Visibility restore caught up hidden office vignettes');

await newDemo();
preview('birthday');
await advance(11000);
assert.ok(find('[data-office-prop="cake"]'));
control('outcome').value='local';
control('long-work').checked=false;
click('play-cycle');
assert.equal(nodes('[data-office-prop]').length,0,'Starting work left party props behind');
await until(()=>!control('demo-intake').disabled);
preview('popper');
assert.match(control('life-preview-status').textContent,/Finish or reset/);
click('stop-cycle');
await advance(250);
assert.equal(nodes('[data-celebration]').length,0,'Stop left a queued decorative prop');
assert.equal(nodes('[data-office-extra]').length,0,'Stop left a queued office extra');

await newDemo();
select('character','aureus');
await until(()=>app.getMotion().character==='aureus');
preview('popper');
await advance(1800);
assert.ok(prop('popper'));
assert.notEqual(app.getSensory().renderedPose.expression,'delighted');
select('character','pixel');
await until(()=>app.getMotion().character==='pixel');
assert.equal(prop('popper'),undefined);
preview('popper');
await advance(1800);
assert.equal(app.getSensory().renderedPose.expression,'delighted');
assert.ok(prop('popper'));
app.dispose();
assert.equal(prop('popper'),undefined,'Disposed prop survived in the rig grip layer');
assert.equal(nodes('[data-life-layer]').length,0);
console.log('Aureus cosmetic expression clamp, cast switch, and disposal of a reparented prop passed.');
