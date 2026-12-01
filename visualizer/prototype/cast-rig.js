import { createPixelRig } from './pixel-rig.js';
import {atlasOpticPose, eyeFrameAt, installEyePatches, createViewBlend} from './awareness.js';
import {installCastFingers,installSeatedSupport} from './cinematic-rig.js';
import registration from './cast-registration.json' with {type:'json'};
import {mountHeadAttachment} from './worker-attachments.mjs';
import {liftShoulderKeepingWrist} from './worker-groove.mjs';

const SVG = 'http://www.w3.org/2000/svg';
const SIDES = ['left', 'right'];
const FRONT_FACES = ['neutral', 'focused', 'curious', 'happy', 'concerned', 'sleepy', 'wake'];
const HEAD_VIEWS = ['left', 'right', 'working', 'thinking'];
const DEG = 180 / Math.PI;
// The straight tabletop span in scene.js's desk mask, between the fixtures.
const FLAT_TABLETOP = {left:451,right:1039,top:530,bottom:865};
let nextInstance = 0;

export const CAST_CAPABILITIES = Object.freeze({
  nexus: { expressions: true, gaze: true, blink: true, tilt: true, views: true,
    description: 'Coordinated silver face and registered head views.' },
  atlas: { expressions: true, gaze: true, blink: true, tilt: false, views: true,
    description: 'Blue optic travels within the fixed opening in the sphere.' },
  aureus: { expressions: false, gaze: true, blink: true, tilt: true, views: true,
    description: 'Brass mesh optics track within the sockets. Direction poses use a fixed-view neck approximation.' }
});

function element(parent, type, attrs = {}) {
  const e = document.createElementNS(SVG, type);
  for (const [key,value] of Object.entries(attrs)) e.setAttribute(key, value);
  if (parent) parent.append(e);
  return e;
}

function transform(node, m) {
  node.setAttribute('transform', 'matrix(' + [m.a,m.b,m.c,m.d,m.e,m.f].join(' ') + ')');
}

function project(m, [x,y]) {
  const p = m.transformPoint({x,y});
  return {x:p.x,y:p.y};
}

function distance(a,b) { return Math.hypot(b[0]-a[0],b[1]-a[1]); }

function placeLink(node, a, b, from, to, thickness) {
  const dx=to.x-from.x, dy=to.y-from.y;
  const original = Math.atan2(b[1]-a[1],b[0]-a[0]) * DEG;
  // Only the longitudinal dimension can extend; the metal retains its thickness.
  const m = new DOMMatrix().translate(from.x,from.y).rotate(Math.atan2(dy,dx)*DEG)
    .scale(Math.hypot(dx,dy)/distance(a,b), thickness).rotate(-original).translate(-a[0],-a[1]);
  transform(node,m);
}

function elbowBetween(shoulder, wrist, upper, lower, side, inwardAmount = 0, bendReserve = 0, outwardAmount = 0, exactBranch = null) {
  const dx=wrist.x-shoulder.x, dy=wrist.y-shoulder.y;
  const d=Math.max(.0001,Math.hypot(dx,dy));
  // A fixed-view source cannot articulate perspective and depth. Long reaches
  // extend the links just enough to retain actual grip registration. Short
  // reaches foreshorten the longer bone and keep the joint inside both ends.
  const stretch=Math.max(1,d/(upper+lower)*(exactBranch===null?1.001+bendReserve:1));
  const a=Math.min(upper*stretch,lower*stretch+d*.97);
  const b=Math.min(lower*stretch,a+d*.97);
  const along=(a*a-b*b+d*d)/(2*d);
  // Turning the elbow through depth foreshortens its projected bend.
  const swivel=exactBranch===null?Math.cos(Math.PI*inwardAmount):exactBranch;
  const branch=side==='right'?1-2*Math.max(0,Math.min(1,outwardAmount)):1;
  const across=Math.sqrt(Math.max(0,a*a-along*along))*(side==='left'?1:-1)*branch*swivel;
  return { x:shoulder.x+(along*dx-across*dy)/d, y:shoulder.y+(along*dy+across*dx)/d, stretch };
}

function drawBearing(group, x, y, radius, fill) {
  return element(group,'circle',{cx:x,cy:y,r:radius,fill,stroke:'#323338','stroke-width':1.0});
}

