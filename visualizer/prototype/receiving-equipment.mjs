import {OFFICE_AISLE_FLOOR_Y} from './background-colleagues.mjs';
// Original fixed-camera artwork for the receiving desk. Dimensions are in plate pixels.
import {SCENE_ANCHORS,INTAKE_TRAY} from './scene.js';
import {preloadArtwork} from './appearance.js';

const point = (x, y) => Object.freeze({x, y});
export const RECEIVING_GEOMETRY = Object.freeze({
  tubeMouth: point(276, 424),
  hatchExit: point(249, 445),
  feeder: point(167, 495),
  feederBack: point(162.5, 483.5),
  feederNear: point(171.5, 506.5),
  feedDirection: point(1, 0),
  paperLength: 54,
  pinchBehindLeadingEdge: 44,
  courierStand: point(87, OFFICE_AISLE_FLOOR_Y),
  intake: Object.freeze({...SCENE_ANCHORS.intake}),
  outlet: Object.freeze({...SCENE_ANCHORS.outlet}),
  intakeRoute: Object.freeze(SCENE_ANCHORS.intakeRoute.map(pair => Object.freeze([...pair]))),
  outboundRoute: Object.freeze(SCENE_ANCHORS.outboundRoute.map(pair => Object.freeze([...pair]))),
});
const catalog = rows => Object.freeze(rows.map(([id,label]) => Object.freeze({id,label})));
export const MACHINE_CHOICES = catalog([
  ['legacy','Original intake'], ['retro','Retro Mechanical'],
  ['industrial','Industrial Logistics'], ['smart','Futuristic Smart Intake']
]);
export const PIPE_CHOICES = catalog([
  ['legacy','Original pipe'], ['classic','Classic pneumatic'],
  ['industrial','Industrial conduit'], ['transit','Futuristic transit']
]);
export const DEFAULT_RECEIVING_STYLE_PRESET = 'retro';
export const RECEIVING_STYLE_PRESETS = Object.freeze([
  Object.freeze({id:'legacy',label:'Original',machine:'legacy',inbound:'legacy',outlet:'legacy'}),
  Object.freeze({id:'retro',label:'Retro Mechanical',machine:'retro',inbound:'classic',outlet:'classic'}),
  Object.freeze({id:'industrial',label:'Industrial',machine:'industrial',inbound:'industrial',outlet:'industrial'}),
  Object.freeze({id:'smart',label:'Futuristic',machine:'smart',inbound:'transit',outlet:'transit'})
]);

