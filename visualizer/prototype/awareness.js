/** Rendering only. The caller owns facts, elapsed simulation time, and props. */
const views = ['front', 'left', 'right', 'working', 'thinking'];
const profiles = {
  pixel:  {eye:38, lead:85, turn:190, glance:[4.4,9.6], hold:[550,970], tilt:3.1, pen:14, quiet:.96},
  nexus:  {eye:58, lead:140, turn:285, glance:[6.5,13.8], hold:[800,1400], tilt:1.5, pen:7, quiet:1.12},
  atlas:  {eye:31, lead:52, turn:145, glance:[5.2,11.8], hold:[500,920], tilt:0, pen:8, quiet:.95},
  aureus: {eye:70, lead:145, turn:310, glance:[8.4,16.2], hold:[900,1500], tilt:.8, pen:4, quiet:1.25}
};
const events = {
  intake:{priority:3,hold:900, cooldown:460},
  director:{priority:2,hold:720, cooldown:1350},
  consultation:{priority:3,hold:1500, cooldown:1350},
  continuity:{priority:1,hold:570, cooldown:1500}
};
const clamp = (value, min, max) => Math.max(min, Math.min(max, value));
const validPoint = p => p && Number.isFinite(p.x) && Number.isFinite(p.y);
const smooth = t => t*t*(3-2*t);
const oneView = view => ({[view]:1});
const limit = n => clamp(Number.isFinite(n) ? n : 0, -1, 1);

function seededRandom(seed) {
  let n = 2166136261;
  for (const c of String(seed)) n = Math.imul(n ^ c.charCodeAt(0),16777619);
  return () => {
    n = (n + 0x6d2b79f5) >>> 0;
    let h = Math.imul(n ^ (n >>> 15), n | 1);
    h ^= h + Math.imul(h ^ (h >>> 7), h | 61);
    return ((h ^ (h >>> 14)) >>> 0) / 4294967296;
  };
}

// x/y are the eye center in scene units; xx/xy and yx/yy are the local
// right and down axes in those same units. Remove body rotation and shear
// before normalizing the sightline. This works in either fixed-camera room.
export function eyeFrameAt(matrix, x, y) {
  const {a,b,c,d,e,f} = matrix;
  const w = Math.hypot(a,b), h = Math.hypot(c,d);
  return {x:a*x+c*y+e,y:b*x+d*y+f,xx:a/w,xy:b/w,yx:c/h,yy:d/h};
}
function lookAt(point, frame) {
  if (!validPoint(point) || !validPoint(frame)) return null;
  const {xx,xy,yx,yy} = frame, det = xx*yy - xy*yx;
  if (!Number.isFinite(det) || Math.abs(det)<.01) return null;
  const dx=point.x-frame.x, dy=point.y-frame.y;
  const x=(yy*dx-yx*dy)/det, y=(xx*dy-xy*dx)/det;
  // Soft saturation retains tracking even near the far tube entrances.
  return {x:x/Math.hypot(x,215), y:y/Math.hypot(y,170)};
}

/** Atlas's center is (571.5,361.5). The 97 px optic has a 41 px blue
 * radius. The aperture is about 149 x 92 there; its narrower curved ends
 * take less vertical travel. The dark carrier rim can pass behind the lip.
 * Preserve the central pupil and visible blue ring throughout the sweep. */
export function atlasTravel(weights, gazeX, gazeY) {
  const side=limit((weights?.right||0)-(weights?.left||0));
  const down=clamp((weights?.working||0)+(weights?.thinking||0),0,1);
  const x=30*(.48*side+(1-.48*Math.abs(side))*limit(gazeX));
  const y=(11-3*Math.abs(x)/30)*(.40*down+(1-.40*down)*limit(gazeY));
  return {x,y};
}

const atlasExpressions = Object.freeze({
  neutral: {x:0, y:0, scale:1},
  focused: {x:0, y:0, scale:.94},
  curious: {x:5, y:-3, scale:1.02},
  happy: {x:0, y:0, scale:1.05},
  concerned: {x:0, y:4, scale:.9},
  sleepy: {x:0, y:6, scale:.91},
  surprised: {x:0, y:0, scale:1.12},
  delighted: {x:0, y:-2, scale:1.08},
  determined: {x:0, y:2, scale:.87},
  wake: {x:0, y:-5, scale:1.1}
});