/**
 * Install the selected additional cast member. The common chair and contact
 * frame come directly from the Pixel rig. Only its chair is mounted on screen.
 * The cast supplies all visible body, face, optic, arm, palm and finger pixels.
 */
export function instantiateCastRig(character, {chairLayer,bodyLayer,armLayer,assetBase='../assets/',idPrefix='cast'}) {
  const spec=registration.characters[character];
  if (!spec) throw new RangeError('Unknown cast member: '+character);
  const uid=idPrefix+'-'+character+'-'+(++nextInstance);
  const detachedBody=element(null,'g'), detachedArms=element(null,'g');
  const driver=createPixelRig({chairLayer,bodyLayer:detachedBody,armLayer:detachedArms,assetBase,idPrefix:uid+'-chair'});
  const body=element(bodyLayer,'g',{'data-cast':character,'pointer-events':'none'});
  const defs=element(body,'defs');
  const base=new URL(assetBase.replace(/\/?$/, '/'),document.baseURI);
  element(defs,'image',{id:uid+'-sheet',width:spec.atlas.width,height:spec.atlas.height,
    href:new URL('continuation-20261127/cast-and-room/'+character+'-parts.png',base).href});
  const metal=element(defs,'radialGradient',{id:uid+'-metal',cx:'.34',cy:'.26',r:'.82'});
  const colors=character==='aureus'?['#c3aa70','#705b31','#1d1912']:['#bdc3c6','#666963','#191b1e'];
  for(const [i,offset] of ['0','.44','1'].entries()) element(metal,'stop',{offset,'stop-color':colors[i]});
  const metalFill='url(#'+uid+'-metal)';

  function sprite(parent,key) {
    const [x,y,w,h,sx,sy]=spec.atlas.sprites[key];
    const e=element(parent,'svg', {x:sx,y:sy,width:w,height:h,viewBox:[x,y,w,h].join(' '),
      overflow:'hidden','data-sprite':key});
    element(e,'use',{href:'#'+uid+'-sheet'});
    return e;
  }

  const rearUpper=element(body,'g',{'data-cast-part':'rear-upper-arms'});
  const steadyLap=character==='aureus'?element(body,'g'):null;
  const trunk=element(body,'g',{'data-cast-part':'seated-body'});
  installSeatedSupport({character,trunk,lapParent:steadyLap??trunk,defs,sprite,uid});
  const face=element(trunk,'g',{'data-cast-part':character==='atlas'?'optic':'head'});
  let updateFace,headMatrix=new DOMMatrix();
  if (character==='nexus') {
    const views=element(face,'g');
    const frontFace=element(views,'g');
    const view=element(frontFace,'svg',{overflow:'hidden'});
    element(view,'use',{href:'#'+uid+'-sheet'});
    const eyes=element(frontFace,'svg',{overflow:'hidden','data-cast-part':'gaze',display:'none'});
    element(eyes,'use',{href:'#'+uid+'-sheet'});
    const layers={front:frontFace}, trackers={};
    // Ellipses lie inside the photographed lid openings, in atlas registration
    // coordinates. Narrow travel on the downturned views keeps the lids intact.
    const sockets={
      left:[[434,122,9,4],[519,120,10,4]],
      right:[[508,124,10,4],[587,123,9,4]],
      working:[[465,156,9,3],[544,156,9,3]],
      thinking:[[465,157,9,3],[544,157,9,3]]
    };
    for(const key of HEAD_VIEWS){
      const layer=element(views,'g',{display:'none'});
      sprite(layer,key);
      trackers[key]=installEyePatches({defs,parent:layer,id:uid+'-nexus-'+key+'-sockets',draw:p=>sprite(p,key),
        ellipses:sockets[key],travel:[2,1]});
      layers[key]=layer;
    }
    const paintViews=createViewBlend({defs,parent:views,layers,id:uid+'-head-blend',
      bounds:{x:400,y:0,width:210,height:310}});
    let currentKey, currentPatch;
    updateFace=pose=>{
      const weights=pose.viewWeights||{[pose.view]:1};
      paintViews(weights,pose.view);
      for(const [viewName,track] of Object.entries(trackers)){
        if(weights[viewName]) track(pose.gazeX,pose.gazeY);
      }
      const expression={surprised:'wake',delighted:'happy',determined:'focused'}[pose.expression]??pose.expression;
      const key=pose.blink?'blink':FRONT_FACES.includes(expression)?expression:'neutral';
      frontFace.setAttribute('data-expression',pose.expression);
      frontFace.setAttribute('transform',pose.expression==='surprised'?'translate(0 -2)':'translate(0 0)');
      if(key!==currentKey){
        const [x,y,w,h,sx,sy]=spec.atlas.sprites[key];
        for(const [k,v] of Object.entries({x:sx,y:sy,width:w,height:h,viewBox:[x,y,w,h].join(' '),'data-face':key})) view.setAttribute(k,v);
        currentKey=key;
      }
      const depth=Math.max(Math.abs(pose.gazeX),Math.abs(pose.gazeY));
      const hasGaze=FRONT_FACES.includes(key)&&depth>.01;
      eyes.setAttribute('display',hasGaze?'inline':'none');
      if(hasGaze){
        const direction=Math.abs(pose.gazeX)>=Math.abs(pose.gazeY)?(pose.gazeX<0?'left':'right'):(pose.gazeY<0?'up':'down');
        const patch=key+'-'+direction;
        if(patch!==currentPatch){
          const [x,y,w,h,sx,sy]=spec.atlas.sprites[patch];
          for(const [k,v] of Object.entries({x:sx,y:sy,width:w,height:h,viewBox:[x,y,w,h].join(' ')}))eyes.setAttribute(k,v);
          currentPatch=patch;
        }
        eyes.setAttribute('opacity',Math.min(depth,1));
      }
      headMatrix=new DOMMatrix().translate(0,pose.headBob*7).translate(...spec.neck).rotate(pose.tilt+pose.headBob*.7).translate(-spec.neck[0],-spec.neck[1]);
      transform(face,headMatrix);
    };
  } else if (character==='atlas') {
    // The photographic white shell and black rim remain fixed. Only pixels
    // inside the machined opening can move. Keep the original brass lens ring.
    const aperture='M495 311 Q570 300 649 312 Q666 354 654 398 L646 412 Q573 422 492 410 Q474 360 495 311Z';
    element(face,'path',{d:aperture,fill:'#171a1d',stroke:'#777977','stroke-width':3.2});
    const clip=element(defs,'clipPath',{id:uid+'-aperture'});
    element(clip,'path',{d:aperture});
    const recess=element(face,'g',{'clip-path':'url(#'+uid+'-aperture)'});
    element(recess,'path',{d:aperture,fill:'#171a1d'});
    for(const x of [518,531,612,626]) element(recess,'path',{d:'M'+x+' 313q-12 51 1 95',fill:'none',stroke:'#474341','stroke-width':2});
    const carrier=element(recess,'g',{'data-cast-part':'moving-lens'});
    element(carrier,'ellipse',{cx:572,cy:361,rx:56,ry:54,fill:metalFill,stroke:'#26221b','stroke-width':2});
    sprite(carrier,'optic');
    const shutter=element(recess,'path',{d:'M470 295H670V360Q572 371 470 360ZM470 425H670V369Q572 359 470 369Z',fill:'#393b3a'});
    const drowsyLid=element(recess,'path',{d:'M470 295H670V347Q572 373 470 347Z',fill:'#393b3a',stroke:'#777977','stroke-width':1.4});
    updateFace=pose=>{
      // The shell has no separate head. Only the mounted lens and lids perform.
      const {x,y,scale,lid}=atlasOpticPose({
        weights:pose.viewWeights||{[pose.view]:1},gazeX:pose.gazeX,gazeY:pose.gazeY,
        expression:pose.expression,headBob:pose.headBob,blink:pose.blink
      });
      carrier.setAttribute('transform','translate('+x.toFixed(3)+' '+y.toFixed(3)+') translate(572 361) scale('+scale+') translate(-572 -361)');
      face.setAttribute('data-expression',pose.expression);
      shutter.setAttribute('display',lid==='closed'?'inline':'none');
      drowsyLid.setAttribute('display',lid==='drowsy'?'inline':'none');
    };
  } else {
    sprite(face,'head');
    const track=installEyePatches({defs,parent:face,id:uid+'-gold-sockets',draw:p=>sprite(p,'head'),
      ellipses:[[257.5,119,10.8,11],[306.5,117.5,11,10.8]],travel:[2.35,1.65]});
    const dim=element(face,'g',{fill:'#242117',opacity:'.8'});
    for(const x of [258,308]) element(dim,'ellipse',{cx:x,cy:119,rx:11,ry:12});
    updateFace=pose=>{
      const weights=pose.viewWeights||{[pose.view]:1};
      const yaw=(weights.right||0)-(weights.left||0);
      const pitch=(weights.thinking||0)+.68*(weights.working||0);
      track(pose.gazeX,pose.gazeY);
      const [nx,ny]=spec.neck;
      const recline=Math.max(0,Math.min(1,pose.recline/18));
      // Keep the head rigid: remove the trunk's recline foreshortening at
      // the neck, then translate/tilt and allow only a subtle fixed-view yaw.
      const head=new DOMMatrix().translate(nx,ny).scale(1/(1-.026*recline),1/(1-.095*recline))
        .translate(0,4.7*pose.headBob).rotate(pose.tilt-.6*pose.headBob).translate(yaw*2,pitch*5).skewX(yaw*2).translate(-nx,-ny);
      headMatrix=head;transform(face,head);
      dim.setAttribute('display',pose.blink||pose.expression==='sleepy'?'inline':'none');
    };
  }

  const attachment=mountHeadAttachment(character==='atlas'?trunk:face,spec.scale);
  const attachmentPoints={
    nexus:{crown:{x:504,y:302-150/.54},mouth:{x:520,y:199}},
    atlas:{crown:{x:571,y:362-113/.52},mouth:{x:571,y:454}},
    aureus:{crown:{x:283,y:216-150/.81},mouth:{x:286,y:170}}
  }[character];
  const behind=element(body,'g',{'data-cast-part':'arms-behind'});
  const front=element(armLayer,'g',{'data-cast':character,'data-cast-part':'arms-front','pointer-events':'none'});
  const tabletopClip=character==='atlas'?element(defs,'clipPath',{
    id:uid+'-flat-tabletop',clipPathUnits:'userSpaceOnUse'
  }):null;
  if(tabletopClip){
    const {left,right,top,bottom}=FLAT_TABLETOP;
    element(tabletopClip,'rect',{x:left,y:top,width:right-left,height:bottom-top});
  }
  const arms={};
  for(const side of SIDES){
    const group=element(front,'g',{'data-arm':side});
    const splitUpper=character==='aureus'||character==='atlas';
    const upper=element(splitUpper?rearUpper:group,'g',{'data-cast-link':side+'-upper'});
    let tabletopUpper;
    if(tabletopClip){
      // Reuse the transformed link while its shoulder stays behind the shell.
      const upperId=uid+'-'+side+'-upper';
      upper.setAttribute('id',upperId);
      tabletopUpper=element(group,'g',{
        'data-cast-part':'tabletop-upper-link','clip-path':'url(#'+tabletopClip.id+')',display:'none'
      });
      element(tabletopUpper,'use',{href:'#'+upperId});
    }
    const fore=element(group,'g',{'data-cast-link':side+'-fore'}), palm=element(group,'g');
    const propLayer=element(group,'g',{'data-grip-layer':side});
    const [gripX,gripY]=spec[side][3];
    const fingers=element(group,'g',{'data-grip-origin':side,'data-grip-x':gripX,'data-grip-y':gripY});
    const curl=element(fingers,'g');
    const [s,e,w]=spec[side];
    drawBearing(upper,...s,character==='atlas'?11:18,metalFill);
    sprite(upper,side+'Upper');
    drawBearing(fore,...e,character==='atlas'?15:17,metalFill);
    sprite(fore,side+'Fore');
    drawBearing(palm,...w,character==='atlas'?15:13,metalFill);
    let setPalmThumb=null;
    if(character==='aureus'&&side==='right'){
      // His thumb is photographed on the palm sprite. Mask its actual outline
      // and pivot it at the basal joint while the four separate fingers fold.
      const thumbPath='M319 701 L322 674 L343 646 L362 635 L374 636 L380 644 L375 654 L358 674 L337 702Z';
      const thumbClip=element(defs,'clipPath',{id:uid+'-thumb-outline',clipPathUnits:'userSpaceOnUse'});
      element(thumbClip,'path',{d:thumbPath});
      const palmClip=element(defs,'clipPath',{id:uid+'-palm-outline',clipPathUnits:'userSpaceOnUse'});
      element(palmClip,'path',{d:'M320 590 H460 V710 H320Z '+thumbPath,'clip-rule':'evenodd'});
      const palmFace=element(palm,'g');
      sprite(palmFace,'rightPalm');
      const thumb=element(palm,'g',{display:'none','data-cast-thumb':'right'});
      drawBearing(thumb,365,649,8,metalFill);
      const articulation=element(thumb,'g');
      sprite(element(articulation,'g',{'clip-path':'url(#'+uid+'-thumb-outline)'}),'rightPalm');
      setPalmThumb=(mode,amount)=>{
        const raised=mode==='thumbs-up'&&amount>0, cylinder=mode==='popper'&&amount>0;
        thumb.setAttribute('display',raised||cylinder?'inline':'none');
        if(raised||cylinder){
          palmFace.setAttribute('clip-path','url(#'+uid+'-palm-outline)');
          const turn=(raised?98:-55)*amount;
          const foreshorten=cylinder?1-.29*amount:1;
          const padX=365+(cylinder?5*amount:0),padY=649-(cylinder?3*amount:0);
          articulation.setAttribute('transform',`translate(${padX} ${padY}) rotate(${turn}) scale(1 ${foreshorten}) translate(-365 -649)`);
        } else palmFace.removeAttribute('clip-path');
      };
    }else sprite(palm,side+'Palm');
    const setDigits=installCastFingers({character,side,curl,defs,sprite,uid,spec});
    arms[side]={group,upper,tabletopUpper,fore,palm,propLayer,fingers,curl,setDigits,setPalmThumb};
  }

  const pose={lean:0,recline:0,tilt:0,gazeX:0,gazeY:0,view:'front',expression:'neutral',blink:false};
  const visibleGrips={};
  const supportsDecorativeReach=character==='nexus'||character==='aureus';
  const handScale=spec.scale*(character==='aureus'?.67:1);
  const linkScale=spec.scale*(character==='aureus'?.78:1);

  function handMatrix(side,grip,restAngle=0) {
    const [gx,gy]=spec[side][3];
    return new DOMMatrix().translate(grip.x,grip.y).rotate(grip.angle+restAngle)
      .scale(handScale).translate(-gx,-gy);
  }

  function armLengths(side) {
    const [shoulder,elbow,wrist]=spec[side];
    return [distance(shoulder,elbow)*linkScale,distance(elbow,wrist)*linkScale];
  }

  function solveDecorativeContact(side,target) {
    const shoulder=world[side+'Shoulder'];
    if(!SIDES.includes(side)||!shoulder||![target?.x,target?.y,target?.angle].every(Number.isFinite))return undefined;
    const wrist=project(handMatrix(side,target),spec[side][2]);
    const [upper,lower]=armLengths(side);
    const length=Math.hypot(wrist.x-shoulder.x,wrist.y-shoulder.y);
    return {contact:{x:target.x,y:target.y,angle:target.angle},
      error:Math.max(0,length-upper-lower,Math.abs(upper-lower)-length)};
  }
  const world={};
  let gazeFrame;
  const eyeCenter={nexus:[504,124],atlas:[571.5,361.5],aureus:[282,118]}[character];
  function setPose(next={}) {
    const {torsoSway=0,writingElbowRoom=0,hatElbowOutward=0,...driverPose}=next;
    Object.assign(pose,next);
    pose.headBob=Number.isFinite(next.headBob)?Math.max(0,Math.min(1,next.headBob)):0;
    pose.viewWeights=next.viewWeights||null;
    driver.setPose(driverPose);
    const canonical=driver.getAnchors();
    const seat=canonical.seat;
    const pitch=Math.max(0,Math.min(1,pose.recline/18));
    const [sx,sy]=spec.seat,[hx,hy]=spec.hinge;
    const bodyFrame=new DOMMatrix().translate(seat.x,seat.y).scale(spec.scale).translate(-sx,-sy)
      .translate(hx,hy).rotate(pose.lean).translate(-hx,-hy)
      .translate(sx,sy).scale(1-.026*pitch,1-.095*pitch).translate(-sx,-sy);
    const hinge=project(bodyFrame,spec.hinge);
    const swayedBody=torsoSway?new DOMMatrix().translate(hinge.x,hinge.y)
      .rotate(torsoSway).translate(-hinge.x,-hinge.y).multiply(bodyFrame):bodyFrame;
    // Atlas rides low at the desk, with arm arches retained above the shell.
    const visibleBody=character==='atlas'?swayedBody.translate(0,100):swayedBody;
    if(steadyLap)transform(steadyLap,bodyFrame);
    transform(trunk,visibleBody);
    updateFace(pose);
    attachment.update(visibleBody.multiply(headMatrix),attachmentPoints);
    gazeFrame=eyeFrameAt(visibleBody,...eyeCenter);
    world.seat=seat;world.sceneNeck=project(visibleBody,spec.neck);
    for (const side of SIDES) {
      const arm=arms[side];
      const requestedDepth=next[side+'ArmDepth']??next.armDepth;
      if(requestedDepth)pose[side+'ArmDepth']=requestedDepth;
      const depth=pose[side+'ArmDepth']==='behind'?behind:front;
      if(arm.group.parentNode!==depth)depth.append(arm.group);
      const [srcShoulder,srcElbow,srcWrist,srcGrip]=spec[side];
      const inward=side==='left'?1:-1;
      const shoulderSource=character==='aureus'?[srcShoulder[0]+inward*15,srcShoulder[1]]:srcShoulder;
      // Keep Atlas arches 40 px higher relative to its lowered shell.
      let shoulder=project(character==='atlas'?bodyFrame.translate(0,20):bodyFrame,shoulderSource);
      const socket=torsoSway?project(character==='atlas'?swayedBody.translate(0,20):swayedBody,shoulderSource):shoulder;
      // An omitted decorative contact always restores the ordinary work driver.
      const decorative=supportsDecorativeReach&&next[side+'Contact'];
      const grip=decorative||driver.getGripPose(side);
      const mode=pose[side+'Grip']??'open';
      const amount=mode==='open'?0:Math.min(1,Math.max(0,pose[side+'GripAmount']??1));
      const restWeight=mode==='open'?Math.max(0,1-(Math.abs(pose[side+'Shoulder']||0)+Math.abs(pose[side+'Elbow']||0)+Math.abs(pose[side+'Wrist']||0))/35):0;
      const restAngle=character==='aureus'&&!decorative?-inward*58*restWeight:0;
      const handFrame=handMatrix(side,grip,restAngle);
      const wrist=project(handFrame,srcWrist);
      const approvalRoll=character==='aureus'&&side==='right'&&mode==='thumbs-up'?80*amount:0;
      let visibleGrip={...grip,angle:grip.angle+restAngle};
      if(approvalRoll){
        // Roll the approving fist around the same wrist joint as the forearm.
        const [x,y]=srcWrist;
        handFrame.translateSelf(x,y).rotateSelf(approvalRoll).translateSelf(-x,-y);
        visibleGrip={...project(handFrame,srcGrip),angle:grip.angle+approvalRoll};
      }
      const [upper,lower]=armLengths(side);
      // C-3PO's relaxed elbows need a little more projected link length
      // to bend outward while the palms stay registered to the desk.
      // Ease it away with the resting pose; all held-object reaches retain
      // the original calibrated links and exact grip coordinates.
      const requestedScale=next[side+'CelebrationLinkScale']??(mode==='pistol'?next[side+'PistolLinkScale']:null);
      const celebrationScale=decorative&&Number.isFinite(requestedScale)?Math.min(1.15,Math.max(1,requestedScale)):null;
      const relaxedLength=celebrationScale??(character==='aureus'&&!decorative?1+.15*restWeight:1);
      const requestedInward=next[side+'ElbowInward'];
      const inwardAmount=(character==='atlas'||mode==='pistol')&&Number.isFinite(requestedInward)
        ?Math.max(0,Math.min(1,requestedInward)):0;
      // Atlas's high hat wrist nearly folds back to its upper socket. With
      // the original front-on projections, both elbow branches fold inward.
      // A party-only turn through camera depth shortens the upper projection
      // as it raises, without moving the socket, wrist, or hat contact.
      const atlasHatDepth=character==='atlas'&&side==='right'&&mode==='capsule'&&Number.isFinite(next.rightAtlasPartyHatDepth)
        ?Math.max(0,Math.min(1,next.rightAtlasPartyHatDepth)):0;
       // Sonny's long upper arm turns through the camera plane to keep the
       // blower elbow beside his shoulder rather than above his face.
       const blowerDepth=character==='nexus'&&side==='right'&&mode==='capsule'&&decorative&&Number.isFinite(next.rightBlowerDepth)
         ?Math.max(0,Math.min(1,next.rightBlowerDepth)):0;
       const projectedUpper=upper-Math.max(0,upper-lower)*atlasHatDepth-upper*.35*blowerDepth;
      // Bent writing poses keep their calibrated grip while the elbow has room to turn.
      const reserve=character==='nexus'?.04:character==='aureus'?.06:0;
      const branch=mode==='pistol'&&decorative&&[1,-1].includes(next[side+'PistolBranch'])?next[side+'PistolBranch']:null;
      let elbow=elbowBetween(shoulder,wrist,projectedUpper*relaxedLength,lower*relaxedLength,side,inwardAmount,
        reserve*Math.max(0,Math.min(1,writingElbowRoom)),side==='right'?hatElbowOutward:0,branch);
      const restDrop=character==='nexus'?Math.max(0,Math.min(8,next.shoulderRestDrop??0)):0;
      const lift=(next[side+'ShoulderLift']??0)-restDrop+shoulder.y-socket.y;
      const lifted=liftShoulderKeepingWrist(shoulder,elbow,wrist,lift,socket.x-shoulder.x);
      shoulder=lifted.shoulder;elbow={...elbow,...lifted.elbow};
      arm.group.setAttribute('data-shoulder-lift',lifted.lift.toFixed(4));
      visibleGrips[side]={...visibleGrip};
      placeLink(arm.upper,srcShoulder,srcElbow,shoulder,elbow,spec.scale);
      if(arm.tabletopUpper){
        const {left,right,top}=FLAT_TABLETOP;
        const overTabletop=depth===front&&shoulder.y<top&&elbow.y>=top&&elbow.x>left&&elbow.x<right;
        arm.tabletopUpper.setAttribute('display',overTabletop?'inline':'none');
      }
      placeLink(arm.fore,srcElbow,srcWrist,elbow,wrist,spec.scale);
      transform(arm.palm,handFrame);
      transform(arm.fingers,handFrame);
      const alternateHand=mode==='pistol'?Math.max(0,Math.min(1,(amount-.25)/.5)):0;
      arm.palm.setAttribute('opacity',1-alternateHand);
      arm.fingers.setAttribute('opacity',1-alternateHand);
      const [gx,gy]=srcGrip;
      const sonnyPen=character==='nexus'&&side==='right'&&mode==='pen';
      const bend=sonnyPen?.20:(character==='aureus'?{sheet:.16,pen:.25,capsule:.22,popper:.32,pistol:.32}:{sheet:.28,pen:.48,capsule:.38,popper:.27,pistol:.42})[mode]??0;
      // The opposed-digit salute is articulated at each knuckle; avoid
      // rotating its whole hand a second time around the contact origin.
      const knuckleTurn=mode==='thumbs-up'?0:amount*(side==='left'?-5:5);
      const curlFrame=new DOMMatrix().translate(gx,gy).rotate(knuckleTurn)
        .scale(1-.08*amount,1-bend*amount).translate(-gx,-gy);
      transform(arm.curl,curlFrame);
      arm.setDigits(mode,amount);
      arm.setPalmThumb?.(mode,amount);
      arm.group.setAttribute('data-grip-mode',mode);
      arm.group.setAttribute('data-link-extension',elbow.stretch.toFixed(3));
      world[side+'Shoulder']=shoulder;world[side+'Elbow']={x:elbow.x,y:elbow.y};world[side+'Wrist']=wrist;
      world[side+'Grip']={x:visibleGrip.x,y:visibleGrip.y};
      world[side+'Fingertip']=project(handFrame.multiply(curlFrame),[gx,gy+42]);
    }
  }
  setPose();
  return {
    setPose,getGazeFrame:()=>({...gazeFrame}),getGripPose:side=>visibleGrips[side]?{...visibleGrips[side]}:undefined,getGripLayer:side=>arms[side]?.propLayer,
    solveDecorativeContact:supportsDecorativeReach?solveDecorativeContact:undefined,
    getAttachments:()=>attachment.read(),
    getDecorativeArmGeometry:side=>supportsDecorativeReach?{lengths:armLengths(side),shoulder:{...world[side+'Shoulder']}}:null,
    getAnchors:()=>({neck:{x:spec.neck[0],y:spec.neck[1]},...structuredClone(world)}),
    destroy(){driver.destroy();body.remove();front.remove();}
  };
}
