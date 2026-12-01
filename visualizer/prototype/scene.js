import {drawStamp,drawStampInkPad,drawGenericForm,createImpression,STAMP_REST} from './mechanical-polish.mjs';
/** The recovered, chair-free room is the fixed camera for every scene layer. */
import {writingPenAngles} from './motion.js';
import {installSceneFinishing} from './scene-finishing.js';
const PIXEL_WRITING_ANGLE = writingPenAngles('pixel').barrel;
const SVG = 'http://www.w3.org/2000/svg';

// One fixed tray registration for every room and machine. The inner surface,
// near lip and complete silhouette serve different clipping/occlusion roles.
const trayPoints = [[270,548],[417,526],[496,581],[338,608],[270,566]].map(point=>Object.freeze(point));
const trayLip = [trayPoints[4],trayPoints[3],trayPoints[2],[499,597],[342,632],[327,629],[270,586]].map(point=>Object.freeze(point));
const polygon = points=>'M'+points.map(point=>point.join(' ')).join(' L')+'Z';
export const INTAKE_TRAY = Object.freeze({
  surfacePoints:Object.freeze(trayPoints),
  surfacePath:polygon(trayPoints),
  lipPath:polygon(trayLip),
  outlinePath:polygon([trayPoints[0],trayPoints[1],trayPoints[2],...trayLip.slice(3)]),
  rotation:Math.round(Math.atan2(trayPoints[1][1]-trayPoints[0][1],trayPoints[1][0]-trayPoints[0][0])*180/Math.PI*1e6)/1e6,
});
// The front lip rises 34 scene units over the tray's 157-unit width.
export const PENDING_PLATE = Object.freeze({ x: 351, y: 618, width: 141, height: 14, slope: -34 / 157 });
export const DISPATCH_PLATE = Object.freeze({ x: 1190, y: 522, width: 112, height: 23 });

export const SCENE_ANCHORS = Object.freeze({
  viewBox: [0, 0, 1536, 865],
  deskRear: { x: 768, y: 529 },
  lamp: { x: 390, y: 496 },
  intake: { x: 364, y: 577, rotation: INTAKE_TRAY.rotation },
  reading: { x: 645, y: 475 },
  writing: { x: 716, y: 630 },
  review: { x: 1033, y: 655 },
  localResult: { x: 810, y: 650 },
  capsuleStorage: { x: 894, y: 606 },
  capsuleDock: { x: 894, y: 606 },
  capsulePacking: { x: 818, y: 550 },
  capRest: { x: 796, y: 603 },
  outlet: { x: 1134, y: 480 },
  restingPen: { x: 816, y: 634, rotation: 131 },
  director: { x: 457, y: 64 },
  continuity: { x: 1078, y: 64 },
  intakeRoute: [[100,-55],[100,142],[107,216],[130,267],[171,308],[224,342],[262,380],[276,424]],
  outboundRoute: [[1134,480],[1160,459],[1175,427],[1202,386],[1250,353],[1312,322],[1371,286],[1407,241],[1427,192],[1434,141],[1434,-55]],
});

// Projection of page width and feed depth onto the shared output tray.
const TRAY_WIDTH = {x: .99, y: -.99 * 34 / 157};
const TRAY_DEPTH = {x: 1.02, y: .63};
const TRAY_FEED = 105;
const TRAY_STACK_LIMIT = 8;

export function intakeSheetPose(anchor, index=0, feed=1) {
  const layer=Math.min(index,TRAY_STACK_LIMIT-1);
  const depth=(feed-1)*TRAY_FEED;
  return {x:anchor.x+14+TRAY_DEPTH.x*depth+(layer%2)*.7,
    y:anchor.y-1+TRAY_DEPTH.y*depth-layer*1.15,rotation:0,tray:1};
}

// Return the left end of the winding edge in page-local coordinates.
export function getPaperRollContact(roll=0) {
  const n=Math.max(0,Math.min(1,Number(roll)||0));
  if(n===1)return {x:-25,y:0};
  const width=1-(1-62/132)*n*n*(3-2*n);
  return {x:(-56-10*n)*width+6,y:-32+32*n+4.5*Math.sin(Math.PI*n)};
}

function intakeSheetAxes(amount) {
  return [1+(TRAY_WIDTH.x-1)*amount,TRAY_WIDTH.y*amount,TRAY_DEPTH.x*amount,1+(TRAY_DEPTH.y-1)*amount];
}
export function projectIntakePoint({x,y}, amount=0) {
  const [a,b,c,d]=intakeSheetAxes(amount);
  return {x:a*x+c*y,y:b*x+d*y};
}

