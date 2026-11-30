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
