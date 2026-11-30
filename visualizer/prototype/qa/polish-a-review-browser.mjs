// Chromium QA support. Baseline responses come from immutable Git objects.
// Each request records the SHA-256 of the bytes served in that session.
import {createServer} from 'node:http';
import path from 'node:path';
import {execFileSync} from 'node:child_process';
import {readFile} from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
import {createHash} from 'node:crypto';
import {createRequire} from 'node:module';
const repo=fileURLToPath(new URL('../../../',import.meta.url));
export const checkpoint='295c7c361db8c4289a7c2f2e4d71ba5dcb106b79';
const {chromium}=createRequire(import.meta.url)(process.env.PLAYWRIGHT_MODULE || 'playwright');
const mime={'.html':'text/html','.mjs':'text/javascript','.js':'text/javascript','.css':'text/css','.json':'application/json','.png':'image/png','.jpg':'image/jpeg','.jpeg':'image/jpeg','.webp':'image/webp','.svg':'image/svg+xml'};
export async function setup({baseline=checkpoint,headed=false}={}){
 const cache=new Map(),sources={base:{},current:{}},errors=[];
 const server=createServer(async(req,res)=>{
   try {
    const p=decodeURIComponent(new URL(req.url,'http://127.0.0.1').pathname);
    const [,version,...parts]=p.split('/');
    if(!['base','current'].includes(version)||parts.includes('..'))throw Error('route');
    const file='visualizer/'+parts.join('/')+(p.endsWith('/')?'index.html':'');
    const key=version+'/'+file;
    let bytes=cache.get(key);
    if(!bytes){
      bytes=version==='base'?execFileSync('git',['show',baseline+':'+file],{cwd:repo,maxBuffer:32*1024*1024,stdio:['ignore','pipe','ignore']}):await readFile(path.join(repo,file));
      cache.set(key,bytes);
      sources[version][file]=createHash('sha256').update(bytes).digest('hex');
    }
    res.writeHead(200,{'Content-Type':mime[path.extname(file)]??'application/octet-stream'}).end(bytes);
   }catch{res.writeHead(404).end();}
 });
 await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
 const url='http://127.0.0.1:'+server.address().port;
 const browser=await chromium.launch({headless:!headed,args:['--mute-audio','--disable-background-timer-throttling']});
 async function pageFor(version,{controlled=true,seed=.5,viewport={width:1440,height:1050},idle=false,recordVideo,entry='',randomSequence=false}={}){
  const context=await browser.newContext({viewport,deviceScaleFactor:1,reducedMotion:'no-preference',recordVideo});
  const page=await context.newPage();
  page.on('pageerror',err=>errors.push(err.message));
  page.on('response',r=>{if(r.status()>=400&&!r.url().endsWith('/favicon.ico'))errors.push(r.status()+' '+r.url())});
  await page.addInitScript(({controlled,seed,randomSequence})=>{
   let randomState=(Math.floor(seed*4294967295)>>>0)||1;
   Math.random=randomSequence?()=>{randomState^=randomState<<13;randomState^=randomState>>>17;randomState^=randomState<<5;return (randomState>>>0)/4294967296;}:()=>seed;
   if(!controlled)return;
   let queue=[],now=0;
   window.requestAnimationFrame=cb=>queue.push(cb);
   window.__advance=async (ms,step=32,exact=false)=>{
    for(let frame=0;frame<Math.ceil(ms/step);frame++){
      now+=exact?Math.min(step,ms-frame*step):step;const old=queue;queue=[];for(const cb of old)cb(now);
      await Promise.resolve();await Promise.resolve();
      if(frame%32===0)await new Promise(r=>setTimeout(r,0));
    }
   };
  },{controlled,seed,randomSequence});
  await page.goto(url+'/'+version+'/prototype/'+entry,{waitUntil:'networkidle'});
  await page.waitForFunction(()=>!!window.pixelPreview,null,{polling:45});
  await page.evaluate(async({controlled,idle})=>{
    document.getElementById('idle-motion').checked=idle;
    document.getElementById('auto-rotate').checked=false;
    if(controlled)await window.__advance(96);
    for(const [id,v] of [['atmosphere-time','day'],['atmosphere-weather','clear']]){
     const e=document.getElementById(id);e.value=v;e.dispatchEvent(new Event('change',{bubbles:true}));
    }
    if(controlled)await window.__advance(96);
  },{controlled,idle});
  return {context,page};
 }
 return {pageFor,browser,headed,sources,errors,close:async()=>{await browser.close();await new Promise(resolve=>server.close(resolve));}};
}