const ROOM_RASTER = 'recovered-20261127/bright-room-intake-role-panels.jpeg';
const DESK_PATH = 'M0 544 L126 529 L133 528 L133 509 Q134 451 171 441 L208 435 L211 423 L342 420 L350 428 Q421 427 440 470 Q449 490 451 530 L1039 530 L1038 482 Q1039 468 1057 460 L1100 441 Q1097 400 1113 374 Q1129 345 1152 342 Q1194 335 1227 364 Q1252 390 1248 434 L1264 428 L1269 439 L1265 457 Q1287 482 1301 533 L1455 531 L1536 542 L1536 865 L0 865 Z';
// Only the near-facing lips of these supports cross above supported objects.
const GLASS_SHELLS = [
  'M49 0 H157 L157 188 Q153 243 193 273 Q223 294 260 310 Q322 338 330 418 L223 426 Q218 384 150 350 Q72 312 60 238 Q55 207 54 179Z',
  'M1384 0 H1491 L1481 188 Q1484 255 1432 304 Q1400 340 1301 390 Q1267 407 1248 434 Q1253 377 1191 349 Q1163 336 1139 349 Q1160 302 1226 284 Q1343 251 1364 216 Q1381 195 1384 170Z',
];
const RIM_PATHS = [
  INTAKE_TRAY.lipPath,
  'M918 607 L929 604 L949 657 L951 692 L1136 692 L1138 653 L1146 646 L1154 657 L1153 710 L935 712 L928 673Z',
  // Near-facing brass lip of the outlet mouth. Repaint only the lip,
  // not the complete terminal or the opening that receives the capsule.
  'M1100 441 Q1097 400 1113 374 Q1129 345 1152 342 Q1194 335 1227 364 Q1252 390 1248 434 L1234 455 L1225 446 Q1239 410 1223 383 Q1205 354 1174 355 Q1146 354 1129 381 Q1112 406 1117 435Z',
  // Brass couplings occlude a capsule passing through either tube.
  'M46 156 Q94 143 158 152 L165 160 L165 176 Q113 190 45 180 L39 174 L40 160Z',
  'M1378 155 Q1429 143 1488 150 L1497 156 L1498 178 Q1441 189 1379 182 L1372 176 L1371 163Z',
  // The receiving terminal conceals the end of the incoming route.
  'M210 424 Q274 414 344 421 L351 427 L346 439 Q281 453 211 439Z',
  'M1039 483 Q1037 471 1049 465 L1105 441 L1107 448 L1051 475 L1050 505 L1169 513 L1173 481 L1227 455 L1229 459 L1184 486 L1181 516 L1170 524 L1046 518 Q1038 515 1039 507Z',
];

function node(parent, tag, attrs = {}, text) {
  const el = document.createElementNS(SVG, tag);
  for (const [key, value] of Object.entries(attrs)) el.setAttribute(key, String(value));
  if (text !== undefined) el.textContent = text;
  parent.append(el);
  return el;
}

function gradient(defs, id, stops, attrs = {}) {
  const g = node(defs, 'linearGradient', { id, ...attrs });
  for (const [offset, color] of stops) node(g, 'stop', { offset, 'stop-color': color });
}

function countText(value) {
  return Number.isSafeInteger(value) && value >= 0 ? String(value) : '—';
}

function positionProp(el, {visible, x, y, rotation = 0, scale = 1, tray = 0} = {}) {
  const show = visible && [x, y, rotation, scale].every(Number.isFinite) && scale > 0;
  el.setAttribute('display', show ? 'inline' : 'none');
  if (show) {
    const projection=tray? ` matrix(${intakeSheetAxes(tray).join(' ')} 0 0)`:'';
    el.setAttribute('transform', `translate(${x} ${y}) rotate(${rotation}) scale(${scale})${projection}`);
  }
}

/** Counter text is duplicated in the host's accessible text summary. */
function counter(parent, x, y, label, width, dark, brassFill) {
  const g = node(parent, 'g', {transform: 'translate(' + x + ' ' + y + ')'});
  node(g,'rect',{x:1,y:2,width,height:39,rx:5,fill:'#1d1711',opacity:'.35'});
  node(g,'rect',{width,height:38,rx:5,fill:brassFill,stroke:'#664325','stroke-width':1.3});
  node(g,'rect',{x:2.6,y:2.6,width:width-5.2,height:32.8,rx:3,fill:dark});
  node(g,'circle',{cx:7,cy:19,r:1.2,fill:'#b99466'});
  node(g,'text',{x:13,y:22.7,fill:'#f2e7d2','font-size':11.7,'font-weight':650,'letter-spacing':1.0},label);
  return node(g,'text',{x:width-11,y:26,fill:'#fff4da','text-anchor':'end','font-family':'Georgia, serif','font-size':22},'—');
}

function paintCount(el, value) {
  const str = countText(value);
  el.textContent = str;
  el.removeAttribute('textLength');
  if (str.length > 3) {
    el.setAttribute('textLength', '41');
    el.setAttribute('lengthAdjust', 'spacingAndGlyphs');
  }
}

function sign(parent, x, y, name) {
  const g=node(parent,'g',{transform:'translate('+x+' '+y+')',display:'none'});
  node(g,'rect',{x:-99,y:-35,width:198,height:70,rx:4,fill:'#153c33',opacity:'.8'});
  node(g,'path',{d:'M-81 -24 H81 M-81 24 H81',fill:'none',stroke:'#86c1a3','stroke-width':.75,opacity:.8});
  node(g,'text',{x:0,y:7,'text-anchor':'middle','font-family':'Georgia, serif','font-size':21,'letter-spacing':2,fill:'#dcf5c8'},name);
  return g;
}

