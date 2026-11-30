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

test('Start work, Stop work and Send more work post with the token',async()=>{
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
 button.listeners.click();
 await settle();
 assert.deepEqual(posts[1].body,{action:'stop'});
 const [more,count]=group.children[0].children;
 count.value='5';
 more.listeners.click();
 await settle();
 assert.deepEqual(posts[2],{path:'/sandbox/work',headers,body:{count:5}});
 c.dispose();
});
