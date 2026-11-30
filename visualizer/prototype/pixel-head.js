import {eyeFrameAt,installEyePatches,createViewBlend} from './awareness.js';
import {mountHeadAttachment} from './worker-attachments.mjs';

/* Pixel's five registered head views. Geometry is in the original raster pixels. */
const SVG = 'http://www.w3.org/2000/svg';
const FRONT_FILE = 'pixel-front-expression-study-v1.png';
const FRONT_NECK = [1544.5, 797];
const FRONT_WIDTH = 372;
const EYE_TARGET = [1544.5, 670];
let instanceCount = 0;

// Optical centers for the seven source cells. Keeping the same row datum preserves
// the intentionally raised curious eye and the dropped, sleepy pair.
const EYE_CELLS = {
  neutral: [231.5, 232.5], focused: [669.5, 232.5],
  curious: [1107.5, 232.5], happy: [1544.5, 232.5],
  concerned: [231.5, 669], sleepy: [669.5, 671], wake: [1107.5, 670],
  surprised: [1107.5,670], delighted:[1544.5,232.5], determined:[669.5,232.5]
};
const ANGLES = {
  left: {
    file: 'pixel-head-viewer-left-neutral-v2.png', size: [1086, 1448],
    leds: [[363,517,88,61],[585,516,88,61]],
    crop: [143, 60, 830, 779], neck: [542.5, 785], width: 821
  },
  right: {
    file: 'pixel-head-viewer-right-neutral-v2.png', size: [1086, 1448],
    leds: [[495,518,88,61],[717,518,84,61]],
    crop: [130, 69, 812, 756], neck: [544.5, 782], width: 791
  },
  working: {
    file: 'pixel-head-down-working-v1.png', size: [1055, 1491],
    leds: [[421,568,83,48],[633,568,83,48]],
    crop: [147, 64, 761, 738], neck: [527, 748], width: 751
  },
  thinking: {
    file: 'pixel-head-down-thinking-hard-v1.png', size: [1055, 1491],
    leds: [[424,574,83,40],[631,565,83,48]],
    crop: [145, 63, 764, 737], neck: [527, 748], width: 751
  }
};

// Trace of the lower-right cell, one source pixel inside its white matte.
const FRONT_OUTLINE =
  'M1534.5,474 1553,473.5 1554,474.5 1577,476.5 1607,484.5 1630,495.5 1652,510.5 1663.5,522 1688.5,558 1698.5,577 1700.5,585 1703,587.5 1708,589.5 1719.5,604 1726.5,621 1729.5,640 1729.5,658 1725.5,681 1718.5,696 1711.5,706 1705,711.5 1697,713.5 1686.5,728 1676,738.5 1665,747.5 1649,757.5 1620,770.5 1587,778.5 1585.5,780 1587,781.5 1597,786.5 1601.5,792 1602.5,798 1599.5,805 1595,808.5 1581,814.5 1557,818.5 1532,818.5 1531,817.5 1516,816.5 1501,812.5 1492,807.5 1486.5,800 1486.5,794 1491,787.5 1504.5,780 1503,778.5 1481,774.5 1453,764.5 1431,752.5 1416,741.5 1401.5,727 1392,713.5 1389,713.5 1378.5,707 1368.5,693 1362.5,677 1360.5,667 1360.5,656 1359.5,655 1360.5,635 1365.5,613 1375.5,596 1389.5,584 1391.5,576 1401.5,557 1427.5,519 1447,502.5 1477,486.5 1505,477.5 1523,474.5Z';

function svg(parent, name, attributes = {}) {
  const node = parent.ownerDocument.createElementNS(SVG, name);
  for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
  parent.appendChild(node);
  return node;
}

function clamp(value, min, max) {
  return Number.isFinite(value) ? Math.min(max, Math.max(min, value)) : 0;
}

