// Anchor to the visible part of this scene, never to the window/page itself.
export function anchorMusicVolume({control,frame,layoutAnchor,signal}) {
 const view=control?.ownerDocument.defaultView;
 if(!view||!frame)return;
 let pending=0, last=null;
 const viewport=view.visualViewport;
 function place(){
  pending=0;
  const visibleBottom=viewport ? Math.min(view.innerHeight,viewport.offsetTop+viewport.height) : view.innerHeight;
  const clip=Math.max(0,Math.ceil(frame.getBoundingClientRect().bottom-visibleBottom));
  if(clip!==last){last=clip;control.style.setProperty('--scene-music-clip',clip+'px');}
 }
 function queue(){if(!pending)pending=view.requestAnimationFrame(place);}
 const opts={passive:true,signal};
 view.addEventListener('resize',queue,opts);
 view.addEventListener('scroll',queue,opts);
 viewport?.addEventListener('resize',queue,opts);
 viewport?.addEventListener('scroll',queue,opts);
 const observer=view.ResizeObserver ? new view.ResizeObserver(queue) : null;
 observer?.observe(frame);
 if(frame.parentElement)observer?.observe(frame.parentElement);
 if(layoutAnchor)observer?.observe(layoutAnchor);
 signal?.addEventListener('abort',()=>{
  observer?.disconnect();
  if(pending)view.cancelAnimationFrame(pending);
 },{once:true});
 place();
}

// A color preference only: never changes the physical scene or equipment.
export function mountUIStyle(root,select,{signal}={}){
 const styles=['auto','brass','nickel','copper'],key='agent-desk.ui-style.v1';
 let saved;
 try { saved=root.ownerDocument.defaultView.localStorage.getItem(key); } catch {}
 const apply=value=>{select.value=styles.includes(value)?value:'auto';root.dataset.uiMetal=select.value;};
 apply(saved);
 select.addEventListener('change',()=>{
  apply(select.value);
  try { root.ownerDocument.defaultView.localStorage.setItem(key,select.value); } catch {}
 },{signal});
}
export function mountAudioPanel(button,panel,{signal}={}){
 const dom=button.ownerDocument;
 const open=visible=>{
  panel.hidden=!visible;button.setAttribute('aria-expanded',String(visible));
  if(visible)panel.querySelector('button:not(:disabled),input:not(:disabled)')?.focus();
 };
 button.addEventListener('click',()=>open(panel.hidden),{signal});
 dom.addEventListener('click',event=>{if(!panel.hidden&&!button.contains(event.target)&&!panel.contains(event.target))open(false);},{signal});
 dom.addEventListener('keydown',event=>{
  if(event.key==='Escape'&&!panel.hidden){event.preventDefault();event.stopImmediatePropagation();open(false);button.focus();}
 },{capture:true,signal});
}

// Only the isolated Windows SIM/Studio launcher supplies this private fragment.
// It is never sent as part of an HTTP URL and the live Viewer is not a client.
export function createNativePreviewVolume(mode,{
 location=globalThis.location, post=globalThis.fetch?.bind(globalThis),
}={}){
 const pages={sim:['/prototype/index.html','?sim=1'],studio:['/prototype/test-studio.html','']};
 const page=pages[mode];
 if(!page||!location||typeof post!=='function'||!/^http:\/\/127\.0\.0\.1:\d{1,5}$/.test(location.origin)
    ||location.pathname!==page[0]||location.search!==page[1])return null;
 const match=/^#agentdesk-volume-v1=([0-9a-f]{48})\.(100|[0-9]{1,2})$/.exec(location.hash);
 if(!match)return null;
 const [, token, initial]=match;
 let percent=Number(initial), sequence=0, pending, saving=false;
 function drain(){
  if(saving||!pending)return;
  const next=pending;pending=null;saving=true;
  Promise.resolve().then(()=>post('/_agent-desk-sim/volume',{
   method:'POST',credentials:'same-origin',cache:'no-store',keepalive:true,
   headers:{'Content-Type':'application/json','X-Agent-Desk-Volume':token},
   body:JSON.stringify(next),
  })).catch(()=>{}).finally(()=>{saving=false;drain();});
 }
 function save(value){
  if(!Number.isFinite(value))return;
  const next=Math.max(0,Math.min(100,Math.round(value*100)));
  if(next===percent)return;
  percent=next;pending={volume:next,sequence:++sequence};drain();
 }
 return {
  get value(){return percent/100;}, save,
  storage:{getItem:()=>String(percent/100),setItem:(_key,value)=>save(Number(value))},
 };
}