/** Expression offsets share the fixed aperture with deliberate gaze and music motion. */
export function atlasOpticPose({weights,gazeX,gazeY,expression,headBob,blink}={}) {
  const shape=Object.hasOwn(atlasExpressions,expression)?atlasExpressions[expression]:atlasExpressions.neutral;
  const gaze=atlasTravel(weights,gazeX,gazeY);
  const x=clamp(gaze.x+shape.x,-30,30);
  const travelY=11-3*Math.abs(x)/30;
  // Leave the central blue core clear at the narrow ends of the aperture.
  const coreLimit=Math.min(travelY,39.5-28*shape.scale);
  const bob=clamp(Number.isFinite(headBob)?headBob:0,0,1);
  const y=clamp(gaze.y+shape.y+(travelY-gaze.y)*.78*bob,-coreLimit,coreLimit);
  return {x,y,scale:shape.scale,lid:blink?'closed':expression==='sleepy'?'drowsy':'open'};
}

function setAttribute(node, name, value) {
  if (node.getAttribute(name)!==value) node.setAttribute(name,value);
}

// Standalone SVG renderers may lack CSS additive blending. Sum the same
// premultiplied pixels using SVG filter primitives, with a direct path for
// settled poses so the resting artwork retains its original rasterization.
function installFilterBlend({defs,parent,layers,id,bounds}) {
  const add=(host,tag,attrs)=>{
    const node=host.ownerDocument.createElementNS('http://www.w3.org/2000/svg',tag);
    for (const [key,value] of Object.entries(attrs)) node.setAttribute(key,value);
    return host.appendChild(node);
  };
  const x=Math.floor(bounds.x),y=Math.floor(bounds.y);
  const region={x:0,y:0,width:Math.ceil(bounds.x+bounds.width)-x,height:Math.ceil(bounds.y+bounds.height)-y};
  const output=add(parent,'g',{transform:'translate('+x+' '+y+')'});
  const filter=add(defs,'filter',{id,...region,filterUnits:'userSpaceOnUse','color-interpolation-filters':'sRGB'});
  for (const [index,[key,layer]] of Object.entries(layers).entries()) {
    const layerId=id+'-'+key;
    add(defs,'g',{id:layerId,transform:'translate('+(-x)+' '+(-y)+')'}).appendChild(layer);
    add(filter,'feImage',{href:'#'+layerId,result:index?'next':'sum'});
    if (index) add(filter,'feComposite',{in:'sum',in2:'next',operator:'arithmetic',k2:1,k3:1,result:'sum'});
  }
  const mix=add(output,'rect',{...region,filter:'url(#'+id+')'});
  const single=add(output,'use',{});
  return (active,view)=>{
    const blended=active.length>1;
    setAttribute(mix,'display',blended?'inline':'none');
    setAttribute(single,'display',blended?'none':'inline');
    if (!blended) setAttribute(single,'href','#'+id+'-'+(active[0]||view));
  };
}

/** Add weighted pose pixels inside an isolated head. Common solid interiors
 * stay solid and each unmatched contour fades with the pose that owns it. */
export function createViewBlend(options) {
  const {parent,layers}=options;
  let updateFilter;
  if (globalThis.CSS?.supports?.('mix-blend-mode','plus-lighter')) {
    parent.setAttribute('style','isolation:isolate');
    for (const layer of Object.values(layers)) layer.setAttribute('style','mix-blend-mode:plus-lighter');
  } else {
    updateFilter=installFilterBlend(options);
  }
  return (weights,view)=>{
    const values=weights||oneView(view),active=[];
    for (const [key,layer] of Object.entries(layers)) {
      const w=values[key]||0;
      setAttribute(layer,'display',w>0?'inline':'none');
      if (w>0) {
        setAttribute(layer,'opacity',w.toFixed(5));
        active.push(key);
      }
    }
    updateFilter?.(active,view);
  };
}

function mixView(from,to,t) {
  const out={};
  for (const view of views) {
    const weight=(from[view]||0)*(1-t)+(view===to?t:0);
    if (weight>.000001) out[view]=weight;
  }
  return out;
}