function paperFace(parent, parchment, generic=false) {
  node(parent,'path',{d:'M-56 -31 L50 -31 L65 27 Q65 30 62 30 L-67 30Z',fill:'#493827',opacity:.24,transform:'translate(1 2)'});
  node(parent,'path',{d:'M-56 -31 L50 -31 L65 27 L-66 29Z',fill:parchment,stroke:'#ac9978','stroke-width':1.3});
  // The edges receive a warm reflected bounce. These details are wholly within
  // the existing sheet and leave the pinch and packed roll envelope unchanged.
  node(parent,'path',{d:'M-55 -30 H49 M-55 -27 L-64 27 M-62 28 L53 26',fill:'none',
    stroke:'#fffff0','stroke-width':.9,opacity:.76,'stroke-linecap':'round'});
  node(parent,'path',{d:'M55 19 L64 26 L53 27 Q56 24 55 19Z',fill:'#b6a37e',opacity:.21});
  node(parent,'path',{d:'M54.8 19.2 Q57 23 63 26.2',fill:'none',stroke:'#fff9de','stroke-width':.75,opacity:.85});
  if(generic)drawGenericForm(parent);
  else {
    node(parent,'path',{d:'M-47 -22 H-20 M-46 -17 H11',fill:'none',stroke:'#556463',
      'stroke-width':1.65,opacity:.67,'stroke-linecap':'round'});
    node(parent,'path',{d:'M-49 -9 H31 M-50 -2 H45 M-52 5 H38 M-53 12 H14 M-55 19 H-28',
      fill:'none',stroke:'#726f65','stroke-width':1.2,opacity:.59,'stroke-linecap':'round'});
    node(parent,'path',{d:'M-13 19 H4 M11 19 H21',stroke:'#726f65','stroke-width':.9,opacity:.43});
  }
  node(parent,'circle',{cx:38,cy:-19,r:5.3,fill:'#4a786f','fill-opacity':.13,stroke:'#517b70','stroke-width':1.0});
  node(parent,'path',{d:'M35.7 -19 H40.3 M38 -21.3 V-16.7',fill:'none',stroke:'#577d71','stroke-width':1.02,
    'stroke-linecap':'round'});
}

function penFace(parent, metal, barrel) {
  // Local origin is the nib tip; every added mark is inside the old silhouette.
  node(parent,'path',{d:'M-69 -2.9 L-19 -3.5 L-10 -2.45 L0 0 L-10 2.45 L-19 3.5 L-69 2.9 Q-73 0 -69 -2.9Z',
    fill:barrel,stroke:'#292922','stroke-width':.9});
  node(parent,'path',{d:'M-71 -2.4 Q-72 -4 -67 -4 L-49 -4 L-45 -2.7 L-65 -2.8 L-67 -1Z',fill:metal});
  node(parent,'path',{d:'M-16 -3.15 L-10 -2.33 L0 0 L-10 2.33 L-16 3.15Z',fill:metal});
  node(parent,'path',{d:'M-62 -1.6 H-23 M-67 -3.3 H-51',fill:'none',stroke:'#c8e0d2',
    'stroke-width':.66,opacity:.71,'stroke-linecap':'round'});
  node(parent,'path',{d:'M-20 -2.9 V2.9 M-18.3 -2.8 V2.8',stroke:'#ca9e64','stroke-width':.72,opacity:.88});
  node(parent,'path',{d:'M-8.7 .1 H-.8',stroke:'#332a1f','stroke-width':.62,'stroke-linecap':'round'});
}