const ns = 'http://www.w3.org/2000/svg';
function add(parent, tag, attrs = {}, text) {
  const el = parent.ownerDocument.createElementNS(ns, tag);
  for (const [name,value] of Object.entries(attrs)) el.setAttribute(name, String(value));
  if (text !== undefined) el.textContent = text;
  parent.append(el);
  return el;
}
const group = (parent, attrs) => add(parent, 'g', attrs);
const path = (parent, d, fill, attrs = {}) => add(parent, 'path', {d, fill, ...attrs});
const line = (parent, d, stroke, width = 1, attrs = {}) => path(parent,d,'none',{stroke,'stroke-width':width,...attrs});
const rect = (parent,x,y,width,height,rx,fill,attrs = {}) => add(parent,'rect',{x,y,width,height,rx,fill,...attrs});
const oval = (parent,cx,cy,rx,ry,fill,attrs = {}) => add(parent,'ellipse',{cx,cy,rx,ry,fill,...attrs});
const screw = (parent,x,y) => {
  oval(parent,x,y,3.4,3.2,'#364549',{stroke:'#a5ada6','stroke-width':.9});
  line(parent,'M'+(x-1.4)+' '+(y+1)+' l2.8 -2','#161d20',1.2);
};
function gradients(defs,prefix) {
  const recipes = {
    cream: ['#fff1cb','#debd86','#b19063'], ivory: ['#ffedc9','#efd4a8','#c8a977'],
    enamel: ['#60716a','#394943','#22332e'], brass: ['#f6d793','#be9053','#f0c67a','#8b653d'],
    steel: ['#c3caca','#778889','#4a5e64'], deepSteel: ['#73858a','#475961','#293a41'],
    ceramic: ['#edf5f0','#ccd9d8','#8ca5a4'], graphite: ['#43545d','#2f424c','#152832'],
    glass: ['#a6fff0','#467c83','#214350'], amber: ['#fff0b5','#eab264','#af6336']
  };
  const colors = {};
  for (const [name, stops] of Object.entries(recipes)) {
    const ident = prefix+'-'+name;
    const grad = add(defs,'linearGradient',{id:ident,x1:'.08',y1:'0',x2:'.58',y2:'1'});
    stops.forEach((color,i) => add(grad,'stop',{offset:i/(stops.length-1),'stop-color':color}));
    colors[name] = 'url(#'+ident+')';
  }
  return colors;
}
// Preserve the registered tray, its internal working surface and both support lips.
const outputTray = INTAKE_TRAY.outlinePath;
function machineMask(defs, prefix) {
  const mask = add(defs,'mask',{id:prefix+'-tray-keep',maskUnits:'userSpaceOnUse',x:0,y:390,width:520,height:270});
  rect(mask,0,390,520,270,0,'white');
  path(mask,outputTray,'black');
  return 'url(#'+prefix+'-tray-keep)';
}
function feederClipPath(defs,prefix) {
  const {feeder,feederBack,feederNear} = RECEIVING_GEOMETRY;
  const slope = (feederNear.x-feederBack.x)/(feederNear.y-feederBack.y);
  const at = y => feeder.x + (y-feeder.y)*slope;
  const clip = add(defs,'clipPath',{id:prefix+'-feed-plane',clipPathUnits:'userSpaceOnUse'});
  path(clip,'M-2048 -1024 H'+at(-1024)+' L'+at(2048)+' 2048 H-2048Z','white');
  return 'url(#'+prefix+'-feed-plane)';
}
function label(parent,x,y,text,fill,size=13) {
  return add(parent,'text',{x,y,fill,transform:'translate('+x+' '+y+') skewY(-6) translate('+(-x)+' '+(-y)+')','font-family':'Arial, sans-serif','font-size':size,'font-weight':700,'letter-spacing':1.4},text);
}
function retroMachine(body,c) {
  // Moulded sides, a cream crown and a deep green removable front fascia.
  path(body,'M125 591 L128 491 Q131 455 150 442 Q160 430 194 426 L338 416 Q403 416 427 446 Q447 469 451 521 L452 573 L269 623 Q246 635 218 628Z',c.cream,{stroke:'#694f3c','stroke-width':3});
  path(body,'M129 511 Q129 478 143 462 Q160 444 182 448 Q223 453 238 475 Q251 492 248 526 L248 607 L133 576Z',c.ivory,{stroke:'#b89b76','stroke-width':2.4});
  path(body,'M240 478 Q253 459 282 457 L388 446 Q420 445 431 468 Q443 491 442 532 L438 560 L250 604 L249 518 Q248 493 240 478Z',c.enamel,{stroke:'#e7c995','stroke-width':3});
  line(body,'M139 476 Q151 444 185 452 Q217 457 232 476 M261 467 Q280 460 313 458 L385 451','#fff5d8',3,{opacity:.76});
  path(body,'M126 578 L244 609 L451 564 L451 584 L245 633 L126 601Z',c.brass,{stroke:'#77583c','stroke-width':1.7});
  line(body,'M130 586 L245 617 L446 573','#ffdda0',2);
  for (let i=0; i<5; i++) line(body,'M147 '+(543+i*5)+' l65 17','#877559',1.8);
  label(body,267,488,'INTAKE','#e9d9b3',13);
  const dial = group(body,{transform:'translate(265 494) rotate(-6)'});
  rect(dial,0,0,73,24,5,'#172822',{stroke:'#9a8260','stroke-width':2});
  const digits = add(dial,'text',{'data-equipment-count':'received',x:36.5,y:17.2,'text-anchor':'middle',fill:'#f6eacd','font-family':'monospace','font-weight':700,'font-size':13,'letter-spacing':1.4},'—');
  for(const x of [10,22,34,46,58]) line(dial,'M'+x+' 4 v16','#a99973',.5,{opacity:.35});
  for (const [x,y,fill] of [[346,509,'#b7915f'],[361,505,'#ab7155']]) {
    oval(body,x,y,5.8,4.6,'#1c2c26');oval(body,x,y-1.8,4.6,3.1,fill);
  }
  return {digits};
}
function industrialMachine(body,c) {
  // Broad shoulders, fastened panel seams, projecting drive and an angular skid.
  path(body,'M115 588 L115 477 L141 444 L198 434 L210 416 L342 406 L363 420 L423 430 L453 466 L461 560 L447 583 L247 633 L128 608Z',c.deepSteel,{stroke:'#303d3e','stroke-width':3.5,'stroke-linejoin':'bevel'});
  path(body,'M121 477 L148 450 L201 442 L238 463 L248 486 L245 598 L119 568Z',c.steel,{stroke:'#aab4b2','stroke-width':2.4});
  path(body,'M244 469 L264 448 L415 433 L438 459 L451 543 L248 592Z',c.steel,{stroke:'#34464b','stroke-width':2.5});
  path(body,'M258 475 L273 462 L407 450 L420 465 L425 506 L259 527Z','#37494d',{stroke:'#d3d6c8','stroke-width':1.2});
  label(body,276,485,'INTAKE','#e3e6d7',13);
  for(let i=0;i<4;i++)line(body,'M278 '+(495+i*4)+' l38 -4','#93a4a0',1.4);
  path(body,'M121 570 L247 601 L454 553 L455 585 L248 633 L117 605Z',c.deepSteel,{stroke:'#324044','stroke-width':2});
  line(body,'M122 584 L246 614 L452 567','#93a5a7',3);
  path(body,'M134 565 l55 15 v9 l-55 -15Z','#e0ad5a');
  for(let i=0;i<4;i++)path(body,'M'+(139+i*12)+' '+(566+i*3.2)+' l7 1.9 -4 8 -7 -1.9Z','#263739');
  for(const [x,y] of [[132,476],[228,473],[236,585],[127,558],[270,468],[409,456],[437,521],[255,599]])screw(body,x,y);
  const drive = group(body,{transform:'translate(207 541) skewY(15)'});
  oval(drive,0,0,25,26,'#32444b',{stroke:'#bac3bd','stroke-width':2});
  const wheel = group(drive,{'data-equipment-motion':'drive'});
  for(let i=0;i<6;i++)path(wheel,'M-2 -19 L2 -19 L5 -8 L1 -5Z','#aab4ad',{transform:'rotate('+i*60+')'});
  oval(drive,0,0,5,5,'#d4ad73');
  return {wheel};
}
function smartMachine(body,c) {
  // A ceramic saddle floats above a dark recessed waist and a tapered fin.
  path(body,'M124 585 Q116 552 125 495 Q131 456 161 442 L203 428 Q222 413 247 409 L330 406 Q347 407 365 423 Q399 421 424 441 Q447 460 451 507 L452 562 Q445 584 420 592 L260 630 Q236 634 214 626Z',c.graphite,{stroke:'#516c70','stroke-width':2});
  path(body,'M124 523 Q124 471 164 449 Q185 438 215 439 Q257 437 274 456 Q245 475 236 502 Q229 523 224 552 Q220 567 207 568 L139 548 Q125 543 124 523Z',c.ceramic,{stroke:'#829b9b','stroke-width':2});
  path(body,'M238 498 Q248 459 290 448 L386 434 Q420 430 435 455 Q447 473 446 493 Q445 508 429 512 L267 539 Q244 543 230 556Z',c.ceramic,{stroke:'#9fb4af','stroke-width':2});
  path(body,'M127 566 Q143 578 174 585 L221 597 Q236 602 251 597 L447 551 Q458 563 446 580 L262 627 Q242 634 221 628 L132 605 Q124 594 127 566Z',c.ceramic,{stroke:'#7b999a','stroke-width':2});
  line(body,'M129 543 Q133 553 145 556 L207 576 Q228 580 235 562 Q243 544 268 541 L423 515','#98e5dd',3.5);
  path(body,'M259 493 Q261 484 274 482 L365 470 Q372 471 371 477 L368 490 L259 507Z',c.glass);
  label(body,272,497,'INTAKE','#b8f4e8',11);
  const beam = line(body,'M257 0 l132 -21','#c0fff2',3.5,{'data-equipment-motion':'scan',opacity:0,'stroke-linecap':'round'});
  for(let i=0;i<4;i++)oval(body,152+i*13,578+i*3.8,2.5,1.7,'#638e92');
  return {beam};
}

