// Timeline controls for the Animation lab. DOM only; time keeping is in animation-timeline.mjs.
import {STEP_FRAME_MS,formatTime} from './animation-timeline.mjs';

export function mountScrubber({root,timeline,signal}) {
  const $=s=>root.querySelector(s);
  const toggle=$('[data-scrub="toggle"]'),panel=$('[data-scrub="panel"]'),slider=$('[data-scrub="slider"]'),
    readout=$('[data-scrub="time"]'),status=$('[data-scrub="status"]'),playButton=$('[data-scrub="play"]');
  const on=(node,type,fn)=>node.addEventListener(type,fn,{signal});
  let lastFrame=null,raf=0;
  function render(s=timeline.snapshot()) {
    panel.hidden=!s.active;
    toggle.textContent=s.active?'Leave timeline':'Scrub this sample';
    toggle.setAttribute('aria-pressed',String(s.active));
    if(!s.active)return;
    const length=Math.max(s.length,1);
    slider.max=String(Math.round(length));
    slider.disabled=s.measuring;
    if(document.activeElement!==slider||!slider.dataset.dragging)slider.value=String(Math.round(s.seeking?s.target:s.now));
    readout.textContent=s.measuring?'Measuring…':formatTime(s.now)+' / '+formatTime(s.length);
    status.textContent=s.measuring?'Running the sample once at full speed to find its length.':s.seeking?'Seeking…':s.playing?'Playing':'Paused';
    playButton.textContent=s.playing?'Pause':s.atEnd?'Replay':'Play';
    for(const b of root.querySelectorAll('[data-scrub-step]'))b.disabled=s.measuring;
    playButton.disabled=s.measuring;
  }
  function loop(now) {
    const dt=lastFrame===null?0:Math.min(100,now-lastFrame);lastFrame=now;
    timeline.tick(dt);raf=requestAnimationFrame(loop);
  }
  on(toggle,'click',()=>{
    if(timeline.active){timeline.end();return;}
    timeline.begin();
  });
  on(slider,'input',()=>{slider.dataset.dragging='1';timeline.seek(Number(slider.value));});
  on(slider,'change',()=>{delete slider.dataset.dragging;});
  on(playButton,'click',()=>{timeline.snapshot().playing?timeline.pause():timeline.play();});
  for(const b of root.querySelectorAll('[data-scrub-step]'))
    on(b,'click',()=>timeline.step(Number(b.dataset.scrubStep)*(b.dataset.unit==='frame'?STEP_FRAME_MS:1)));
  raf=requestAnimationFrame(loop);
  signal?.addEventListener('abort',()=>cancelAnimationFrame(raf),{once:true});
  render();
  return {render};
}
