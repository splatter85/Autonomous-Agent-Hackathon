import test from 'node:test';
import assert from 'node:assert/strict';
import {mountSandboxControl} from './sandbox-control.mjs';

const tick=()=>new Promise(r=>setTimeout(r,0));
const settle=async()=>{for(let i=0;i<8;i++)await tick();};
function fakeDoc(){
 const make=tag=>({tag,children:[],attrs:{},dataset:{},listeners:{},append(...c){this.children.push(...c);},
  setAttribute(k,v){this.attrs[k]=v;},addEventListener(t,f){this.listeners[t]=f;}});
 return {createElement:make};
}
function controls(){
 const doc=fakeDoc();
 const group=doc.createElement('div');
 const button=doc.createElement('button');button.parentElement=group;
 return {doc,group,button,status:{}};
}

test('unconnected sandbox control fails closed',()=>{
 const button={},status={};
 const c=mountSandboxControl({button,status,fetchImpl:null});
 assert.equal(button.disabled,true);
 assert.match(status.textContent,/not connected/);
 c.dispose();
});

test('a server without --control keeps both buttons disabled',async()=>{
 const {doc,group,button,status}=controls();
 const c=mountSandboxControl({button,status,doc,pollMs:0,fetchImpl:async()=>({ok:false,status:404})});
 await settle();
 assert.equal(button.disabled,true);
 assert.equal(group.children[0].children[0].disabled,true);
 assert.match(status.textContent,/not connected/);
 c.dispose();
});

test('Start work, explicitly send one job, and Stop work post with the token',async()=>{
 const {doc,group,button,status}=controls();
 const posts=[];let run='off';
 const fetchImpl=async(path,opts={})=>{
  if(opts.method==='POST'){
   posts.push({path,headers:opts.headers,body:JSON.parse(opts.body)});
   if(path==='/sandbox/run')run=posts.at(-1).body.action==='start'?'on':'held';
   return {ok:true,json:async()=>({ok:true,message:'done'})};
  }
  return {ok:true,json:async()=>({connected:true,run,token:'T0K',work:{running:false,sent:0,total:0}})};
 };
 const c=mountSandboxControl({button,status,doc,pollMs:0,fetchImpl});
 await settle();
 assert.equal(button.disabled,false);
 assert.equal(button.textContent,'Start work');
 button.listeners.click();
 await settle();
 const headers={'Content-Type':'application/json','X-Desk-Control':'T0K'};
 assert.deepEqual(posts[0],{path:'/sandbox/run',headers,body:{action:'start'}});
 assert.equal(button.textContent,'Stop work');
 const [more,rate]=group.children[0].children;
 assert.equal(more.textContent,'Send 1 job');
 assert.equal(rate.hidden,true);
 more.listeners.click();
 await settle();
 assert.deepEqual(posts[1],{path:'/sandbox/work',headers,body:{count:1}});
 button.listeners.click();
 await settle();
 assert.deepEqual(posts[2].body,{action:'stop'});
 assert.equal(more.disabled,true);
 more.listeners.click();
 await settle();
 assert.equal(posts.length,3);
 c.dispose();
});

test('an unknown Run state still offers STOP, and a failed feeder is shown',async()=>{
 const {doc,button,status}=controls();
 const posts=[];
 const fetchImpl=async(path,opts={})=>{
  if(opts.method==='POST'){posts.push(JSON.parse(opts.body));return {ok:true,json:async()=>({ok:true,message:''})};}
  return {ok:true,json:async()=>({run:'unknown',token:'T',work:{running:false,sent:1,total:5,exit:2,error:'start the inbox watcher first'}})};
 };
 const c=mountSandboxControl({button,status,doc,pollMs:0,fetchImpl});
 await settle();
 assert.equal(button.disabled,false);
 assert.equal(button.textContent,'Stop work');
 assert.match(status.textContent,/sending failed: start the inbox watcher first/);
 button.listeners.click();
 await settle();
 assert.deepEqual(posts,[{action:'stop'}]);
 c.dispose();
});