// Every style uses the same mouth and roller line. The back roller is visible
// behind the sheet. The near roller repaints just its leading edge.
function feeder(body,front,style,c) {
  const smart = style === 'smart', industrial = style === 'industrial';
  const metal = smart ? c.ceramic : industrial ? c.steel : c.brass;
  const hinge = group(body,{transform:'matrix(1 0 .39 1 167 495)'});
  path(hinge,'M-25 -18 H9 L15 -13 V15 L9 19 H-25 L-30 12 V-11Z',metal,{stroke:'#364545','stroke-width':1.6});
  rect(hinge,-25,-12,34,24,3,'#182426');
  path(hinge,'M-28 -12 H-19 V12 H-28Z',c.deepSteel);
  line(hinge,'M-26 -9 h10 M-26 8 h10',smart?'#a5fff2':'#d4c7ac',1.2);
  const near = group(front,{transform:'matrix(1 0 .39 1 167 495)','data-equipment-motion':'feeder'});
  const door = group(near);
  rect(door,2,-15,9,30,smart?4:2,metal,{stroke:'#304044','stroke-width':1.2});
  if(smart) {
    line(door,'M3 -10 V10','#72ddd7',1.7);
  } else if(industrial) {
    for(const y of [-11,-3,5])line(door,'M5 '+y+' l3 2','#2e4449',1.4);
  }
  const rollers = group(near);
  rect(rollers,-1.3,-13.8,7.7,27.6,2.6,'#202b29',{stroke:'#687370','stroke-width':.75});
  const ribs = [];
  for(let y=-11;y<=11;y+=3.5) ribs.push(line(rollers,'M0 '+y+' h5.6','#a2aaa2',1.15));
  for(const y of [-16.5,13.5])rect(near,-3.5,y,10,3,1,metal);
  return {ribs,door};
}
// A mechanical result display on the retro machine remains unknown unless a
// caller supplies a source-owned cumulative count.
function drawMachine(body,front,style,c,keepTray,photo) {
  const shell = group(body,{'data-machine-shell':style,mask:keepTray});
  let moving = {};
  if(photo) {
    // Keep the registered emblems live. Do not re-draw the painted sheet,
    // lens, shell or trim over the photograph of these same surfaces.
    label(shell,267,488,'INTAKE',style==='legacy'?'#211c17':'#282b26',13);
    const dial=group(shell,{transform:'translate(267 496) rotate(-7)'});
    rect(dial,0,0,58,16,3,'#262c29',{stroke:'#6f604d','stroke-width':1.1});
    moving.digits=add(dial,'text',{'data-equipment-count':'received',x:29,y:11.5,
      'text-anchor':'middle',fill:'#f6eacd','font-family':'monospace','font-weight':700,'font-size':10},'-');
  } else {
    if(style === 'retro') moving = retroMachine(shell,c);
    if(style === 'industrial') moving = industrialMachine(shell,c);
    if(style === 'smart') moving = smartMachine(shell,c);
  }
  // The original optical status lamp is projected at (390,496) by scene.js.
  if(!photo&&style !== 'legacy') {
    oval(shell,390,496,16,16,'#293a3b',{stroke:style==='retro'?'#cbb280':'#a0afaa','stroke-width':2});
    oval(shell,390,496,10.8,11.8,'#192423');
    line(body,'M272 566 L338 608 L493 582',style==='retro'?'#e6c896':style==='industrial'?'#b2c3c3':'#bceae3',2.6);
  }
  const actuator = feeder(body,front,style,c);
  const hatch = group(body,{'data-equipment-motion':'receiver-hatch',...(photo?{display:'none'}:{})});
  const hatchColor = style==='retro'?c.cream:style==='industrial'?c.deepSteel:style==='smart'?c.ceramic:c.brass;
  path(hatch,'M229 440 Q235 435 249 435 L275 435 L278 443 L266 451 L242 453 L230 449Z',hatchColor,{stroke:'#4a5350','stroke-width':1.1});
  const gate = group(hatch);
  path(gate,'M235 443 L263 439 L265 444 L238 449Z','#273638');
  line(gate,'M237 445 L261 441','#b3bab0',1.4);
  const approachLights = [];
  for(let i=0;i<3;i++) {
    const x=282+i*10, y=443-i*.8;
    if(!photo)oval(body,x,y,3.5,2.4,'#3b4845',{stroke:'#7e8a7c','stroke-width':.8});
    approachLights.push(oval(body,x,y,2.3,1.45,style==='smart'?'#97f8e7':'#ffd38a',{opacity:0}));
  }
  if(!photo&&style==='retro'){
    for(const x of [348,361]){
      oval(body,x,484,4.5,4.8,'#815d34',{stroke:'#c6ad83','stroke-width':1.2});
      oval(body,x-1,482.7,1.3,1.3,'#edbf77');
    }
  }
  if(style==='industrial'){
    for(let i=0;i<7;i++)line(shell,'M151 '+(451+i*1.4)+' l45 -7','#e0e4d8',.7,{opacity:.43});
    line(shell,'M260 536 l154 -23','#dbe0d2',1.2,{opacity:.68});
    line(shell,'M262 539 l104 -15','#394a4c',1,{opacity:.55});
  }
  if(style==='smart'){
    line(shell,'M142 475 Q168 443 213 446 Q242 446 258 453','#effbf6',2.7,{opacity:.8});
    line(shell,'M279 453 q23 -6 77 -12','#f9fcf0',2.6,{opacity:.8});
  }
  const scan = moving.beam || line(body,'M272 0 l116 -16',style==='retro'?'#f4c97c':'#96e6ce',2,{'data-equipment-motion':'scan',opacity:0});
  return {...moving,...actuator,gate,approachLights,scan};
}