function capsuleFace(parent, metal, glass) {
  node(parent,'rect',{x:-34,y:-13,width:68,height:26,rx:12.5,fill:metal,stroke:'#4c382a','stroke-width':1.9});
  node(parent,'path',{d:'M-32 -3 Q-32 -10 -24 -11 H23 M-32 4 Q-31 10 -25 11 H23',
    fill:'none',stroke:'#f6d594','stroke-width':.85,opacity:.68});
  node(parent,'rect',{x:-23,y:-11,width:47,height:22,rx:5,fill:glass,stroke:'#624e37','stroke-width':1.2});
  const contents=node(parent,'g',{'data-capsule-contents':true});
  node(contents,'path',{d:'M-19 -5 Q-17 -9 -12 -8 L17 -6 L18 6 L-17 6Z',fill:'#f0e0bc',stroke:'#b5a17f','stroke-width':1});
  node(contents,'path',{d:'M-14 -3 H13 M-13 1 H9 M15 -4 Q11 0 15 4',fill:'none',
    stroke:'#9c8966','stroke-width':.85,opacity:.77});
  // A thin upper reflection and deeper glass bounce read at normal room scale
  // without obscuring the sheet under the lens.
  node(parent,'path',{d:'M-19 -7 H15 M-20 -4 H-15',fill:'none',stroke:'#f8fff4','stroke-width':1.1,
    opacity:.74,'stroke-linecap':'round'});
  node(parent,'path',{d:'M-17 8 H19 M21 5 V-5',fill:'none',stroke:'#9bd4c0','stroke-width':.8,
    opacity:.61,'stroke-linecap':'round'});
  node(parent,'path',{d:'M-24 -12 v24 M24 -11 v22',stroke:'#725135','stroke-width':1.5});
  node(parent,'path',{d:'M-29 -6 v12 M-27 -9 v18',stroke:'#f3d49b','stroke-width':.7,opacity:.7});
  const rim=node(parent,'ellipse',{cx:30,cy:0,rx:4,ry:10,fill:'#102727',stroke:'#d1a878','stroke-width':2});
  node(parent,'path',{d:'M29.5 -6.9 Q32 -1 29.5 7',fill:'none',stroke:'#538982','stroke-width':.8,opacity:.76});
  const closedCap=node(parent,'g',{'data-capsule-lid':true});
  capFace(closedCap,metal);
  closedCap.setAttribute('transform','translate(30 0)');
  const catchTab=node(closedCap,'g',{'data-capsule-catch':'locked'});
  node(catchTab,'rect',{x:-5,y:-4,width:7,height:8,rx:1.5,fill:'#735239',stroke:'#f5d4a0','stroke-width':.8});
  node(catchTab,'path',{d:'M-3 0 H0',stroke:'#a7e3c2','stroke-width':1.35,'stroke-linecap':'round'});
  const glint=node(parent,'path',{d:'M-17 -8 L-9 -8 M-17 -6 L-13 -6',stroke:'#fffbe9','stroke-width':1.7,'stroke-linecap':'round',opacity:.25});
  return {contents,rim,closedCap,catchTab,glint};
}
function capFace(parent,metal){
  node(parent,'path',{d:'M-4 -12 Q8 -13 9 0 Q8 13 -4 12Z',fill:metal,stroke:'#60432b','stroke-width':1.4});
  node(parent,'path',{d:'M-3 -10 V10 M1 -10 Q5 0 1 10 M3.4 -8 Q7.2 0 3.4 8',
    fill:'none',stroke:'#f7d69a','stroke-width':.8,opacity:.78});
  node(parent,'path',{d:'M6.2 -6 Q8.9 0 6.2 6',fill:'none',stroke:'#553f31','stroke-width':.72,opacity:.87});
}