test('a standard desk hides Send test job and the input rate; demo controls post exactly one test job',async()=>{
 const {doc,group,button,status}=controls();
 const posts=[];let demo={enabled:false,reason:'this is not a marked demo desk'};
 const fetchImpl=async(path,opts={})=>{
  if(opts.method==='POST'){posts.push({path,body:JSON.parse(opts.body)});return {ok:true,json:async()=>({ok:true,message:'Sending one test job'})};}
  return {ok:true,json:async()=>({run:'on',token:'T',demo,work:{running:false,sent:0,total:0}})};
 };
 const c=mountSandboxControl({button,status,doc,pollMs:0,fetchImpl});
 await settle();
 const [more,rate,test]=group.children[0].children;
 assert.equal(test.textContent,'Send job');
 assert.equal(test.hidden,true);assert.equal(test.disabled,true);
 assert.equal(rate.hidden,true);assert.equal(rate.disabled,true);
 test.listeners.click();await settle();
 assert.deepEqual(posts,[]);
 demo={enabled:true};
 await c.refresh();await settle();
 assert.equal(test.hidden,false);assert.equal(test.disabled,false);
 assert.equal(rate.hidden,false);
 assert.deepEqual(rate.children.map(o=>o.textContent),['1x','2x','3x','4x']);
 assert.equal(test.textContent,'Send job');
 assert.equal(more.hidden,true,'no second submit button on a marked demo desk');
 test.listeners.click();await settle();
 assert.deepEqual(posts,[{path:'/sandbox/work',body:{count:1,test:true}}]);
 rate.value='3';rate.listeners.change();
 assert.equal(posts.length,1,'changing demo rate is not a send');
 more.listeners.click();await settle();
 assert.equal(posts.length,1,'hidden non-demo action cannot submit from demo');
 c.dispose();
});

test('measurements show only reported facts, labelled input rate versus completed',async()=>{
 const {doc,group,button,status}=controls();
 const work={running:true,sent:3,total:10,measure:{mode:'rate',inputPerMinute:2,sent:3,completed:1,backlog:2,uncertain:1,
  latency:{count:1,medianSeconds:95,maxSeconds:95}},
  testJob:{label:'S-test-job',batch:'batch-S',messageId:'<feed-s-test-job-1@supplier.test>',result:'sent',item:'000012',
   inAt:'2026-11-30T10:00:00.000Z',outAt:'2026-11-30T10:01:35.000Z',outBasis:'reply-delivered',latencySeconds:95}};
 const fetchImpl=async()=>({ok:true,json:async()=>({run:'on',token:'T',demo:{enabled:true},work})});
 const c=mountSandboxControl({button,status,doc,pollMs:0,fetchImpl});
 await settle();
 const [measure,testInfo]=group.children.slice(1);
 assert.match(measure.textContent,/^Input rate 2\/min \(planned arrivals, not throughput\) · sent 3 · completed 1 · backlog 2 · uncertain 1/);
 assert.match(measure.textContent,/median 95 s, max 95 s, n=1/);
 assert.match(testInfo.textContent,/Test job S-test-job · Message-ID <feed-s-test-job-1@supplier.test> · sent, captured as item 000012/);
 assert.match(testInfo.textContent,/reply delivered 2026-11-30T10:01:35.000Z \(95 s after capture\)/);
 assert.match(status.textContent,/sending 3\/10/);
 c.dispose();
});

test('start and send show progress immediately, then submit exactly one job only after observed Run on',async()=>{
 const {doc,group,button,status}=controls();
 const posts=[];let release,sent,run='held',freshSetupHold=true,work={running:false};
 const response=data=>({ok:true,json:async()=>data});
 const fetchImpl=async(path,opts={})=>{
  if(opts.method==='POST'){
   posts.push([path,JSON.parse(opts.body)]);
   return new Promise(resolve=>{if(path==='/sandbox/run')release=()=>resolve(response({ok:true}));
    else sent=()=>resolve(response({ok:true}));});
  }
  return response({run,token:'T',work,demo:{enabled:true,freshSetupHold}});
 };
 const c=mountSandboxControl({button,status,doc,fetchImpl,pollMs:0,wait:async()=>{run='on';}});
 await settle();
 const test=group.children[0].children[2];
 assert.equal(test.textContent,'Send job');
 test.listeners.click();test.listeners.click();
 assert.match(status.textContent,/Starting.*No test job has been sent/);
 assert.deepEqual(posts,[['/sandbox/run',{action:'start-demo-test'}]]);
 release();await settle();
 assert.equal(test.textContent,'Send job');
 assert.equal(test.disabled,true);
 assert.deepEqual(posts,[['/sandbox/run',{action:'start-demo-test'}],['/sandbox/work',{count:1,test:true}]]);
 sent();await settle();
 assert.match(status.textContent,/accepted; waiting for delivery evidence/);
 work={running:false,testJob:{batch:'new',label:'test',result:'sent',item:'000001'}};
 await c.refresh();
 assert.match(group.children[2].textContent,/sent, captured as item 000001/);
 run='held';freshSetupHold=false;await c.refresh();
 assert.equal(test.disabled,true);test.listeners.click();
 assert.equal(posts.length,2);c.dispose();
});

