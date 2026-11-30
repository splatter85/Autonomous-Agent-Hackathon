import assert from 'node:assert/strict';
import {mkdir,writeFile,readdir,readFile} from 'node:fs/promises';
import {execFileSync,spawnSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import path from 'node:path';
import os from 'node:os';
import {fileURLToPath} from 'node:url';
import {setup} from '../polish-a-review-browser.mjs';
import {inventory,makeCases,COMPANIONS} from './catalog.mjs';
import {captureCase,recordCase} from './capture.mjs';
const digest=b=>createHash('sha256').update(b).digest('hex');
async function companions(out,{session,music,sourceOnly}){
 const results=[];
 await mkdir(out,{recursive:true});
 if(session){
  const {runSessionAudit}=await import('../polish-h-session-review.mjs');
  const directory=path.join(out,'ordinary');
  const r=await runSessionAudit(directory,{native:false,sourceOnly});
  results.push({id:'ordinary',directory,completed:r.completed,cases:r.cases,
   limitation:'Authored fixture captures do not establish the producer-only waiting glance or AV16 live-source qualification.'});
 }
 if(music){
  for(const [id,driver,flags]of [
   ['music-workload','polish-h-entertainment-workload.mjs',[]],
   ['music-cast','polish-h-entertainment-workload.mjs',['--cast-render']],
   ['country','polish-g-wardrobe-review.mjs',[]]]){
   const directory=path.join(out,id);
   const result=spawnSync(process.execPath,[fileURLToPath(new URL('../'+driver,import.meta.url)),directory,...flags],
    {encoding:'utf8',timeout:300000,maxBuffer:4*1024*1024});
   await writeFile(path.join(out,id+'.log'),(result.stdout??'')+(result.stderr??''));
   if(result.status!==0)throw Error(id+' companion failed; inspect '+id+'.log');
   results.push({id,directory,completed:true});
  }
  results.push({id:'audio-scope',completed:null,limitation:'Music companions cover actual deck workload changes/fade, reactive cast motion and Country on/off. SFX audition, subjective listening, and beat-aligned EQ/echo need their separate existing audio checks.'});
 }
 return results;
}
export async function runAudit(argv){
 const outArg=argv.find(x=>!x.startsWith('--'));
 if(!outArg)throw Error('Usage: node qa/visual-audit.mjs OUTPUT --full | --event=ID,... | --category=work,office,combined [--cast=pixel,atlas] [--room=bright] [--takes=0,1,2] [--motion] [--inventory-only]');
 const out=path.resolve(outArg),option=name=>argv.find(x=>x.startsWith('--'+name+'='))?.split('=').slice(1).join('=');
 const list=name=>option(name)?.split(',').filter(Boolean);
 await mkdir(out,{recursive:true});assert.deepEqual(await readdir(out),[],'Choose a new empty evidence directory.');
 const all=inventory(),requested=list('event'),categories=list('category')??list('modules'),full=argv.includes('--full');
 const required=requested?.flatMap(id=>COMPANIONS.includes(id)?[id]:all.find(x=>x.id===id)?.coveredBy.filter(x=>x.startsWith('combined.'))??[])??[];
 const resolved=requested?.flatMap(id=>{
  if(COMPANIONS.includes(id))return [];
  const row=all.find(x=>x.id===id);if(!row)throw Error('Unknown event: '+id);
  return row.action?[id]:row.coveredBy.filter(x=>!x.startsWith('combined.'));
 });
 const combined=full||categories?.includes('combined');
 const music=combined||required.includes('combined.music');
 const session=combined||required.some(x=>x!=='combined.music');
 const cases=makeCases({events:resolved,categories,cast:list('cast'),rooms:list('room'),
  takes:(list('takes')??['0']).map(Number),full});
 const headed=argv.includes('--headed'),motionOnly=argv.includes('--motion-only'),seed=option('seed');
 if(seed!==undefined){
  if(!seed.trim()||!Number.isFinite(Number(seed))||Number(seed)<0||Number(seed)>=1)throw Error('Choose a seed from 0 inclusive to 1 exclusive.');
  if(!cases.length||cases.some(c=>!c.id.startsWith('dance.')))throw Error('Explicit seed/take rehearsal is supported for dance selectors.');
  for(const c of cases){
   c.seed=Number(seed);c.seededTake=true;
   c.performanceOptions={seed:'audit:'+seed+':'+c.take};
  }
 }
 const count=option('dance-count'),formation=option('dance-formation'),entrance=option('dance-entrance');
 if(count!==undefined&&!['1','2','3','4'].includes(count))throw Error('dance-count must be 1 through 4.');
 if(formation!==undefined&&!['line','chevron','stagger'].includes(formation))throw Error('Unknown dance formation.');
 if(entrance!==undefined&&!['left','right','split'].includes(entrance))throw Error('Unknown dance entrance.');
 if(count!==undefined||formation!==undefined||entrance!==undefined){
  if(!cases.length||cases.some(c=>!c.id.startsWith('dance.')))throw Error('Dance options require explicit dance selections.');
  for(const c of cases)c.performanceOptions={...c.performanceOptions,...(count&&{count:Number(count)}),...(formation&&{formation}),...(entrance&&{entrance})};
 }
 const report={version:2,host:os.hostname(),startedAt:new Date().toISOString(),
  commit:execFileSync('git',['rev-parse','HEAD'],{encoding:'utf8'}).trim(),
  harness:await Promise.all(['../polish-i-render-observation.mjs','catalog.mjs','capture.mjs','run.mjs','motion-sheets.py','../visual-audit-sheets.py','../polish-a-review-browser.mjs','../polish-h-session-review.mjs','../polish-h-entertainment-workload.mjs','../polish-g-wardrobe-review.mjs'].map(async name=>({file:name,sha256:digest(await readFile(new URL(name,import.meta.url)))}))),
  requested:argv,requestedCompanions:required,companionSelectors:COMPANIONS,inventory:all,selected:cases.map(({row,profile,...c})=>c),cases:[],motion:[],companions:[],errors:[],
  workingTreeStatus:execFileSync('git',['status','--porcelain'],{encoding:'utf8'}).trim(),
  sourceIdentity:'HEAD identifies history; served SHA-256 values identify exact rendered bytes, including any working changes.',
  completed:false,reviewStatus:'UNREVIEWED',coverageMeaning:'Capture execution is separate from independent visual approval; source-owned and audio-only rows retain explicit companion scopes and limitations.'};
 await writeFile(path.join(out,'inventory.json'),JSON.stringify({events:all,companionSelectors:COMPANIONS,selected:report.selected},null,2)+'\n');
 if(argv.includes('--inventory-only')){
  report.completed=true;await writeFile(path.join(out,'audit.json'),JSON.stringify(report,null,2)+'\n');
  console.log(JSON.stringify({events:all.length,selected:cases.length,callableVisual:all.filter(x=>x.visual&&x.action).length,references:all.filter(x=>!x.action).length,companions:{session,music}}));return;
 }
 if(!cases.length&&!session&&!music)throw Error('Selection has no visual playback cases. Inspect inventory for audio-only controls.');
 const began=Date.now();
 try{
  if(cases.length){
   const h=await setup({headed});report.browser=h.browser.version();report.headed=h.headed;
   try{
    for(const c of motionOnly?[]:cases){
     if(c.skip){report.cases.push({id:c.id,character:c.character,room:c.room,skipped:c.skip});continue;}
     try{
      const result=await captureCase(h,c,out);report.cases.push(result);
      console.log(c.character,c.room,c.id,result.frames+' painted frames');
     }catch(error){report.errors.push({id:c.id,character:c.character,room:c.room,error:error.message});console.error(c.id,error.message);}
     await writeFile(path.join(out,'audit.json'),JSON.stringify({...report,elapsedMs:Date.now()-began,sources:h.sources.current},null,2)+'\n');
    }
    if(motionOnly||argv.includes('--motion')){
     const chosen=requested?cases:cases.filter(c=>c.id==='dance.'+c.row.args?.routineId||['office.passer-walking','office.desk-pop','office.smoke-break','receiving.zip-funny-a','camera.wrist-check'].includes(c.id));
     const unique=new Set();
     for(const c of chosen){
      const filmKey=[c.id,c.character,c.room,c.seededTake?c.take:0].join('/');
      if(c.skip||unique.has(filmKey))continue;unique.add(filmKey);
      report.motion.push(await recordCase(h,c,out));
     }
    }
    report.errors.push(...h.errors);
   }finally{report.sources=h.sources.current;await h.close();}
  }
  if(session||music)report.companions=await companions(path.join(out,'combined'),{session,music,
   sourceOnly:!combined&&required.every(x=>['combined.source-interruption','combined.source-waiting'].includes(x))});
  const sheets=fileURLToPath(new URL('../visual-audit-sheets.py',import.meta.url));
  const result=spawnSync(process.env.AUDIT_PYTHON||'python',[sheets,out],{encoding:'utf8'});
  if(result.status!==0)throw Error('Contact sheets failed: '+(result.error?.message??result.stderr));
  console.log(result.stdout.trim());
  if(report.motion.length){
   const extraction=spawnSync(process.env.AUDIT_PYTHON||'python',[fileURLToPath(new URL('motion-sheets.py',import.meta.url)),out],{encoding:'utf8'});
   if(extraction.status!==0)throw Error('Motion sheets failed: '+(extraction.error?.message??extraction.stderr));
   console.log(extraction.stdout.trim());
  }
  report.completed=report.errors.length===0;
 }catch(error){report.errors.push({error:error.message});throw error;}
 finally{
  report.elapsedMs=Date.now()-began;
  await writeFile(path.join(out,'audit.json'),JSON.stringify(report,null,2)+'\n');
 }
 if(!report.completed)throw Error(report.errors.length+' audit cases failed. Evidence retained at '+out);
 console.log(JSON.stringify({completed:true,cases:report.cases.length,frames:report.cases.reduce((n,c)=>n+(c.frames||0),0),motion:report.motion.length,companions:report.companions.length,elapsedMs:report.elapsedMs}));
}