const PIPE = {
  inbound: {
    spine:'M100 -59 V144 Q103 222 130 267 Q154 304 205 330 Q247 350 262 380 Q273 399 276 424',
    shell:'M46 -5 H159 L160 169 Q158 229 191 266 Q216 292 255 309 Q323 338 333 419 L342 423 L344 439 Q279 454 209 439 L209 424 L221 421 Q213 387 166 359 Q93 321 68 266 Q52 230 50 183Z',
    ledge:'M59 -6 V165 Q60 269 148 328 Q178 347 207 366 Q237 386 239 419',
    rail:'M151 -6 V166 Q151 248 203 287 Q226 305 260 321 Q312 351 321 417',
    // Angular box has a wider corner at each transition and a closed shell.
    box:'M41 -5 H162 V171 L160 207 L177 246 L205 275 L263 308 L309 338 L329 374 L336 420 L347 423 L347 438 L209 444 L211 420 L221 418 L211 395 L190 378 L140 349 L99 315 L72 275 L51 230 L44 184Z',
    bevel:'M44 -2 H65 V179 L71 221 L94 269 L121 300 L155 328 L202 357 L232 386 L246 419 L223 423 L211 392 L188 373 L140 346 L101 314 L73 274 L52 229 L45 184Z',
    folds:['M152 7 V169 L150 204 L168 249 L200 284 L257 316 L300 345 L319 377 L326 415','M75 266 L173 245','M101 312 L199 278','M145 348 L251 308','M205 389 L301 339'],
    collars:[[101,167,2,124],[143,278,-38,108],[248,364,-37,102]],
    window:'M100 17 V116',mouth:'M207 422 Q274 413 344 421 L351 428 L346 438 Q276 451 209 438Z'
  },
  outlet: {
    spine:'M1434 -59 V142 Q1429 198 1407 241 Q1386 279 1350 302 Q1315 324 1250 353 Q1208 376 1183 410',
    shell:'M1381 -5 H1490 L1486 176 Q1485 245 1443 298 Q1401 346 1301 392 Q1269 409 1249 438 L1224 438 Q1247 393 1204 361 Q1170 341 1136 354 Q1154 305 1224 283 Q1328 253 1362 216 Q1381 195 1381 161Z',
    ledge:'M1387 -6 V149 Q1384 207 1357 228 Q1323 260 1240 288 Q1172 308 1147 348',
    rail:'M1480 -6 V158 Q1481 249 1426 303 Q1387 346 1299 381 Q1265 398 1247 422',
    box:'M1375 -5 H1494 V166 L1488 208 L1470 252 L1438 294 L1393 332 L1314 375 L1268 400 L1247 438 L1222 433 L1208 387 L1178 362 L1132 353 L1155 315 L1202 287 L1256 270 L1319 247 L1350 222 L1371 186Z',
    bevel:'M1378 -5 H1402 V162 L1391 204 L1367 236 L1330 264 L1262 290 L1216 307 L1175 330 L1155 354 L1135 352 L1156 317 L1205 288 L1256 273 L1319 249 L1352 223 L1373 184Z',
    folds:['M1485 -5 V163 L1478 207 L1462 248 L1430 288 L1387 324 L1312 365 L1265 392','M1372 187 L1487 208','M1348 224 L1467 253','M1319 248 L1436 294','M1253 272 L1385 331','M1199 290 L1299 382'],
    collars:[[1434,167,-1,124],[1395,251,33,110],[1278,328,60,105]],
    window:'M1434 17 V116',mouth:null
  }
};
function collar(parent,x,y,angle,width,style,c) {
  const g = group(parent,{transform:'translate('+x+' '+y+') rotate('+angle+')'});
  if(style==='classic'){
    rect(g,-width/2,-10,width,20,6,c.brass,{stroke:'#796044','stroke-width':1.8});
    line(g,'M'+(-width/2+5)+' -6 h'+(width-10),'#ffdda5',2.2);
    for(const dx of [-.39,-.23,.23,.39])oval(g,width*dx,1,2.4,2.5,'#786041',{stroke:'#e9c181','stroke-width':.7});
  } else if(style==='industrial') {
    path(g,'M'+(-width/2-2)+' -9 h'+(width+4)+' l4 5 v12 l-3 3 H'+(-width/2-2)+' l-3 -4 v-12Z',c.deepSteel,{stroke:'#283b42','stroke-width':1.8});
    for(const dx of [-.43,.43])screw(g,width*dx,0);
    line(g,'M'+(-width/2+10)+' -5 h'+(width-20),'#bdc7c4',1.6);
  } else {
    rect(g,-width/2-2,-9,width+4,18,7,c.graphite,{stroke:'#7d999d','stroke-width':1.8});
    line(g,'M'+(-width/2+5)+' 4 h'+(width-10),'#81ddd6',2.3);
  }
}
function outletMouth(front,style,c) {
  // The opening faces the worker. The lower ramp leads from (1134,480)
  // into the aperture. Carriers enter in front of the ramp and behind its lip.
  const ring = 'M1100 441 Q1096 400 1113 374 Q1130 345 1152 342 Q1194 335 1227 364 Q1253 390 1248 434 L1235 455 L1224 447 Q1238 406 1222 382 Q1204 353 1174 355 Q1145 355 1129 381 Q1112 408 1118 436Z';
  path(front,ring,style==='classic'?c.brass:style==='industrial'?c.deepSteel:c.graphite,{stroke:style==='classic'?'#7b5938':'#6c8789','stroke-width':2.4});
  if(style==='industrial'){
    path(front,'M1098 437 L1101 397 L1120 360 L1146 343 L1183 341 L1210 350 L1239 377 L1252 413 L1249 437 L1237 453 L1227 446 L1235 412 L1226 385 L1206 367 L1183 355 L1156 357 L1135 374 L1121 396 L1117 434Z',c.steel,{stroke:'#334b50','stroke-width':2,'stroke-linejoin':'bevel'});
    for(const [x,y] of [[1110,408],[1125,372],[1152,350],[1190,350],[1221,368],[1244,411]]) screw(front,x,y);
  } else if(style==='transit'){
    line(front,'M1108 431 Q1103 388 1133 359 Q1150 345 1174 348 Q1216 351 1235 388 Q1249 412 1239 440','#9ef5e6',3);
    for(const [x,y,angle] of [[1117,394,22],[1136,362,45],[1179,350,91],[1214,367,120],[1238,408,170]]) {
      path(front,'M-6 -2 l8 -3 7 5 -9 1Z','#526d76',{transform:'translate('+x+' '+y+') rotate('+angle+')'});
    }
  } else {
    for(const [x,y] of [[1110,414],[1135,359],[1187,348],[1230,384],[1242,428]])oval(front,x,y,2.8,3.3,'#755335',{stroke:'#f7d19a','stroke-width':.8});
  }
  const finish = style==='classic'?c.brass:style==='industrial'?c.steel:c.graphite;
  path(front,'M1039 483 Q1037 470 1049 465 L1103 440 L1108 448 L1050 476 L1050 505 L1169 513 L1173 482 L1226 454 L1230 460 L1184 488 L1182 517 L1170 524 L1045 518 Q1038 514 1039 507Z',finish,{stroke:'#4b5654','stroke-width':1.1});
}
function outletSupport(back,style,c) {
  if(style==='legacy'||style==='classic')return;
  const smart=style==='transit', face=smart?c.ceramic:c.steel,edge=smart?c.graphite:c.deepSteel;
  const foot='M1174 544 Q1172 538 1182 537 L1249 530 L1305 545 Q1319 548 1319 555 L1317 564 Q1301 574 1275 572 L1184 558 Q1173 556 1174 544Z';
  path(back,foot,edge,{stroke:'#54686a','stroke-width':1.4});
  path(back,'M1178 542 L1250 532 L1310 548 Q1317 551 1307 555 L1277 562 L1180 549Z',face);
  path(back,'M1181 485 L1205 479 L1199 542 L1178 544Z',edge,{stroke:'#5b6b68','stroke-width':1.4});
  path(back,'M1236 431 Q1257 420 1269 435 L1273 461 Q1297 480 1302 520 L1304 550 L1281 555 L1279 525 Q1274 492 1254 487 L1245 481 L1235 464Z',face,{stroke:'#4c6368','stroke-width':2.1});
  line(back,'M1257 481 Q1286 488 1288 537 L1289 549',smart?'#9ef9e9':'#d3d9cc',2.6);
  oval(back,1259,451,10,12,edge,{stroke:smart?'#8bd8d7':'#99a6a4','stroke-width':2.1});
  if(!smart){screw(back,1259,451);screw(back,1299,554);screw(back,1189,544);}
}
function trayTrim(front,style,c) {
  if(style==='legacy'||style==='retro')return;
  const color=style==='smart'?c.graphite:c.deepSteel;
  path(front,INTAKE_TRAY.lipPath,color,{stroke:'#566465','stroke-width':1});
  line(front,'M273 568 L336 608 L341 612 L493 583',style==='smart'?'#a9e4db':'#bdc7bf',2.4);
  line(front,'M344 626 L494 594',style==='smart'?'#759b9d':'#899d9e',1.4);
  if(style==='industrial')for(const [x,y] of [[337,621],[491,589]])screw(front,x,y);
}
function drawPipe(front,side,style,c,photo) {
  const g = group(front,{'data-pipe-shell':side,'data-pipe-style':style});
  if(style==='legacy') return [];
  const p = PIPE[side];
  if(!photo){
  if(style==='classic') {
    // The plate already contains polished transparent tubes. Preserve their
    // silhouette and glass; the classic identity comes from its fittings.
    const [x,y] = side==='inbound'?[171,164]:[1501,164];
    const valve=group(g,{transform:'translate('+x+' '+y+')'});
    rect(valve,-7,-2,15,5,1,c.brass);
    oval(valve,7,1,8,12,'none',{stroke:'#865b3f','stroke-width':3.8});
    line(valve,'M7 -9 V10 M1 -4 l12 10','#92694a',2);
  } else if(style==='industrial'){
    path(g,p.box,c.steel,{stroke:'#37494d','stroke-width':3.6,'stroke-linejoin':'bevel'});
    path(g,p.bevel,c.deepSteel,{stroke:'#41565c','stroke-width':1.2});
    p.folds.forEach((d,i)=>line(g,d,i?'#566c70':'#d2d9cc',i?2.1:3.4));
    const x=side==='inbound'?114:1443;
    rect(g,x-19,37,38,59,3,'#697c7e',{stroke:'#b3bfba','stroke-width':1.7});
    for(const y of [47,54,61,68,75,82]) line(g,'M'+(x-12)+' '+y+' h24','#40545b',2.5);
    screw(g,x-13,41);screw(g,x+13,91);
  } else {
    path(g,p.shell,'#578895',{opacity:.23});
    for(const d of [p.ledge,p.rail]){
      line(g,d,'#465e67',8,{'stroke-linecap':'round'});
      line(g,d,'#a0efe8',2.7,{'stroke-linecap':'round'});
    }
    const rail = side==='inbound'?'M85 -3 V145 Q83 244 152 302 Q183 327 220 347 Q258 370 267 415':'M1454 -3 V145 Q1448 244 1372 300 Q1312 340 1258 364';
    line(g,rail,'#dbfff6',2.2,{opacity:.65,'stroke-dasharray':'14 12 3 12'});
  }
  p.collars.forEach(([x,y,angle,w],index)=>{
    if(index===0&&style!=='classic'){
      const band=group(g,{transform:'translate('+x+' '+y+') rotate('+angle+')'});
      rect(band,-66,-16.5,132,34,9,style==='industrial'?c.deepSteel:c.graphite,{stroke:'#75888c','stroke-width':1.5});
    }
    collar(g,x,y,angle,w,style,c);
  });
  if(side==='inbound'){
    path(g,p.mouth,style==='classic'?c.brass:style==='industrial'?c.deepSteel:c.graphite,{stroke:'#586462','stroke-width':1.7});
    line(g,'M215 430 Q275 440 341 427',style==='classic'?'#f1d49c':style==='industrial'?'#a2b1af':'#9ce9de',2.4);
    if(style==='transit'){
      for(let i=0;i<7;i++)line(g,'M'+(222+i*17)+' 431 l6 5','#788f96',2);
    }
  } else outletMouth(g,style,c);
  }
  const shutters=[];
  if(style==='industrial'||style==='transit'){
    const fixtures=side==='inbound' ? [[231,429,-1],[319,428,1]] : [[1123,405,-1],[1225,406,1]];
    for(const [x,y,sign] of fixtures){
      const axis=group(g,{transform:'translate('+x+' '+y+') scale('+sign+' 1)'});
      const blade=group(axis,{'data-equipment-motion':style==='industrial'?'locking-jaw':'iris-leaf'});
      path(blade,side==='inbound'?'M-8 -4 L7 -6 L10 0 L4 4 L-8 2Z':'M-7 -12 L6 -16 L11 -8 L8 8 L2 15 L-6 10Z',
        style==='industrial'?c.steel:c.graphite,{stroke:'#4c6468','stroke-width':1.1});
      line(blade,'M-3 -2 l8 -2',style==='industrial'?'#dcc482':'#aef9e9',1.5);
      shutters.push(blade);
    }
  }
  return shutters;
}
const unit = value => Number.isFinite(value) ? Math.min(1,Math.max(0,value)) : 0;

