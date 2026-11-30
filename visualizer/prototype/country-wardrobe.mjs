import {cowboyHatSpec,mountCowboyHat} from './cowboy-hats.mjs';
import {planHatDressing,mountDressingClip} from './hat-dressing.mjs';
import {pixelContact,smoothstep} from './motion.js';

const duration=3200,seat=.62;
const clamp=t=>Math.max(0,Math.min(1,t));
const ramp=(t,a,b)=>smoothstep(clamp((t-a)/(b-a)));
const mix=(a,b,u)=>a+(b-a)*u;
const joints=['rightShoulder','rightElbow','rightWrist','lean','shiftX','recline'];
const emptyPose=Object.freeze({});
function brimPoint(matrix,brim){
  return {x:matrix.e+matrix.a*brim.x+matrix.c*brim.y,y:matrix.f+matrix.b*brim.x+matrix.d*brim.y};
}
function segment(points,u,keys){
  const pos=clamp(u)*(points.length-1),i=Math.min(points.length-2,Math.floor(pos));
  const w=smoothstep(pos-i);
  return Object.fromEntries(keys.map(k=>[k,mix(points[i][k]??0,points[i+1][k]??0,w)]));
}

// Bring the right hand around the outside of the face, then approach the
// material brim from above. Native contact rigs validate the entire path.
// Atlas drives its original fixed-length arm through three solved joint poses.
export function planBrimReach({character,basePose,attachments,brim,resolveContact}){
  const crown=attachments.crown,dock=brimPoint(attachments.head.matrix,brim);
  const rest=attachments.right.grip;
  if(character==='atlas'){
    const stops=[[crown.x+160,crown.y+175,150],[crown.x+160,crown.y+65,120],
      [crown.x+145,crown.y+18,90],[dock.x,dock.y,60]];
    const frames=[basePose];
    for(const [x,y,angle] of stops){
      const solved=resolveContact('right',{x,y,angle},basePose,{preferElbowOut:true});
      if(!solved?.pose||!(solved.error<=1.5))return null;
      frames.push(solved.pose);
    }
    // Once the wrist is oriented, refine the last fraction of a unit using
    // the actual grip point. The fixed arm links retain their physical length.
    const final=resolveContact('right',dock,frames.at(-1),{preferElbowOut:true});
    if(final?.pose&&final.error<1)frames[frames.length-1]=final.pose;
    return (lift)=>segment(frames,lift,joints);
  }
  const sonny=character==='nexus';
  const points=[rest,
    {x:crown.x+170,y:crown.y+(sonny?330:290),angle:sonny?90:100},
    {x:crown.x+(sonny?210:190),y:crown.y+(sonny?0:80),angle:sonny?80:145},
    {...dock,angle:sonny?-10:150}];
  for(let i=0;i<=30;i++){
    const target=segment(points,i/30,['x','y','angle']);
    if(!((resolveContact('right',target,basePose)?.error??Infinity)<=1.5))return null;
  }
  return (lift,current)=>{
    const target=segment(points,lift,['x','y','angle']);
    const follow=ramp(lift,2/3,1),now=brimPoint(current.head.matrix,brim);
    target.x+=(now.x-dock.x)*follow;target.y+=(now.y-dock.y)*follow;
    return {rightContact:target};
  };
}

function mount(node,parent,before=null){
  if(node.parentNode!==parent){
    if(before?.parentNode===parent)parent.insertBefore(node,before);
    else parent.append(node);
  }
}
function carry(node,contact,brim,matrix,fold){
  // The paint coordinates on the full brim meet the actual grip or fork. At
  // handoff this becomes exactly the head's normalized affine frame.
  const a=matrix.a*fold,b=matrix.b*fold,c=matrix.c,d=matrix.d;
  const x=contact.x-a*brim.x-c*brim.y,y=contact.y-b*brim.x-d*brim.y;
  node.setAttribute('transform','matrix('+[a,b,c,d,x,y].join(' ')+')');
}