export function createScene(svg, {assetBase='../assets/', idPrefix='scene'} = {}) {
  svg.setAttribute('viewBox','0 0 1536 865');
  const tree=node(svg,'g',{'data-scene':'bright-workstation','font-family':'Arial, sans-serif','pointer-events':'none','aria-hidden':'true'});
  const defs=node(tree,'defs');
  const url=name=>'url(#'+idPrefix+'-'+name+')';
  const id=name=>idPrefix+'-'+name;
  const brass=[['0%','#ead3a6'],['26%','#ab7a49'],['55%','#fae3af'],['78%','#b1885c'],['100%','#765330']];
  gradient(defs,id('brass'),brass,{x2:'0%',y2:'100%'});
  gradient(defs,id('paper'),[['0%','#fcf8e7'],['29%','#fff9e6'],['78%','#f1e6ca'],['100%','#e5d1a7']],{x1:'9%',y1:'0%',x2:'85%',y2:'100%'});
  gradient(defs,id('glass'),[['0%','#577f75'],['17%','#a2cfc2'],['38%','#c0d9c5'],['68%','#5b9588'],['100%','#2d5a57']],{x2:'0%',y2:'100%'});
  gradient(defs,id('pen-barrel'),[['0%','#223d37'],['31%','#446961'],['62%','#294842'],['100%','#142623']],{x2:'0%',y2:'100%'});
  gradient(defs,id('stamp-wood'),[['0%','#745039'],['29%','#b68b5b'],['58%','#9b653e'],['100%','#64452d']],{x1:'0%',x2:'100%',y2:'13%'});
  gradient(defs,id('stamp-pad'),[['0%','#574a3c'],['58%','#302a23'],['100%','#24201c']],{x2:'0%',y2:'100%'});
  gradient(defs,id('stamp-base'),[['0%','#d0ae7b'],['44%','#a9855a'],['100%','#6d5539']],{x2:'0%',y2:'100%'});
  const intakeClip=node(defs,'clipPath',{id:id('intake-tray'),clipPathUnits:'userSpaceOnUse'});
  node(intakeClip,'path',{d:INTAKE_TRAY.surfacePath});
  const deskClip=node(defs,'clipPath',{id:id('desk')});
  node(deskClip,'path',{d:DESK_PATH});
  const glassClip=node(defs,'clipPath',{id:id('tube-shells')});
  GLASS_SHELLS.forEach(d=>node(glassClip,'path',{d}));
  const rimClip=node(defs,'clipPath',{id:id('rims')});
  RIM_PATHS.forEach(d=>node(rimClip,'path',{d}));
  const roomImage={width:1536,height:865,preserveAspectRatio:'none',href:assetBase.replace(/\/?$/,'/')+ROOM_RASTER};
  // The color adjustments are uniform lighting on each transparent rig layer.
  // Screen-space props and photographic plates keep their own painted light.
  node(defs,'style',{},`
    svg[data-room="observatory"] :is([data-layer="robot-body"],[data-layer="foreground-arms"],[data-layer="chair"]) {filter:brightness(.91) saturate(.87)}
    svg[data-room="conservatory"] :is([data-layer="robot-body"],[data-layer="foreground-arms"],[data-layer="chair"]) {filter:sepia(.075) saturate(1.03) brightness(1.025)}
  `);
  const plate=node(defs,'g',{id:id('plate')});
  const imageDef=node(plate,'image',{'data-environment-plate':'room',...roomImage});
  // All rooms inherit the same walnut foreground. Slate and maple cover this patch.
  node(plate,'image',{x:512,y:716,width:512,height:95,preserveAspectRatio:'none',
    href:assetBase.replace(/\/?$/,'/')+'c18-environments/walnut-front-surface.png'});
  for(const [kind,y,height] of [['desk',521,344],['tube',0,641]]){
    if(kind==='tube'){
      // Photographs are registered to this clockwork plate, not a screen-size
      // overlay. Existing foreground masks thus keep physical contact/depth.
      node(plate,'image',{'data-equipment-photo':'',
        'data-equipment-photo-base':assetBase.replace(/\/?$/,'/')+'equipment-photographic/',
        x:0,y:0,width:1536,height:865,preserveAspectRatio:'none',display:'none'});
    }
    node(plate,'image',{'data-environment-plate':kind,x:0,y,width:1536,height,preserveAspectRatio:'none',display:'none'});
  }
  imageDef.addEventListener('error',()=>svg.setAttribute('data-room-image','unavailable'));
  const layer=name=>node(tree,'g',{'data-layer':name});
  const background=layer('room');
  node(background,'use',{href:'#'+id('plate')});
  const officeLayer=layer('office-life');
  const chairLayer=layer('chair');
  const bodyLayer=layer('robot-body');
  const storageLayer=layer('behind-desk-storage');
  const desk=layer('desk-foreground');
  node(desk,'use',{href:'#'+id('plate'),'clip-path':url('desk')});
  const machineIndicators=layer('machine-indicators');
  const deskPropsLayer=layer('desk-props');
  // Shallow, fixed pads show which objects are supported by the desk as
  // the empty carrier, cap and worker move independently.
  const dock=SCENE_ANCHORS.capsuleDock, recess=SCENE_ANCHORS.capRest;
  node(deskPropsLayer,'ellipse',{cx:dock.x,cy:dock.y+11,rx:37,ry:4.2,fill:'#312820',opacity:.43});
  node(deskPropsLayer,'ellipse',{cx:recess.x,cy:recess.y+7,rx:12,ry:4.4,fill:'#514434',stroke:'#ad936b','stroke-width':1.4});
  const intakePaperLayer=layer('intake-paper');
  intakePaperLayer.setAttribute('clip-path',url('intake-tray'));
  const propsLayer=layer('props');
  const reviewStack=node(deskPropsLayer,'g',{'data-prop':'review-stack',transform:'translate(1033 655)'});
  const sheets=[],reviewImpressions=[];
  for (let i=0; i<8; i++) {
    const jitter=[0,1,-1,2,-1,0,1,-1][i];
    const sheet=node(reviewStack,'g',{transform:'translate('+jitter+' '+(-i*2.7)+')'});
    paperFace(sheet,url('paper'));
    node(sheet,'path',{d:'M34 -25 h9 v10 h-9Z',fill:'#ae604b'});
    reviewImpressions.push(createImpression(sheet));
    sheets.push(sheet);
  }
  const paper=node(deskPropsLayer,'g',{'data-prop':'active-paper',display:'none'});
  const paperClip=node(defs,'clipPath',{id:id('unrolled-paper'),clipPathUnits:'userSpaceOnUse'});
  const unrolledEdge=node(paperClip,'path');
  gradient(defs,id('paper-curl'),[
    ['0%','#bdaa85'],['22%','#f3e6c7'],['40%','#fff6dd'],['68%','#eadbb9'],['100%','#a68e65']
  ],{x2:'0%',y2:'100%'});
  const flatPaper=node(paper,'g',{'data-paper-shape':'flat'});
  paperFace(flatPaper,url('paper'),true);
  const markPaper=createImpression(flatPaper);
  const rolledPaper=node(paper,'g',{'data-paper-shape':'rolled',display:'none'});
  node(rolledPaper,'rect',{x:-31,y:-5,width:62,height:10,rx:4,fill:url('paper-curl'),stroke:'#ac9570','stroke-width':1});
  node(rolledPaper,'path',{d:'M-27 -2.9 H26 M-24 3.1 H26',fill:'none',stroke:'#fff0cf',
    'stroke-width':.7,'stroke-linecap':'round',opacity:.85});
  node(rolledPaper,'ellipse',{cx:30,cy:0,rx:3,ry:5,fill:'#cdbb96',stroke:'#917c5a','stroke-width':1});
  node(rolledPaper,'path',{d:'M30 -3.5 C32.4 -3.7 32.4 3.8 30.2 3.8 C28.3 3.8 28.2 -2.1 29.9 -2.1 C31.2 -2.1 31.4 1.5 30.2 1.5',
    fill:'none',stroke:'#fff0cf','stroke-width':.9,'stroke-linecap':'round'});

  function setPaperBend(amount=0) {
    const n=Math.max(0,Math.min(1,Number(amount)||0));
    // Hinge the far side away from the gripping edge, keeping the pinch fixed.
    const x=-58,y=-18;
    flatPaper.setAttribute('transform',n?('translate('+x+' '+y+') skewY('+(-8*n)+') scale('+(1-.08*n)+' 1) translate('+(-x)+' '+(-y)+')'):'translate(0 0)');
  }
  function setPaperShape(roll=0) {
    const n=Number.isFinite(roll) ? Math.max(0,Math.min(1,roll)) : 0;
    flatPaper.setAttribute('display',n===1?'none':'inline');
    rolledPaper.setAttribute('display',n===0?'none':'inline');
    if (n===0) {
      flatPaper.removeAttribute('clip-path');
      flatPaper.removeAttribute('transform');
      return;
    }
    if (n===1) {
      rolledPaper.removeAttribute('transform');
      return;
    }

    // The near hand starts winding the far edge. Keep the remaining print and
    // handwritten ink at full height until that diagonal edge passes over them.
    const cutY=-32+66*n;
    const slideY=-34*n;
    const leftX=-56-10*n, rightX=50+16*n;
    const lead=4.5*Math.sin(Math.PI*n);
    const slope=-2*lead/(rightX-leftX);
    const cutAt=x=>cutY+lead+(x-leftX)*slope;
    unrolledEdge.setAttribute('d',`M-78 ${cutAt(-78)} L78 ${cutAt(78)} V37 H-78Z`);
    const width=1-(1-62/132)*n*n*(3-2*n);
    flatPaper.setAttribute('clip-path',url('unrolled-paper'));
    flatPaper.setAttribute('transform',`translate(0 ${slideY}) scale(${width} 1)`);

    // The roll shares the cut edge. Its diameter grows while the folded width
    // settles into the carrier-sized roll already used by the grip and loader.
    const dx=(rightX-leftX)*width, dy=-2*lead;
    const centerX=(rightX+leftX)*width/2, centerY=cutY+slideY;
    const angle=Math.atan2(dy,dx)*180/Math.PI;
    const diameter=n*(2-n);
    rolledPaper.setAttribute('transform',`translate(${centerX} ${centerY}) rotate(${angle}) scale(${Math.hypot(dx,dy)/62} ${diameter})`);
  }
  let inkPoints=[];
  const ink=node(flatPaper,'path',{d:'',stroke:'#254953','stroke-width':1.62,fill:'none',
    'stroke-linecap':'round','stroke-linejoin':'round'});
  const pen=node(deskPropsLayer,'g',{'data-prop':'pen'});
  penFace(pen,url('brass'),url('pen-barrel'));
  const stampPad=node(deskPropsLayer,'g',{'data-prop':'stamp-ink-pad','pointer-events':'none','aria-hidden':'true'});
  drawStampInkPad(stampPad);
  positionProp(stampPad,{visible:true,...STAMP_REST});
  const stamp=node(deskPropsLayer,'g',{'data-prop':'rubber-stamp',display:'none'});
  drawStamp(stamp,{wood:url('stamp-wood'),pad:url('stamp-pad'),base:url('stamp-base')});
  const capsule=node(deskPropsLayer,'g',{'data-prop':'capsule',display:'none'});
  // The left hand can work the open rim while the right hand supports the
  // far end. Give the detached cap exactly the same native orientation.
  const capsuleParts=capsuleFace(node(capsule,'g',{transform:'scale(-1 1)'}),url('brass'),url('glass'));
  const loadClip=node(defs,'clipPath',{id:id('loaded-length'),clipPathUnits:'userSpaceOnUse'});
  const loadWindow=node(loadClip,'rect',{x:24,y:-12,width:0,height:24});
  capsuleParts.contents.setAttribute('clip-path',url('loaded-length'));
  const cap=node(deskPropsLayer,'g',{'data-prop':'capsule-cap',display:'none'});
  capFace(node(cap,'g',{transform:'scale(-1 1)'}),url('brass'));
  const note=node(deskPropsLayer,'g',{'data-prop':'review-note',display:'none'});
  paperFace(note,url('paper'));
  const markNote=createImpression(note);
  node(note,'path',{d:'M34 -25 h9 v10 h-9Z',fill:'#ae604b'});
  const queued=node(deskPropsLayer,'g',{'data-prop':'queued-paper',display:'none'});
  paperFace(queued,url('paper'));
  const pendingStack=node(intakePaperLayer,'g',{'data-prop':'pending-stack'});
  const pendingSheets=Array.from({length:TRAY_STACK_LIMIT},(_,i)=>{
    const sheet=node(pendingStack,'g');
    paperFace(sheet,url('paper'));
    positionProp(sheet,{visible:true,...intakeSheetPose(SCENE_ANCHORS.intake,i)});
    sheet.setAttribute('display','none');
    return sheet;
  });
  let pendingCount=0, queuedVisible=false;
  function paintPendingSheets() {
    // The incoming page takes the top layer's place while feeding into the tray.
    const stackHeight=Math.min(pendingCount,pendingSheets.length)-(queuedVisible?1:0);
    pendingSheets.forEach((sheet,index)=>sheet.setAttribute('display',index<stackHeight?'inline':'none'));
  }
  const incoming=node(propsLayer,'g',{'data-prop':'incoming-capsule',display:'none'});
  const incomingParts=capsuleFace(incoming,url('brass'),url('glass'));
  const props={paper,pen,capsule,cap,note,incoming,queued,stamp};
  const tubeFxLayer=node(propsLayer,'g',{'data-layer':'tube-pressure','clip-path':url('tube-shells')});
  propsLayer.insertBefore(tubeFxLayer,incoming);
  const fixtureFxLayer=node(propsLayer,'g',{'data-layer':'tube-valves'});
  propsLayer.insertBefore(fixtureFxLayer,incoming);
  const finishing=installSceneFinishing({defs,deskPropsLayer,propsLayer,props,id});
  const rims=layer('near-tray-lips');
  // Original glazing at partial opacity makes the carrier pass inside the glass.
  node(rims,'use',{href:'#'+id('plate'),'clip-path':url('tube-shells'),opacity:.3});
  node(rims,'use',{href:'#'+id('plate'),'clip-path':url('rims')});
  // Released capsules travel behind the original tube/rim; hands and held
  // props remain above that mask. Do not repaint the tube over a robot.
  const armLayer=layer('foreground-arms');
  const labels=layer('indicators');
  const received=counter(labels,180,35,'RECEIVED',142,'#283731',url('brass'));
  received.setAttribute("data-polish-count","received");
  const completed=counter(labels,1207,35,'COMPLETED',153,'#283731',url('brass'));
  completed.setAttribute("data-polish-count","completed");
  const review=counter(labels,957,668,'NEEDS REVIEW',158,'#37403a',url('brass'));
  review.setAttribute("data-polish-count","reviewCount");
  const badge=PENDING_PLATE;
  const pendingLabel=node(rims,'g',{'data-indicator':'pending-label','pointer-events':'none',
    transform:`matrix(1 ${badge.slope} 0 1 ${badge.x} ${badge.y})`});
  node(pendingLabel,'rect',{width:badge.width,height:badge.height,rx:2,fill:'#253730',stroke:'#aa8b61','stroke-width':.85});
  const pendingText=node(pendingLabel,'text',{x:badge.width/2,y:10.5,'text-anchor':'middle','font-size':10,
    'font-weight':650,'letter-spacing':.55,fill:'#fff4da'},'PENDING —');
  // Neutral engraved names identify the physical plates even while unlit.
  // Only the pre-existing source-controlled sign layers express active roles.
  for(const [x,name] of [[457,'DIRECTOR'],[1078,'CONTINUITY']]){
    node(labels,'text',{x,y:71,'text-anchor':'middle','font-family':'Georgia, serif','font-size':20,'letter-spacing':2,fill:'#b6aa8c',opacity:.9,'pointer-events':'none','data-status-engraving':name.toLowerCase()},name);
  }
  // The plate lives on the tube's stand, so it is drawn under hands that reach into the tube.
  const dispatchPlate=node(rims,'g',{'data-status-engraving':'dispatch','pointer-events':'none'});
  node(dispatchPlate,'rect',{...DISPATCH_PLATE,rx:3,fill:'#283731',stroke:'#ab8956','stroke-width':1.1,opacity:.94});
  node(dispatchPlate,'text',{x:1246,y:538,'text-anchor':'middle','font-size':11,'font-weight':650,'letter-spacing':1.1,fill:'#eadbbe'},'DISPATCH');
  const director=sign(labels,457,64,'DIRECTOR');
  const continuity=sign(labels,1078,64,'CONTINUITY');
  const lamp=node(machineIndicators,'g',{'data-indicator':'intake-lamp',transform:'translate(390 496)'});
  const halo=node(lamp,'ellipse',{rx:15,ry:17,opacity:'.22'});
  const bulb=node(lamp,'ellipse',{rx:10.2,ry:11.3});
  node(lamp,'ellipse',{cx:-3,cy:-4,rx:2.4,ry:3,fill:'#ffffed',opacity:.83});
  const guides=layer('calibration');
  for (const [name,point] of Object.entries(SCENE_ANCHORS)) {
    if (!Number.isFinite(point.x)) continue;
    const g=node(guides,'g',{transform:'translate('+point.x+' '+point.y+')'});
    node(g,'path',{d:'M-9 0H9M0 -9V9',stroke:'#fff','stroke-width':3});
    node(g,'path',{d:'M-9 0H9M0 -9V9',stroke:'#b74749','stroke-width':1.35});
    node(g,'text',{x:12,y:-7,'font-size':14,fill:'#fff','paint-order':'stroke',stroke:'#122422','stroke-width':3},name);
  }
  const methods={
    chairLayer, bodyLayer, armLayer, propsLayer, deskPropsLayer,officeLayer,intakePaperLayer,storageLayer,tubeFxLayer,fixtureFxLayer,
    setPhysicalPresentation: finishing.update,
    setCastContact: finishing.setCastContact,
    getProp: name=>props[name],
    placeProp(name,parent=deskPropsLayer,front=false){
      const prop=props[name];
      if(prop&&(prop.parentNode!==parent||(front&&parent.lastElementChild!==prop))){
        parent.append(prop);
        finishing.placeShadow(name);
      }
    },
    setPaperShape,getPaperRollContact,setPaperBend,
    setInkStrokes(strokes,strokeId){
      const path=strokes.map(stroke=>stroke.map(({x,y},i)=>`${i?'L':'M'}${x.toFixed(2)} ${y.toFixed(2)}`).join(' ')).join(' ');
      if(path!==ink.getAttribute('d'))ink.setAttribute('d',path);
      if(strokeId)ink.setAttribute('data-stroke-id',strokeId);
      else ink.removeAttribute('data-stroke-id');
    },
    setInk(){inkPoints=[];ink.setAttribute('d','');ink.removeAttribute('data-stroke-id');},
    addInkPoint(x,y,row=0,strokeId){
      if(!Number.isFinite(x)||!Number.isFinite(y))return;
      const last=inkPoints.at(-1);
      if(last&&Math.hypot(last.x-x,last.y-y)<.4&&last.row===row)return;
      inkPoints.push({x,y,row});
      ink.setAttribute('d',inkPoints.map((p,i)=>`${!i||p.row!==inkPoints[i-1].row?'M':'L'}${p.x.toFixed(2)} ${p.y.toFixed(2)}`).join(' '));
      if(strokeId&&last&&last.row===row)ink.setAttribute('data-stroke-id',strokeId);
      else ink.removeAttribute('data-stroke-id');
    },
    setCapsuleOpen(open){capsuleParts.closedCap.setAttribute('display',open?'none':'inline');capsuleParts.catchTab.setAttribute('data-capsule-catch',open?'open':'locked');},
    setCapsuleGlint(kind,progress){
      const glint=(kind==='intake'?incomingParts:capsuleParts).glint;
      const moving=Number.isFinite(progress)&&progress>0&&progress<1;
      glint.setAttribute('transform','translate('+(moving?23*Math.sin(Math.PI*progress):0)+' 0)');
      glint.setAttribute('opacity',moving?String(.28+.5*Math.sin(Math.PI*progress)**2):'.25');
    },
    setReviewStampFlags(flags=[]){reviewImpressions.forEach((set,i)=>set(flags[i]?'review':null));},
    setDocumentStamp(name,type,position){if(name==='paper')markPaper(type,position);else if(name==='note')markNote(type,position);},
    setStamp:pose=>positionProp(stamp,pose),
    setCapsuleLoaded(progress) {
      const fraction=Math.max(0,Math.min(1,Number(progress)||0));
      loadWindow.setAttribute('x',24-48*fraction);
      loadWindow.setAttribute('width',48*fraction);
      capsuleParts.contents.setAttribute('display',fraction>0?'inline':'none');
    },
    setState(state={}) {
      paintCount(received,state.received);
      paintCount(completed,state.completed);
      paintCount(review,state.reviewCount);
      for(const [el,key]of [[received,'received'],[completed,'completed'],[review,'reviews']]){el.setAttribute('fill',state.quality?.[key]==='stale'?'#f2c173':'#fff4da');el.setAttribute('data-quality',state.quality?.[key]||'demonstration');}
      const count=countText(state.reviewCount)==='—'?0:state.reviewCount;
      sheets.forEach((sheet,index)=>sheet.setAttribute('display',index<count?'inline':'none'));
      director.setAttribute('display',state.director===true?'inline':'none');
      continuity.setAttribute('display',state.continuity===true?'inline':'none');
      const color={red:'#fe6257',green:'#88ef9e'}[state.intake];
      lamp.setAttribute('display',color?'inline':'none');
      if (color) {
        bulb.setAttribute('fill',color);
        halo.setAttribute('fill',color);
      }
    },
    setPaper: pose=>positionProp(paper,pose),
    setPen(pose) {
      positionProp(pen,pose);
      pen.toggleAttribute('data-pixel-writing-angle',pose?.rotation===PIXEL_WRITING_ANGLE);
    },
    setCapsule: pose=>positionProp(capsule,pose),
    setIncoming: pose=>positionProp(incoming,pose),
    setCap: pose=>positionProp(cap,pose),
    setNote: pose=>positionProp(note,pose),
    setQueued(pose){
      positionProp(queued,pose);
      if(queuedVisible!==!!pose.visible){
        queuedVisible=!!pose.visible;
        paintPendingSheets();
      }
    },
    setPending({count=null,quality='unavailable',visibleCount=count}={}){
      const known=Number.isSafeInteger(count)&&count>=0&&quality!=='unavailable';
      pendingCount=known?Math.min(count,Number.isSafeInteger(visibleCount)?Math.max(0,visibleCount):count):0;
      paintPendingSheets();
      pendingText.textContent=known?`PENDING ${count}${quality==='stale'?' · last known':''}`:'PENDING —';
      pendingText.setAttribute('data-quality',quality);
      pendingText.setAttribute('fill',quality==='stale'?'#f2c173':'#fff4da');
    },
    setGuides: visible=>guides.setAttribute('display',visible?'inline':'none'),
    destroy: ()=>tree.remove(),
  };
  methods.setState();
  methods.setGuides(false);
  methods.setPen({visible:true,...SCENE_ANCHORS.restingPen});
  methods.setStamp({visible:true,...STAMP_REST});
  return methods;
}