test('a signed start still held cannot trigger a test send; a rejected test reports rejection',async()=>{
 const {doc,group,button,status}=controls();
 let run='held',freshSetupHold=true;
 const posts=[];
 const fetchImpl=async(path,opts={})=>{
  if(opts.method==='POST'){
   posts.push(path);
   return path==='/sandbox/run'?{ok:true,json:async()=>({ok:true})}:
    {ok:false,status:409,json:async()=>({ok:false,message:'Desk is busy'})};
  }
  return {ok:true,json:async()=>({run,token:'T',work:{running:false},demo:{enabled:true,freshSetupHold}})};
 };
 const c=mountSandboxControl({button,status,doc,fetchImpl,pollMs:0,wait:async()=>{}});
 await settle();const test=group.children[0].children[2];test.listeners.click();await settle();
 assert.deepEqual(posts,['/sandbox/run']);assert.match(status.textContent,/No test job was sent/);
 run='on';freshSetupHold=false;await c.refresh();test.listeners.click();await settle();
 assert.match(status.textContent,/Test job rejected. Desk is busy/);
 assert.deepEqual(posts,['/sandbox/run','/sandbox/work']);c.dispose();
});

test('unknown completion is never shown as a number',async()=>{
 const {describeMeasure,describeTestJob}=await import('./sandbox-control.mjs');
 const text=describeMeasure({measure:{mode:'count',sent:2,completionUnknown:'x'}});
 assert.equal(text,'sent 2 · completed unknown');
 assert.doesNotMatch(text,/backlog|median/);
 assert.equal(describeTestJob({testJob:{label:'L',result:'uncertain',messageId:'<m>'}}),'Test job L · Message-ID <m> · send uncertain (never resent)');
 assert.equal(describeMeasure({}),'');
});

test('demo only paces after explicit Start and preserves the one-job manual action and STOP',async()=>{
 const {doc,group,button,status}=controls();
 const posts=[], timed=new Map();
 let run='on',timerId=0,finishPaced;
 const result=data=>({ok:true,json:async()=>data});
 const fetchImpl=async(path,opts={})=>{
  if(opts.method==='POST'){
   const body=JSON.parse(opts.body);posts.push(body);
   if(path==='/sandbox/run')run=body.action==='start'?'on':'held';
   else if(body.rate)return new Promise(resolve=>{finishPaced=()=>resolve(result({ok:true}));});
   return result({ok:true});
  }
  return result({token:'T',run,work:{running:false},demo:{enabled:true,freshSetupHold:false}});
 };
 const c=mountSandboxControl({button,status,doc,pollMs:0,fetchImpl,
  setArrivalsTimer(fn,ms){timed.set(++timerId,{fn,ms});return timerId;},
  clearArrivalsTimer(id){timed.delete(id);}
 });
 await settle();
 const [more,rate,testJob,mix]=group.children[0].children;
 assert.equal(more.hidden,true);
 assert.equal(timed.size,0,'observing an already-running desk never opts in');
 rate.value='3';rate.listeners.change();
 assert.equal(mix.hidden,false);
 mix.value='mixed';
 testJob.listeners.click();await settle();
 assert.deepEqual(posts,[{count:1,test:true}]);
 assert.equal(timed.size,0,'one fake job must not arm automatic arrivals');
 run='held';await c.refresh();testJob.listeners.click();await settle();
 assert.equal(posts.length,1,'a deliberate STOP is not released by Send job');
 button.listeners.click();await settle();
 assert.deepEqual(posts.slice(1),[{action:'start'}]);
 assert.equal(timed.size,1);
 const [id,{fn,ms}]=timed.entries().next().value;
 assert.equal(ms,20_000);
 timed.delete(id);const tick=fn();await settle();
 assert.deepEqual(posts.at(-1),{count:1,rate:3,calendar:true});
 assert.equal(testJob.disabled,true);
 assert.equal(button.disabled,false,'even an in-flight synthetic send cannot disable Stop work');
 button.listeners.click();await settle();
 assert.deepEqual(posts.at(-1),{action:'stop'});
 finishPaced();await tick;await settle();
 assert.equal(timed.size,0,'the completed request is never replayed after Stop');
 c.dispose();
});