export function createCountryWardrobe({scene}){
  let character=null,hat=null,clip=null,plan=null,frame=null;
  let progress=0,state='absent',owner=null,wanted=false,lastTime=null,retryAt=0,settleAfterWork=false,disposed=false;
  function dropTool(){clip?.remove();clip=null;}
  function cancel(){
    dropTool();hat?.remove();hat=null;plan=null;frame=null;
    character=null;progress=0;state='absent';owner=null;lastTime=null;retryAt=0;settleAfterWork=false;wanted=false;
  }
  function snapshot(){
    return {state,progress,owner,character,handling:state==='don'||state==='doff',pendingRemoval:state==='worn'&&!wanted};
  }
  function output(pose=emptyPose){return {state,handling:state==='don'||state==='doff',pose};}
  function begin(time,options){
    const {basePose,attachments,resolveContact}=options;
    const design=options.character,brim=cowboyHatSpec(design).brim;
    const next=design==='pixel'?planHatDressing({basePose,crown:attachments.crown,brim}):
      planBrimReach({character:design,basePose,attachments,brim,resolveContact});
    if(!next){retryAt=time+500;return false;}
    character=design;plan=next;lastTime=time;
    hat??=mountCowboyHat(scene.storageLayer,design);
    if(design==='pixel')clip=mountDressingClip(scene.storageLayer);
    return true;
  }
  function sample(time,options={}){
    const {blocked=false,canHandle=false,attachments}=options;
    if(disposed||blocked||!Number.isFinite(time)||!attachments?.head?.layer||!attachments.right?.layer||
        (character&&character!==options.character)||(lastTime!==null&&time<lastTime)){
      cancel();return output();
    }
    wanted=options.wanted===true;
    if(!canHandle){
      if(plan){
        if(progress>=seat){progress=1;state='worn';plan=null;frame=null;dropTool();}
        else cancel();
      }
      lastTime=null;settleAfterWork=true;return output();
    }
    // The first free frame after work may still expose the previous drawing's
    // leaned crown. Its ordinary render registers the newly settled grip/head.
    if(settleAfterWork){settleAfterWork=false;return output();}
    if(!plan){
      if((wanted&&state==='worn')||(!wanted&&state==='absent')||time<retryAt)return output();
      if(!begin(time,options))return output();
    }
    state=wanted?'don':'doff';
    const dt=time-lastTime;lastTime=time;
    progress=clamp(progress+(wanted?1:-1)*dt/duration);
    if(progress===0&&!wanted){cancel();return output();}
    if(progress===1&&wanted){state='worn';plan=null;frame=null;dropTool();lastTime=null;return output();}
    if(character==='pixel'){
      frame=plan.sample(.5*progress);
      return output(frame.pose);
    }
    const lift=ramp(progress,0,seat)*(1-ramp(progress,.68,1));
    const pose=plan(lift,attachments);
    // Keep the hat hand outboard throughout its raised path, then return to
    // the normal elbow branch as the arm comes back to rest.
    if(character==='nexus'||character==='aureus')pose.hatElbowOutward=ramp(lift,.02,.55);
    const grip=pose.rightContact??pixelContact(pose,'right');
    pose.rightArmDepth=grip.y>535?'behind':'front';
    pose.rightGrip='capsule';
    pose.rightGripAmount=ramp(lift,0,.12)*(1-ramp(progress,seat,.70));
    frame={lift,headOwned:progress>=seat};
    return output(pose);
  }
  function updateContacts(attachments){
    if(!hat)return;
    if(!attachments?.head?.layer||!attachments.right?.layer||attachments.character!==character){cancel();return;}
    const {head,right}=attachments,brim=hat.brim;
    if(state==='worn'&&owner==='head'&&hat.node.parentNode===head.layer&&hat.node.getAttribute('data-wardrobe-state')==='worn')return;
    const headOwned=state==='worn'||frame?.headOwned;
    const dock=brimPoint(head.matrix,brim);
    let contact=right.grip;
    if(clip&&frame){
      const registeredCrown={x:dock.x-brim.x,y:dock.y-brim.y};
      const placement=frame.placement(right.grip,registeredCrown);
      mount(clip.node,right.layer);clip.set(placement);contact=placement.tip;
    }
    if(headOwned){
      owner='head';mount(hat.node,head.layer);
      hat.node.setAttribute('transform','translate(0 0)');
    }else{
      owner='right';mount(hat.node,right.layer,clip?.node);
      const fold=mix(.22,1,ramp(frame?.lift??0,.18,.76));
      carry(hat.node,contact,brim,head.matrix,fold);
    }
    hat.node.setAttribute('display',progress>0?'inline':'none');
    hat.node.setAttribute('data-wardrobe-owner',owner);
    hat.node.setAttribute('data-wardrobe-state',state);
  }
  return {sample,updateContacts,cancel,snapshot,dispose(){disposed=true;cancel();}};
}