// Equipment switches repaint only their fixed mounts. Actors, in-flight carriers,
// input paper and the original status targets keep the same elements and geometry.
export function installReceivingEquipment(svg,{idPrefix='receiving-equipment',loadPhoto=url=>preloadArtwork([url])}={}) {
  const tree=svg.querySelector('[data-scene]');
  const photoPlate=tree?.querySelector('[data-equipment-photo]');
  const before = name => {
    const node=tree?.querySelector('[data-layer="'+name+'"]');
    if(!node)throw new Error('Install receiving equipment after the workstation scene.');
    return node;
  };
  const machineIndicators=before('machine-indicators'), arms=before('foreground-arms');
  const makeLayer=(name,anchor)=>{
    const el=group(tree,{'data-receiving-layer':name,'pointer-events':'none','aria-hidden':'true'});
    tree.insertBefore(el,anchor);
    return el;
  };
  const defs=add(tree,'defs',{'data-receiving-definitions':''});
  const colors=gradients(defs,idPrefix), keepTray=machineMask(defs,idPrefix), feederClip=feederClipPath(defs,idPrefix);
  const body=makeLayer('machine',machineIndicators);
  const support=makeLayer('outlet-support',machineIndicators);
  const pipeFront=makeLayer('pipe-faces',arms);
  const trayFront=makeLayer('tray-lip',arms);
  const pendingLabel=tree.querySelector('[data-indicator="pending-label"]');
  const pendingLabelParent=pendingLabel?.parentNode??null;
  const pendingLabelNext=pendingLabel?.nextSibling??null;
  const pendingLabelLayer=pendingLabel?makeLayer('pending-label',arms):null;
  if(pendingLabel)pendingLabelLayer.append(pendingLabel);
  const paperLayer=makeLayer('paper',arms);
  const feederFront=makeLayer('roller-lip',arms);
  const mounts={}, shutters={};
  for(const side of ['inbound','outlet']){
    mounts[side]=group(pipeFront);
  }
  let styles={}, activity={}, received=null, parts, disposed=false, activePhoto=null, requestedPhoto=null, photoTicket=0;
  function paintCount(){
    if(parts?.digits) parts.digits.textContent=Number.isSafeInteger(received)&&received>=0?
      (received>999999?'999999+':String(received).padStart(4,'0')):'—';
  }
  function updateActivity(force=false, input={}) {
    if(disposed)return;
    const next={};
    for(const key of ['approach','hatch','feed','scan','outlet'])next[key]=unit(input[key]);
    if(!force&&Object.keys(next).every(key=>next[key]===activity[key]))return;
    activity=next;
    const {approach,hatch,feed,scan,outlet}=next;
    for(const [side,value] of [['inbound',Math.max(hatch,approach)],['outlet',outlet]]){
      for(const blade of shutters[side]||[])blade.setAttribute('transform','translate('+(value*7).toFixed(2)+' 0)');
    }
    parts.approachLights.forEach((light,i)=>{
      const strength=Math.max(0,Math.min(1,approach*4-i*.8));
      light.setAttribute('opacity',strength.toFixed(2));
    });
    parts.gate.setAttribute('transform','translate(0 '+(-4*hatch).toFixed(2)+')');
    const engaged = feed>0&&feed<1;
    parts.door.setAttribute('transform','translate('+(styles.machine==='smart'&&engaged?4:0)+' 0)');
    for(const rib of parts.ribs)rib.setAttribute('transform','translate('+ (engaged?Math.sin(feed*Math.PI*12)*.8:0).toFixed(2)+' 0)');
    if(parts.wheel)parts.wheel.setAttribute('transform','rotate('+(feed*360).toFixed(2)+')');
    parts.scan.setAttribute('transform','translate(0 '+(488+scan*34).toFixed(2)+')');
    parts.scan.setAttribute('opacity',(Math.sin(scan*Math.PI)*.8).toFixed(2));
  }
  const photoURL=id=>photoPlate.getAttribute('data-equipment-photo-base')+id+'.webp';
  function paintStyles(next,photo){
    const photoChanged=activePhoto!==photo;
    if(photoChanged&&photoPlate){
      photoPlate.setAttribute('display',photo?'inline':'none');
      if(photo)photoPlate.setAttribute('href',photoURL(photo));
      activePhoto=photo;
    }
    const machineChanged=photoChanged||styles.machine!==next.machine;
    const styleChanged=machineChanged||styles.inbound!==next.inbound||styles.outlet!==next.outlet;
    if(machineChanged){
      body.replaceChildren();feederFront.replaceChildren();trayFront.replaceChildren();
      if(!photo)trayTrim(trayFront,next.machine,colors);
      parts=drawMachine(body,feederFront,next.machine,colors,keepTray,photo);
    }
    for(const side of ['inbound','outlet'])if(photoChanged||styles[side]!==next[side]){
      mounts[side].replaceChildren();
      if(side==='outlet'){support.replaceChildren();if(!photo)outletSupport(support,next[side],colors);}
      shutters[side]=drawPipe(mounts[side],side,next[side],colors,photo);
    }
    styles=next;
    if(machineChanged)paintCount();
    if(styleChanged)updateActivity(true,activity);
  }
  function setStyles(changes={}) {
    if(disposed)return;
    const next={...styles,...changes};
    for(const key of ['machine','inbound','outlet']){
      if(!(key==='machine'?MACHINE_CHOICES:PIPE_CHOICES).some(o=>o.id===next[key]))
        throw new RangeError('Unknown receiving '+key+' choice: '+next[key]);
    }
    const photo=photoPlate
      ? RECEIVING_STYLE_PRESETS.find(preset=>preset.machine===next.machine&&preset.inbound===next.inbound&&preset.outlet===next.outlet)?.id??null
      : null;
    // Paint the procedural version of the *selected* equipment until the
    // optional plate has decoded. Never prematurely remove its shells.
    paintStyles(next,photo===activePhoto?activePhoto:null);
    if(photo===requestedPhoto)return;
    requestedPhoto=photo;
    const ticket=++photoTicket;
    photoPlate?.setAttribute('data-equipment-photo-state',photo?'loading':'vector');
    if(!photo)return;
    Promise.resolve().then(()=>loadPhoto(photoURL(photo))).then(()=>{
      if(disposed||ticket!==photoTicket)return;
      paintStyles(styles,photo);
      photoPlate.setAttribute('data-equipment-photo-state','ready');
    }).catch(()=>{
      if(disposed||ticket!==photoTicket)return;
      photoPlate.setAttribute('data-equipment-photo-state','failed');
    });
  }
  // Even a decoded plate can fail on a later SVG resource request. The
  // layer owning it still restores its vector geometry, not the room.
  photoPlate?.addEventListener?.('error',()=>{
    if(disposed||!activePhoto)return;
    paintStyles(styles,null);
    photoPlate.setAttribute('data-equipment-photo-state','failed');
  });
  photoPlate?.setAttribute('display','none');
  setStyles({machine:'legacy',inbound:'legacy',outlet:'legacy'});
  return {
    paperLayer,feederClip,setStyles,
    setReceived(value){if(disposed||value===received)return;received=value;paintCount();},
    setActivity(input){updateActivity(false,input);},
    reset(){updateActivity(false,{});},
    dispose(){
      if(disposed)return;
      disposed=true;
      photoPlate?.setAttribute('display','none');
      if(pendingLabel&&pendingLabelParent){
        if(pendingLabelNext?.parentNode===pendingLabelParent)pendingLabelParent.insertBefore(pendingLabel,pendingLabelNext);
        else pendingLabelParent.append(pendingLabel);
      }
      if(pendingLabelLayer)pendingLabelLayer.remove();
      for(const node of [body,support,pipeFront,trayFront,paperLayer,feederFront,defs])node.remove();
    }
  };
}