export function createAwareness({character='pixel',seed=0}={}) {
  const profile=profiles[character];
  if (!profile) throw new RangeError('Unknown character '+character);
  const random=seededRandom(character+'|'+seed);
  const range=([min,max])=>min+(max-min)*random();
  const idleRate=range([.91,1.09])/profile.quiet;
  const penAmplitude=profile.pen*range([.65,1])*(random()<.5?-1:1);
  const seen=new Set(), lastEvent=new Map();
  let now=0, reaction=null, acting=null, nextAct=null, nextBlink=null, blinkUntil=0;
  let eyeX=0, eyeY=0, weights=null, turn=null, facing=null, twist=0;
  let firstWorking=true;
  function settle() {
    reaction=acting=turn=null;
    nextAct=nextBlink=null;
    blinkUntil=0;
    eyeX=eyeY=twist=0;
    weights=facing=null;
    firstWorking=true;
  }
  function reset() {
    settle(); now=0; seen.clear(); lastEvent.clear();
  }
  function observe({id,kind,point}={}) {
    if (typeof id!=='string' || !id || !Object.hasOwn(events,kind) || !validPoint(point) || seen.has(id)) return false;
    seen.add(id);
    const config=events[kind];
    if (now-(lastEvent.get(kind)??-Infinity)<config.cooldown) return false;
    if (reaction && now<reaction.until && events[reaction.kind].priority>config.priority) return false;
    lastEvent.set(kind,now);
    reaction={kind,point:{x:point.x,y:point.y},start:now,until:now+config.hold};
    acting=null;
    return true;
  }
  function headTurn(view,baseView) {
    if (!weights) { facing=baseView; weights=oneView(baseView); }
    if (facing!==view) {
      turn={start:now,from:weights,viaFront:facing!=='front'&&view!=='front'};
      facing=view;
    }
    if (!turn) return weights;
    const progress=clamp((now-turn.start-profile.lead)/profile.turn,0,1);
    if (turn.viaFront) {
      // The neutral frontal art supplies movable eyes on the way between
      // the fixed side/down photographs. Never rotate the hands or torso.
      weights=progress<.5 ? mixView(turn.from,'front',smooth(2*progress))
        : mixView(oneView('front'),view,smooth(2*progress-1));
    } else weights=mixView(turn.from,view,smooth(progress));
    if (progress===1) turn=null;
    return weights;
  }
  function penAngleAt(progress) {
    if (!Number.isFinite(progress) || progress<=0 || progress>=1) return 0;
    return penAmplitude*Math.sin(2*Math.PI*progress)*Math.sin(Math.PI*progress)**2;
  }
  function sample({dtMs=0,base={},target=null,eyeFrame,working=false,cosmetic=true,reducedMotion=false,penHeld=false,penClear=false,penProgress=null}={}) {
    const result={pose:{},label:null,penAngle:0,cue:null};
    if (reducedMotion) { settle(); return result; }
    const dt=clamp(Number.isFinite(dtMs)?dtMs:0,0,100);
    now+=dt;
    const baseView=views.includes(base.view)?base.view:'front';
    if (reaction && now>=reaction.until) reaction=null;
    if (!working || !cosmetic) {
      acting=null; nextAct=nextBlink=null; blinkUntil=0; firstWorking=true;
    } else {
      if (nextAct===null) {
        const delay=range(profile.glance)*1000;
        nextAct=now+(firstWorking?delay*.38:delay);
        firstWorking=false;
      }
      if (nextBlink===null) nextBlink=now+range([2900,6800])*profile.quiet;
      if (now>=nextBlink) { blinkUntil=now+range([95,145]); nextBlink=now+range([2900,6800])*profile.quiet; }
      if (acting && now>=acting.until) acting=null;
      if (!reaction && now>=nextAct) {
        const duration=range(profile.hold);
        const kind=penHeld && penClear && !Number.isFinite(penProgress)?'pen-adjust':random()<.58?'look-up':'thinking';
        acting={kind,start:now,until:now+duration,duration,direction:random()<.5?-1:1};
        nextAct=now+duration+1000*range(profile.glance);
        if (kind==='thinking') result.cue='hum';
      }
    }

    let view=views.includes(target?.view)?target.view:baseView;
    let gaze=lookAt(target,eyeFrame)||{x:limit(base.gazeX),y:limit(base.gazeY)};
    let tilt=0;
    const contact=(character==='pixel'||character==='nexus') && validPoint(target) && validPoint(eyeFrame) && target.contact;
    if (contact) {
      const dx=target.x-eyeFrame.x, dy=target.y-eyeFrame.y;
      // Use the registered down-facing art when the sheet is under the chin.
      // A side view pitches toward a low target and lifts toward a high one.
      const side=contact==='right'?1:contact==='left'?-1:dx/Math.hypot(dx,45);
      view=contact==='sheet'&&dy>Math.abs(dx)*1.4?'working':side<0?'left':'right';
      const pitch=side*gaze.y*(character==='pixel'?11:12);
      // In the down-facing portrait it is the chin, below the pivoting face,
      // that should point toward the fingertips. Counter the torso's roll.
      tilt=view==='working'?clamp(-pitch-(base.lean||0),-12,12):pitch;
    } else if (reaction) {
      result.label=reaction.kind;
      gaze=lookAt(reaction.point,eyeFrame)||gaze;
      view=gaze.x<-.13?'left':gaze.x>.13?'right':'front';
      tilt=gaze.x*profile.tilt*.75;
      if (reaction.kind==='consultation') {
        const progress=(now-reaction.start)/(reaction.until-reaction.start);
        tilt+=profile.tilt*.7*Math.sin(Math.PI*clamp((progress-.38)/.48,0,1))**2;
      }
    } else if (acting) {
      result.label=acting.kind;
      const u=clamp((now-acting.start)/acting.duration,0,1);
      const envelope=Math.sin(Math.PI*u)**2;
      if (acting.kind==='pen-adjust') {
        if (penHeld && penClear) result.penAngle=profile.pen*Math.sin(2*Math.PI*u)*envelope;
        else { acting=null; result.label=null; }
      } else {
        view='front';
        gaze={x:acting.direction*(acting.kind==='thinking'?.48:.22),y:acting.kind==='thinking'?-.57:-.87};
        tilt=profile.tilt*envelope*acting.direction;
      }
    }
    // The choreography can allot a measured nib-clear interval. It only
    // lends rotation around the already-owned grip. At either contact end
    // the original prop transform is exact, regardless of scheduling.
    if (working && cosmetic && penHeld && penClear && Number.isFinite(penProgress)) {
      result.penAngle=penAngleAt(penProgress);
      result.label??='pen-adjust';
    }
    const alpha=-Math.expm1(-dt/profile.eye);
    eyeX+=(gaze.x-eyeX)*alpha; eyeY+=(gaze.y-eyeY)*alpha;
    twist+=(tilt-twist)*(-Math.expm1(-dt/(profile.eye*2)));
    result.pose={viewWeights:headTurn(view,baseView),gazeX:eyeX,gazeY:eyeY,tilt:contact?twist:(base.tilt||0)+twist};
    if (contact) result.pose.view=view;
    if (working && cosmetic && now<blinkUntil && !reaction) result.pose.blink=true;
    return result;
  }
  return {observe,sample,reset,penAngleAt,idleSeconds:seconds=>Math.max(0,seconds)*idleRate};
}

