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
