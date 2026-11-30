/** Shared contact solver and deterministic cosmetic motion; no operational state. */
const rad = Math.PI / 180;
export const WRITING_PEN_ROTATION=140;
// Keep the same barrel angle relative to the opposed pads as the hand rolls.
export const WRITING_HAND_ROTATION=WRITING_PEN_ROTATION-99;
export const PEN_PINCH=Object.freeze({x:-26,y:0});

export function writingPenAngles(character) {
  // Pixel's palm keeps its own reach calibration around the steeper shaft.
  return character==='pixel'
    ? {barrel:75,hand:52}
    : {barrel:WRITING_PEN_ROTATION,hand:WRITING_HAND_ROTATION};
}

export function penGripAtNib(nib,rotation=WRITING_PEN_ROTATION,angle=WRITING_HAND_ROTATION){
  return {x:nib.x+PEN_PINCH.x*Math.cos(rotation*rad),y:nib.y+PEN_PINCH.x*Math.sin(rotation*rad),angle};
}

const clamp = (n,a,b)=>Math.max(a,Math.min(b,n));
const specs = {
  left:{shoulder:[395,582],elbow:[281,724],wrist:[325,819],grip:[356,867]},
  right:{shoulder:[689,582],elbow:[803,724],wrist:[776,819],grip:[743,867]}
};
function turn(p,c,degrees){const a=degrees*rad,x=p[0]-c[0],y=p[1]-c[1];return[c[0]+x*Math.cos(a)-y*Math.sin(a),c[1]+x*Math.sin(a)+y*Math.cos(a)];}
export function pixelContact(pose,side){
  const s=specs[side];if(!s)throw new TypeError('Unknown hand');
  const recline=(pose.recline||0)/18,sx=1-.026*recline,sy=1-.095*recline;
  let p=turn(s.grip,s.wrist,pose[side+'Wrist']||0);
  p=turn(p,s.elbow,pose[side+'Elbow']||0);p=turn(p,s.shoulder,pose[side+'Shoulder']||0);
  p=[543+(p[0]-543)*sx,900+(p[1]-900)*sy];p=turn(p,[543,770],pose.lean||0);
  const angle=((pose[side+'Shoulder']||0)+(pose[side+'Elbow']||0)+(pose[side+'Wrist']||0))*rad;
  return{x:768+(pose.shiftX||0)+.48*(p[0]-543),y:177+.48*(p[1]+86*.095*recline*1.55),angle:Math.atan2(Math.sin(angle)*sy,Math.cos(angle)*sx)/rad+(pose.lean||0)};
}
// Shoulder-width stance. The elbow should sit this far outside its shoulder
// (rest is 114 px). Stronger pulls are tried first; the first one that keeps the
// fingertip registered and the hand angle close to the plain solution wins.
const ELBOW_LEVELS=[{out:84,pull:.03,cap:120},{out:76,pull:.015,cap:60},{out:68,pull:.008,cap:30},{out:58,pull:.004,cap:12}];
/** How far the elbow sits outside its shoulder, in source px (rest is 114). */
export function elbowOutward(pose,side){
  const s=specs[side],elbow=turn(s.elbow,s.shoulder,pose[side+'Shoulder']||0);
  return (elbow[0]-s.shoulder[0])*(side==='left'?-1:1);
}
const ELBOW_BASE={out:20,pull:.003,cap:4};
export function solveContact(side,target,initial={},options={}){
  const plain=solveOnce(side,target,initial,options.preferElbowOut?ELBOW_BASE:null);
  if(!options.preferElbowOut)return plain;
  const tolerance=Math.max(1.5,plain.error+.5);
  const handAngle=r=>Number.isFinite(target.angle)?Math.abs(((r.contact.angle-target.angle+540)%360)-180):0;
  for(const level of ELBOW_LEVELS){
    const wide=solveOnce(side,target,initial,level);
    if(wide.error<=tolerance&&handAngle(wide)<=handAngle(plain)+24)return wide;
  }
  return plain;
}
function solveOnce(side,target,initial,elbowPull){
  const keys=['Shoulder','Elbow','Wrist'].map(j=>side+j),limits=[135,145,95];
  const base={...initial,recline:0};
  const anchor=pixelContact(base,side),continuity=Math.hypot(anchor.x-target.x,anchor.y-target.y)<35?.005:0;
  const cost=p=>{const g=pixelContact(p,side);const angle=Number.isFinite(target.angle)?((g.angle-target.angle+540)%360)-180:0;
    // A bounded elbow preference chooses the outward alternative without
    // moving a registered fingertip off its prop.
    const s=specs[side],elbow=turn(s.elbow,s.shoulder,p[keys[0]]||0);
    const outward=(elbow[0]-s.shoulder[0])*(side==='left'?-1:1);
    const elbowCost=elbowPull?Math.min(elbowPull.cap,elbowPull.pull*Math.max(0,elbowPull.out-outward)**2):0;
    return(g.x-target.x)**2+(g.y-target.y)**2+angle**2*.015+(p[keys[2]]||0)**2*.00003+continuity*keys.reduce((sum,key)=>sum+((p[key]||0)-(base[key]||0))**2,0)+elbowCost;};
  const candidates=[base,...[-65,65].map(elbow=>({...base,[keys[1]]:elbow,[keys[2]]:0})),...[-100,100].map(shoulder=>({...base,[keys[0]]:shoulder,[keys[1]]:0,[keys[2]]:0}))];
  let best=base,bestCost=Infinity;
  for(let p of candidates){p={...p};for(const k of keys)p[k]??=0;let score=cost(p);
    for(const step of [24,12,6,3,1,.3,.08])for(let iteration=0;iteration<50;iteration++){
      let improved=false;
      for(let i=0;i<3;i++){let winner=p,winScore=score;
        for(const direction of [-1,1]){const q={...p,[keys[i]]:clamp(p[keys[i]]+step*direction,-limits[i],limits[i])},n=cost(q);if(n<winScore){winner=q;winScore=n;}}
        if(winner!==p){p=winner;score=winScore;improved=true;}
      }
      if(!improved)break;
    }
    if(score<bestCost){best=p;bestCost=score;}
  }
  const contact=pixelContact(best,side);return{pose:best,contact,error:Math.hypot(contact.x-target.x,contact.y-target.y)};
}
export function propAtGrip(grip,{point={x:0,y:0},rotation=0,scale=1,angleOffset=0,followAngle=false}={}){
  const a=(rotation+(followAngle?grip.angle+angleOffset:0))*rad,c=Math.cos(a),s=Math.sin(a);
  return{x:grip.x-scale*(point.x*c-point.y*s),y:grip.y-scale*(point.x*s+point.y*c),rotation:a/rad,scale};
}
export function routePoint(route,t){
  const lengths=route.slice(1).map((p,i)=>Math.hypot(p[0]-route[i][0],p[1]-route[i][1]));let remaining=clamp(t,0,1)*lengths.reduce((a,b)=>a+b,0);
  for(let i=0;i<lengths.length;i++){if(remaining<=lengths[i]||i===lengths.length-1){const a=route[i],b=route[i+1],u=clamp(remaining/lengths[i],0,1);return{x:a[0]+(b[0]-a[0])*u,y:a[1]+(b[1]-a[1])*u,rotation:Math.atan2(b[1]-a[1],b[0]-a[0])/rad};}remaining-=lengths[i];}
}
export function smoothstep(t){return t*t*t*(t*(t*6-15)+10);}