/** Append one independently anchored Pixel head inside a parent SVG group. */
export function createPixelHead(parent, {
  assetBase = '../assets/', idPrefix = 'pixel-head', neck = { x: 543, y: 535 }, headWidth = 555
} = {}) {
  const id = String(idPrefix).replace(/[^a-zA-Z0-9_-]/g, '-') + '-' + (++instanceCount);
  const ref = name => 'url(#' + id + '-' + name + ')';
  const source = file => assetBase.replace(/\/?$/, '/') + 'generated-20261127/' + file;
  const host = svg(parent, 'g', { 'data-part': 'pixel-head', 'aria-hidden': 'true' });
  const defs = svg(host, 'defs');
  const silhouette = svg(defs, 'clipPath', { id: id + '-shell', clipPathUnits: 'userSpaceOnUse' });
  svg(silhouette, 'path', { d: FRONT_OUTLINE });
  const visor = svg(defs, 'clipPath', { id: id + '-visor', clipPathUnits: 'userSpaceOnUse' });
  svg(visor, 'path', {
    d: 'M1426 666 Q1428 599 1467 597 Q1482 596 1503 603 Q1545 617 1590 603 Q1623 592 1637 604 Q1662 622 1662 669 Q1662 735 1603 750 Q1545 767 1487 750 Q1430 738 1426 681Z'
  });
  const emission = svg(defs, 'filter', {
    id: id + '-emission', 'color-interpolation-filters': 'sRGB', filterUnits: 'userSpaceOnUse',
    x: -104, y: -58, width: 208, height: 116
  });
  // The sheet has a black visor. Gate alpha on blue-minus-red to lift the
  // photographed cyan LEDs and bloom while rejecting white/gold speculars.
  svg(emission, 'feColorMatrix', {
    type: 'matrix', values: '1 0 0 0 0   0 1 0 0 0   0 0 1 0 0   -8 0 8 0 -0.055'
  });
  const frontScale = headWidth / FRONT_WIDTH;
  const front = svg(host, 'g');
  const frontPaint = svg(front, 'g', {
    id: id + '-visor-front',
    transform: 'scale(' + frontScale + ') translate(' + (-FRONT_NECK[0]) + ' ' + (-FRONT_NECK[1]) + ')'
  });
  const frontImage = svg(frontPaint, 'image', {
    href: source(FRONT_FILE), width: 1774, height: 887, 'clip-path': ref('shell')
  });
  const eyeAperture = svg(frontPaint, 'g', { 'clip-path': ref('visor') });
  const eyeMotion = svg(eyeAperture, 'g');
  const eyeEmission = svg(eyeMotion, 'g', { filter: ref('emission') });
  const window = svg(eyeEmission, 'svg', { x: -104, y: -58, width: 208, height: 116, overflow: 'hidden' });
  svg(window, 'image', { href: frontImage.getAttribute('href'), width: 1774, height: 887 });

  // Use viewport crops for the angular images so the faint disconnected alpha
  // samples in their transparent canvas margins never enter the composition.
  const layers={front}, trackers={};
  const eyeCenters={front:{x:0,y:(EYE_TARGET[1]-FRONT_NECK[1])*frontScale}};
  for (const [key,a] of Object.entries(ANGLES)) {
    const layer=svg(host,'g',{display:'none'});
    const paint=svg(layer,'g',{id:id+'-visor-'+key,transform:'scale('+headWidth/a.width+') translate('+(-a.neck[0])+' '+(-a.neck[1])+')'});
    const [x,y,width,height]=a.crop;
    const [leftEye,rightEye]=a.leds;
    const scale=headWidth/a.width;
    eyeCenters[key]={x:((leftEye[0]+rightEye[0])/2-a.neck[0])*scale,
      y:((leftEye[1]+rightEye[1])/2-a.neck[1])*scale};
    const window=svg(paint,'svg',{x,y,width,height,viewBox:a.crop.join(' '),overflow:'hidden'});
    const imageId=id+'-'+key+'-image';
    svg(window,'image',{id:imageId,width:a.size[0],height:a.size[1],href:source(a.file)});
    trackers[key]=installEyePatches({defs,parent:window,id:id+'-'+key+'-leds',imageId,ellipses:a.leds,travel:[13,7]});
    layers[key]=layer;
  }
  const paintViews=createViewBlend({defs,parent:host,layers,id:id+'-blend',
    bounds:{x:-headWidth*.6,y:-headWidth,width:headWidth*1.2,height:headWidth*1.2}});
  // The silhouette may blend two registered heads. Within the visor keep
  // one authored eye pair so two raster emitters cannot occupy one socket.
  const visorFeather=svg(defs,'filter',{id:id+'-visor-feather',x:'-6%',y:'-12%',width:'112%',height:'124%'});
  svg(visorFeather,'feGaussianBlur',{stdDeviation:headWidth*.009});
  const sharedVisor=svg(defs,'mask',{id:id+'-shared-visor',maskUnits:'userSpaceOnUse',
    x:-headWidth*.38,y:-headWidth*.49,width:headWidth*.76,height:headWidth*.4});
  svg(sharedVisor,'rect',{x:-headWidth*.337,y:-headWidth*.447,width:headWidth*.674,height:headWidth*.313,
    rx:headWidth*.045,fill:'#fff',filter:ref('visor-feather')});
  const visorOwner=svg(host,'g',{'mask':ref('shared-visor'),display:'none','pointer-events':'none'});
  const visorPaint=svg(visorOwner,'use');
  let lastVisorOwner,lastVisorOffset;
  const state = { view: 'front', expression: 'neutral', tilt: 0, gazeX: 0, gazeY: 0, blink: false };
  const attachment=mountHeadAttachment(host,.48);
  let headMatrix=new DOMMatrix(),crown={x:0,y:-227/.48},mouthY=-56;
  const crownViews={front:{x:0,y:-227/.48},...Object.fromEntries(Object.entries(ANGLES).map(([key,a])=>[key,{x:0,y:(a.crop[1]-a.neck[1])*headWidth/a.width+10}]))};
  let lastCell;
  function setPose(pose = {}) {
    if (pose.view === 'front' || Object.hasOwn(ANGLES, pose.view)) state.view = pose.view;
    if (pose.expression === 'blink' || Object.hasOwn(EYE_CELLS, pose.expression)) state.expression = pose.expression;
    if ('tilt' in pose) state.tilt = clamp(pose.tilt, -12, 12);
    if ('gazeX' in pose) state.gazeX = clamp(pose.gazeX, -1, 1);
    if ('gazeY' in pose) state.gazeY = clamp(pose.gazeY, -1, 1);
    if ('blink' in pose) state.blink = Boolean(pose.blink);
    const bob = clamp(pose.headBob, 0, 1);
    // Rest settles the visor into the hand; the ordinary nod range stays unchanged.
    const headY=neck.y+bob*9+clamp(pose.idleHeadY,-4,4)+clamp(pose.restHeadDrop,0,12);
    const headAngle=state.tilt-bob*.8+clamp(pose.restHeadTilt,0,6);
    headMatrix=new DOMMatrix().translate(neck.x,headY).rotate(headAngle);
    host.setAttribute('transform', 'translate(' + neck.x + ' ' + headY + ') rotate(' + headAngle + ')');
    host.setAttribute('data-view', state.view);
    const weights=pose.viewWeights || {[state.view]:1};
    let total=0,crownX=0,crownY=0,mouthSum=0,eyeX=0,eyeY=0,dominant=state.view,maxWeight=0,activeViews=0;
    for(const [key,value] of Object.entries(weights)){
      const p=crownViews[key],w=clamp(value,0,1);
      if(!p||!w)continue;
      total+=w;crownX+=p.x*w;crownY+=p.y*w;mouthSum+=(key==='working'||key==='thinking'?-44:-56)*w;
      eyeX+=eyeCenters[key].x*w;eyeY+=eyeCenters[key].y*w;
      activeViews++;
      if(w>maxWeight){maxWeight=w;dominant=key;}
    }
    const visibleOwner=activeViews>1?dominant:null;
    if(lastVisorOwner!==visibleOwner){
      lastVisorOwner=visibleOwner;
      visorOwner.setAttribute('display',visibleOwner?'inline':'none');
      if(visibleOwner)visorPaint.setAttribute('href','#'+id+'-visor-'+visibleOwner);
    }
    if(visibleOwner){
      const center=eyeCenters[visibleOwner],x=eyeX/total-center.x,y=eyeY/total-center.y;
      const offset='translate('+x.toFixed(3)+' '+y.toFixed(3)+')';
      if(offset!==lastVisorOffset){
        lastVisorOffset=offset;
        visorPaint.setAttribute('transform',offset);
      }
    }
    crown=total?{x:crownX/total,y:crownY/total}:crownViews.front;
    mouthY=total?mouthSum/total:-56;
    paintViews(weights,state.view);
    for(const [key,track] of Object.entries(trackers)) {
      if(weights[key]) track(state.gazeX,state.gazeY);
    }
    if (!weights.front) return;
    const cellName = state.expression === 'blink' ? 'neutral' : state.expression;
    if (lastCell !== cellName) {
      const [cx, cy] = EYE_CELLS[cellName];
      window.setAttribute('viewBox', [cx - 104, cy - 58, 208, 116].join(' '));
      lastCell = cellName;
    }
    const closed = state.blink || state.expression === 'blink';
    const x = EYE_TARGET[0] + 10 * state.gazeX;
    const y = EYE_TARGET[1] + 7 * state.gazeY;
    const widen=state.expression==='surprised'?1.13:state.expression==='delighted'?1.06:1;
    const height=state.expression==='determined'?.83:widen;
    eyeMotion.setAttribute('transform', 'translate(' + x + ' ' + y + ') scale('+widen+' ' + (closed ? 0.09 : height) + ')');
    host.setAttribute('data-expression',state.expression);
    eyeMotion.setAttribute('opacity', closed ? '0.65' : cellName === 'sleepy' ? '0.76' : '1');
  }
  setPose();
  function getGazeFrame() {
    const root=parent.ownerSVGElement;
    const viewport=root?.getCTM?.(), body=parent.getCTM?.();
    if (!viewport || !body) return null;
    // The authored eye midpoint sits 127 source pixels above the neck.
    return eyeFrameAt(viewport.inverse().multiply(body),neck.x,neck.y-127*frontScale);
  }
  return {setPose,getGazeFrame,
    getAttachments(parentFrame){return attachment.update(parentFrame.multiply(headMatrix),{crown,mouth:{x:0,y:mouthY}});},
    destroy() { host.remove(); }};
}
