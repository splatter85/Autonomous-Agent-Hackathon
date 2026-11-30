// Two-dimensional decorative reach. Switch branches only at a straight arm,
// not by scaling away a limb. Work motions continue to use the original rig.
const rad=Math.PI/180,clamp=x=>Math.max(0,Math.min(1,x));
const mix=(a,b,t)=>a+(b-a)*t;
const ease=t=>{t=clamp(t);return t*t*(3-2*t);};
const delta=(a,b)=>((b-a+540)%360)-180;
const finite=p=>Number.isFinite(p?.x)&&Number.isFinite(p?.y);
function rotate(p,angle){const c=Math.cos(angle*rad),s=Math.sin(angle*rad);return {x:p.x*c-p.y*s,y:p.x*s+p.y*c};}
function polar(p,shoulder){return {r:Math.hypot(p.x-shoulder.x,p.y-shoulder.y),theta:Math.atan2(p.y-shoulder.y,p.x-shoulder.x)/rad};}
export function planPistolReach(plan,attachment,character){
 const {lengths,shoulder}=attachment.geometry??{};
 const rest=attachment.grip,wrist=attachment.wrist,ready=plan.ready[plan.key],rebound=plan.rebound[plan.key];
 if(!lengths?.every(x=>Number.isFinite(x)&&x>0)||lengths.length!==2||![shoulder,rest,wrist,ready,rebound].every(finite))return null;
 const offset=rotate({x:wrist.x-rest.x,y:wrist.y-rest.y},-rest.angle);
 const make=grip=>{const v=rotate(offset,grip.angle);return {...polar({x:grip.x+v.x,y:grip.y+v.y},shoulder),angle:grip.angle};};
 const start={...polar(wrist,shoulder),angle:rest.angle},end=make(ready),kick=make(rebound);
 const total=lengths[0]+lengths[1],scale=character==='aureus'?1.15:1;
 const waypoint={r:total,theta:start.theta,angle:rest.angle+delta(rest.angle,ready.angle)*.22};
 return {start,end,kick,waypoint,total,scale,shoulder:{...shoulder},offset};
}
export function samplePistolReach(p,lift,kick){
 const split=.35,first=lift<=split,w=ease(first?lift/split:(lift-split)/(1-split));
 const a=first?p.start:p.waypoint,b=first?p.waypoint:p.end;
 const scale=first?mix(p.scale,1,w):1;
 let r=mix(a.r,b.r,w),theta=a.theta+delta(a.theta,b.theta)*w,angle=a.angle+delta(a.angle,b.angle)*w;
 if(!first&&kick){r+= (p.kick.r-p.end.r)*kick;theta+=delta(p.end.theta,p.kick.theta)*kick;angle+=delta(p.end.angle,p.kick.angle)*kick;}
 // A tiny calibration extension at ordinary rest is harmless; the switch
 // itself uses the precise nominal total, so the two branches coincide.
 r=Math.min(r,p.total*scale*1.002);
 const wrist={x:p.shoulder.x+r*Math.cos(theta*rad),y:p.shoulder.y+r*Math.sin(theta*rad)},v=rotate(p.offset,angle);
 return {rightContact:{x:wrist.x-v.x,y:wrist.y-v.y,angle},rightPistolBranch:first?1:-1,rightPistolLinkScale:scale};
}
