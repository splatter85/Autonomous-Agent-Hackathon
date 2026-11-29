import assert from 'node:assert/strict';
import {writeFile} from 'node:fs/promises';
import {setup} from '../../../qa/polish-a-review-browser.mjs';
const host=await setup(),{page,context}=await host.pageFor('current',{controlled:false,viewport:{width:1536,height:865}});
const url=new URL('wardrobe-fixture.html',page.url()).href, report={browser:host.browser.version(),cases:[]};
try{
 await page.route(url,r=>r.fulfill({contentType:'text/html',body:'<style>body{margin:0}svg{display:block}</style><svg id="stage" width="1536" height="865" viewBox="0 0 1536 865"></svg>'}));
 await page.goto(url);
 await page.evaluate(async()=>{
  const [{createScene},{stageCharacter,preloadArtwork},{instantiateCastRig},{readWorkerAttachments},{createCountryWardrobe},{solveContact},{cowboyHatSpec}]=await Promise.all(
    ['./scene.js','./appearance.js','./cast-rig.js','./worker-attachments.mjs','./country-wardrobe.mjs','./motion.js','./cowboy-hats.mjs'].map(p=>import(p)));
  const svg=document.getElementById('stage'),world=n=>svg.getScreenCTM().inverse().multiply(n.getScreenCTM());
  const point=(m,x,y)=>new DOMPoint(x,y).matrixTransform(m),dist=(a,b)=>Math.hypot(a.x-b.x,a.y-b.y);
  window.caseFor=async character=>{
   svg.replaceChildren();
   const scene=createScene(svg,{idPrefix:'qa-'+character}),cast=stageCharacter(character,instantiateCastRig,document,'../assets/');
   cast.mount(scene);await preloadArtwork([...cast.images]);
   const {rig,head}=cast,aNow=()=>readWorkerAttachments(rig,head,character);
   const base={view:'front',headBob:0,tilt:0,recline:0,lean:0,shiftX:0,rightShoulder:0,rightElbow:0,rightWrist:0,rightGrip:'open',rightGripAmount:0,rightArmDepth:'front'};
   const set=p=>{rig.setPose(p);head?.setPose(p);};set(base);
   const w=createCountryWardrobe({scene}),brim=cowboyHatSpec(character).brim;
   const solve=(side,target,b)=>{
    const native=rig.solveDecorativeContact?.(side,{angle:0,...target});
    return native?{...native,pose:{[side+'Contact']:native.contact}}:solveContact(side,target,b);
   };
   const start=performance.now(),states=new Set(),transfers=[],wornMatrices=new Set();
   let previous=null,maxGrip=0,maxDock=0,wornWork=0,frames=0;
   try{return await new Promise((resolve,reject)=>{
    function frame(now){try{
     const t=Math.max(0,now-start)*2,work=t>=3340&&t<4250,wanted=t<3580;
     const u=work?Math.sin(Math.PI*(t-3340)/910):0;
     const v=w.sample(t,{wanted,canHandle:!work,character,basePose:base,attachments:aNow(),resolveContact:solve});
     set({...base,tilt:4*u,lean:3*u,headBob:.65*u,...v.pose});
     const a=aNow();w.updateContacts(a);const st=w.snapshot(),hat=svg.querySelector('[data-cowboy-hat]');
     states.add(st.state);frames++;
     if(work&&!wanted){if(st.state!=='worn'||!st.pendingRemoval||st.handling)throw Error('Work did not defer removal');wornWork++;}
     if(hat&&st.progress>0){
      const hm=world(hat),edge=point(hm,brim.x,brim.y),origin=point(hm,0,0);
      if(st.owner==='head'){
       if(hat.parentNode!==a.head.layer)throw Error('Hat left head layer');
       maxDock=Math.max(maxDock,dist(edge,point(world(a.head.layer),brim.x,brim.y)));wornMatrices.add(['a','b','c','d','e','f'].map(k=>hm[k].toFixed(4)).join(','));
      }else{
       if(hat.parentNode!==a.right.layer)throw Error('Hat left hand layer');
       const fork=svg.querySelector('[data-dressing-part="fork"]');
       const site=fork?point(world(fork),0,0):a.right.grip;maxGrip=Math.max(maxGrip,dist(site,edge));
      }
      if(previous&&previous.owner!==st.owner)transfers.push({from:previous.owner,to:st.owner,edgeStep:dist(previous.edge,edge),originStep:dist(previous.origin,origin)});
      previous={owner:st.owner,edge,origin};
     }
     if(t<7950){requestAnimationFrame(frame);return;}
     resolve({character,frames,states:[...states],transfers,maxGrip,maxDock,wornWork,wornMatrices:wornMatrices.size,
       cleared:st.state==='absent'&&svg.querySelectorAll('[data-cowboy-hat],[data-hat-dressing]').length===0});
    }catch(e){reject(e);}}
    requestAnimationFrame(frame);
   });}finally{w.dispose();cast.destroy();}
  };
 });
 for(const character of ['pixel','nexus','atlas','aureus']){
  const r=await page.evaluate(id=>window.caseFor(id),character);report.cases.push(r);console.log(JSON.stringify(r));
  assert.ok(r.frames>100);assert.deepEqual(r.states,['don','worn','doff','absent']);
  assert.equal(r.transfers.length,2);assert.ok(r.maxGrip<.01&&r.maxDock<.01);
  assert.ok(r.transfers.every(t=>t.edgeStep<1.5&&t.originStep<1.5),'transfer moved more than 1.5 scene units');
  assert.ok(r.wornWork>0&&r.wornMatrices>3&&r.cleared);
 }
 assert.deepEqual(host.errors,[]);report.complete=true;
}finally{report.errors=host.errors;report.sources=host.sources.current;
 await writeFile(new URL('./g3-worker-wardrobe.json',import.meta.url),JSON.stringify(report,null,2)+'\n');
 await context.close();await host.close();}