// Move a small patch of the original photograph behind the stationary socket.
// At center leave only the original source visible, including its native edges.
export function installEyePatches({defs,parent,id,imageId,draw,ellipses,travel}) {
  const svg=(p,tag,attrs)=>{
    const e=p.ownerDocument.createElementNS('http://www.w3.org/2000/svg',tag);
    for(const [k,v] of Object.entries(attrs)) e.setAttribute(k,v);
    p.appendChild(e); return e;
  };
  const clip=svg(defs,'clipPath',{id,clipPathUnits:'userSpaceOnUse'});
  for(const [cx,cy,rx,ry] of ellipses) svg(clip,'ellipse',{cx,cy,rx,ry});
  const window=svg(parent,'g',{'clip-path':'url(#'+id+')',display:'none'});
  const patch=svg(window,'g',{});
  if (draw) draw(patch);
  else svg(patch,'use',{href:'#'+imageId});
  let lastX,lastY;
  return (gazeX,gazeY)=>{
    const x=limit(gazeX)*travel[0], y=limit(gazeY)*travel[1];
    if (x===lastX && y===lastY) return;
    lastX=x; lastY=y;
    window.setAttribute('display',x||y?'inline':'none');
    patch.setAttribute('transform','translate('+x.toFixed(3)+' '+y.toFixed(3)+')');
  };
}
