import assert from 'node:assert/strict';
import {readFile, mkdir, writeFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {pathToFileURL} from 'node:url';
import {resolve} from 'node:path';
const {createMusicPerformance}=await import(pathToFileURL(resolve('music-performance.mjs')));
const checksum=async file=>createHash('sha256').update(await readFile(file)).digest('hex');
const source={};
for(const file of ['music-performance.mjs','performance-variations.mjs','worker-groove.mjs','app.js'])source[file]=await checksum(file);
const gaps={'late-arrival':[6,3],'wrong-count':[8,4],solo:[8,4],'bell-investigate':[12,6],'bell-interrupt':[18,8],'bell-join':[30,14],'worker-answer':[8,4]};
const schedule=createMusicPerformance({seed:410551}),previous=new Map(),priorLooks=new Map(),decisions=[],counts={},lookCounts={};
let now=0,elapsed=0,lastFeature=null,lastBell=null,admissions=0,seeks=0,denials=0;
let state=0x70e9bcac;const rnd=()=>{state=Math.imul(state,1664525)+1013904223>>>0;return state/4294967296;};
for(let i=0;i<3600;i++){
 const bpm=[58,70,96,117,128,149,165,180][i%8], genre=i%3?'boy-band':'k-pop', id='occ-'+i;
 const length=14000+Math.floor(rnd()*188000), good=i%9!==5, scope='room'+Math.floor(i/51);
 let previousScore=null;
 for(let m=0;m<length;m+=1800){
   const playing={playing:true,trackId:'song-'+(i%5),deckId:id,beat:m*bpm/60000,position:m/1000,bpm,confidence:good?.91:.62,genre};
   const f=schedule.step(playing,{eligible:true,room:'bright',character:'nexus',scope,now:now+m,elapsedNow:elapsed+m});
   if(!good){assert.equal(f.active,false);continue;}
   if(!f.active)continue;
   if(previousScore){assert.equal(f.variation,previousScore.variation);continue;}
   previousScore=f;const at=elapsed+m,n=++admissions;
   assert.equal(f.policy.ordinal,n);assert.equal(f.synthetic,false);
   const idv=f.variation,look=f.effects.recipe, row={n,at,variation:idv,effects:look,genre,bpm};
   counts[idv]=(counts[idv]||0)+1;lookCounts[look]=(lookCounts[look]||0)+1;
   if(idv!=='plain'){
     assert.ok(bpm>=68&&bpm<=176);
     if(lastFeature){assert.ok(at-lastFeature.at>=240000);assert.ok(n-lastFeature.n>=3);}
     assert.ok(decisions.slice(-7).filter(r=>r.variation!=='plain').length<3);
     const p=previous.get(idv);if(p){assert.ok(at-p.at>=gaps[idv][0]*60000);assert.ok(n-p.n>=gaps[idv][1]);}
     previous.set(idv,row);lastFeature=row;
     if(idv.startsWith('bell-')){
       assert.ok(bpm<=148);
       if(lastBell){assert.ok(at-lastBell.at>=600000);assert.ok(n-lastBell.n>=5);}
       if(idv==='bell-join')assert.ok(n>=7);
       lastBell=row;
     }
   }
   if(look!=='none'){
     const dense=['velvet-mist','neon-tide'].includes(look),p=priorLooks.get(look);
     if(p){assert.ok(at-p.at>=(dense?720000:180000));assert.ok(n-p.n>=(dense?5:2));}
     if(dense){assert.equal(idv,'plain');assert.ok(bpm<=160);assert.ok(!decisions.slice(-4).some(r=>['velvet-mist','neon-tide'].includes(r.effects)));}
     priorLooks.set(look,row);
   }
   decisions.push(row);
   if(i%13===0){schedule.cancel('work-priority');denials++;}
   if(i%29===0){
     const s=schedule.step({...playing,position:-4,beat:-2},{eligible:true,scope,now:now+m,elapsedNow:at});
     assert.equal(s.active,false);seeks++;
   }
 }
 schedule.cancel('deck-boundary');
 now+=length;elapsed+=length+(i%15===0?650000:0);
}
assert.ok(lookCounts.none>admissions*.6&&counts.plain>admissions*.65);
assert.equal(Object.keys(counts).length,8);assert.equal(Object.keys(lookCounts).length,7);
const result={passed:true,kind:'Independent public engine exercise with simulated source samples and divergent elapsed and active-presentation timelines. No native elapsed or rendered acceptance claim.',source,deckOccurrences:3600,admissions,counts,lookCounts,explicitWorkInterruptions:denials,rewinds:seeks,seed:410551,
 rules:'One feature per admission; actual elapsed/performance gaps, family budget and tempo eligibility independently checked for each selected story and look. Visibility gaps advance elapsed time only; 9th-pattern low-confidence decks never perform.',sample:decisions.slice(0,24)};
const out=process.argv[2];assert.ok(out,'Pass an empty output directory; run from visualizer/prototype.');
await mkdir(out,{recursive:true});await writeFile(out+'/independent-policy.json',JSON.stringify(result,null,2)+'\n',{flag:'wx'});
console.log(JSON.stringify({...result,sample:undefined}));
