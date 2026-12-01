import assert from 'node:assert/strict';
import {copierFrame,copierSheet,COPIER_INCIDENT,COPIER_AISLE_FLOOR,COPIER_PLINTH_Y} from '../copier-incident.mjs';
assert.deepEqual(COPIER_INCIDENT.variants,['overrun']);
assert(Math.abs(COPIER_PLINTH_Y-COPIER_AISLE_FLOOR)<.001&&COPIER_AISLE_FLOOR>530,'The plinth and feet share the actual floor hidden beneath the foreground desk lip');
assert.equal(copierFrame(-1),null);assert.equal(copierFrame(1),null);
assert.equal(copierFrame(NaN),null);
for (const t of [0,.12,.235,.275,.39,.44,.75,.99])assert.equal(copierFrame(t).turn,0, 'No chair turns for routine copy activity');
assert.equal(copierFrame(.54).turn,1);
assert.equal(copierFrame(.278).contact,1);assert.equal(copierFrame(.39).grab,1);
assert(copierFrame(.542).flinch>.9&&copierFrame(.542).shield>.95);
assert(copierFrame(.998).x<-109);assert(copierFrame(0).x===-110);
assert.equal(copierSheet(16,.6),null);assert.equal(copierSheet(0,.445),null);
assert(copierSheet(0,.44800001).halfWidth<.001);
assert.equal(copierSheet(0,.52).grounded,false);
assert(copierSheet(0,.82).grounded&&copierSheet(15,.82).grounded);
const landed=Array.from({length:16},(_,i)=>copierSheet(i,.86));
assert(new Set(landed.map(p=>Math.round(p.x))).size>10);
assert(landed.some(p=>p.x<470)&&landed.some(p=>p.x>630));
assert(landed.every(p=>p.y>=COPIER_AISLE_FLOOR&&p.grounded),'No pages settle on the cabinet face');
for(let n=0;n<1000;n++){
 const t=n/1000,f=copierFrame(t);assert(Number.isFinite(f.x+f.head+f.lean+f.turn));
 for(let i=0;i<16;i++){const p=copierSheet(i,t);if(p)assert(Number.isFinite(p.x+p.y+p.angle+p.curl+p.thickness)&&p.opacity>=0&&p.opacity<=1);}
}
console.log('Copier phases, reach, flinch, swivel, staggered paper feeds and floor landings passed.');
