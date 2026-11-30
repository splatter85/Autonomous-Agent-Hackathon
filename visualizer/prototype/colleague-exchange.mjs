// Optional office-fiction exchange, sampled on the existing workshop clock.
const clamp=v=>Math.max(0,Math.min(1,v));
const ease=v=>{v=clamp(v);return v*v*(3-2*v);};
export const OFFICE_WINGS=Object.freeze({left:-160,right:1696});

export function birthdayOfficeRoute(progress,slot){
 const target=[470,590,965,1050][slot];
 const wing=slot<2?OFFICE_WINGS.left:OFFICE_WINGS.right;
 const entering=clamp((progress-slot*.018)/.15),leaving=clamp((progress-.83-(3-slot)*.014)/.12);
 const x=target+(wing-target)*(1-ease(entering)+ease(leaving));
 return {x,target,wing,from:entering<1?wing:target,to:leaving>0?wing:target};
}
export function officeEgress(start,elapsed){
 const wing=start<768?OFFICE_WINGS.left:OFFICE_WINGS.right;
 const duration=Math.max(600,Math.abs(wing-start)*5.5);
 const progress=clamp(elapsed/duration);
 return {wing,x:start+(wing-start)*ease(progress),done:progress===1};
}
const envelope=(t,a,b,c,d)=>ease((t-a)/(b-a))*(1-ease((t-c)/(d-c)));
const style=Object.freeze({
 pixel:{gaze:-.72,tilt:-4,delay:0},
 nexus:{gaze:-.60,tilt:-2.5,delay:.015},
 atlas:{gaze:-.82,tilt:0,delay:.035},
 aureus:{gaze:-.48,tilt:-1.2,delay:.055}
});
export function colleagueFrame(progress,character,walking,base={}){
 const t=clamp(progress),s=style[character]??style.pixel;
 const {left,right}=OFFICE_WINGS, mark=515;
 const x=t<.34?left+(mark-left)*ease(t/.34):t<.66?mark:mark+(right-mark)*ease((t-.66)/.34);
 const wave=envelope(t,.36,.42,.50,.57);
 const look=envelope(t,.41+s.delay,.48+s.delay,.59+s.delay,.72+s.delay);
 const nod=envelope(t,.48+s.delay,.53+s.delay,.55+s.delay,.63+s.delay);
 const moving=t<.34||t>.66;
 return {x,moving,opacity:1,from:t<.34?left:mark,to:t>.66?right:mark,
  headTilt:-7*envelope(t,.31,.38,.60,.69),
  waveX:33+12*wave+4*wave*Math.sin(t*100),waveY:-49-55*wave,
  pose:look>0?{gazeX:(base.gazeX||0)+(s.gaze-(base.gazeX||0))*look,
   gazeY:(base.gazeY||0)+(-.08-(base.gazeY||0))*look,
   ...(s.tilt?{tilt:(base.tilt||0)+s.tilt*nod}:{}),view:look>.5?'front':(base.view||'front'),viewWeights:base.view&&base.view!=='front'?{[base.view]:1-look,front:look}:{front:1}}:{},
  greetingAt:.40,responseAt:.53+s.delay,voice:walking?'atlas':'nexus'};
}
