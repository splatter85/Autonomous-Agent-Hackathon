// Optional office-fiction exchange, sampled on the existing workshop clock.
const clamp=v=>Math.max(0,Math.min(1,v));
const ease=v=>{v=clamp(v);return v*v*(3-2*v);};
const envelope=(t,a,b,c,d)=>ease((t-a)/(b-a))*(1-ease((t-c)/(d-c)));
const style=Object.freeze({
 pixel:{gaze:-.72,tilt:-4,delay:0},
 nexus:{gaze:-.60,tilt:-2.5,delay:.015},
 atlas:{gaze:-.82,tilt:0,delay:.035},
 aureus:{gaze:-.48,tilt:-1.2,delay:.055}
});
export function colleagueFrame(progress,character,walking,base={}){
 const t=clamp(progress),s=style[character]??style.pixel;
 const x=t<.34?180+335*ease(t/.34):t<.66?515:515+841*ease((t-.66)/.34);
 const wave=envelope(t,.36,.42,.50,.57);
 const look=envelope(t,.41+s.delay,.48+s.delay,.59+s.delay,.72+s.delay);
 const nod=envelope(t,.48+s.delay,.53+s.delay,.55+s.delay,.63+s.delay);
 const moving=t<.34||t>.66;
 return {x,moving,opacity:Math.min(1,t/.055,(1-t)/.055),
  headTilt:-7*envelope(t,.31,.38,.60,.69),
  waveX:33+12*wave+4*wave*Math.sin(t*100),waveY:-49-55*wave,
  pose:look>0?{gazeX:(base.gazeX||0)+(s.gaze-(base.gazeX||0))*look,
   gazeY:(base.gazeY||0)+(-.08-(base.gazeY||0))*look,
   ...(s.tilt?{tilt:(base.tilt||0)+s.tilt*nod}:{}),view:look>.5?'front':(base.view||'front'),viewWeights:base.view&&base.view!=='front'?{[base.view]:1-look,front:look}:{front:1}}:{},
  greetingAt:.40,responseAt:.53+s.delay,voice:walking?'atlas':'nexus'};
}
