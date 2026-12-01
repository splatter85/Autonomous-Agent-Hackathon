import {mountCowboyHat} from './cowboy-hats.mjs';
import {mountColleaguePart,mountColleagueBone} from './colleague-photoreal.mjs';

const NS='http://www.w3.org/2000/svg';
const unit=x=>Math.max(0,Math.min(1,Number.isFinite(x)?x:0));
let serial=0;
function add(p,tag,attrs={}){
  const n=p.ownerDocument.createElementNS(NS,tag);
  for(const [key,value] of Object.entries(attrs))n.setAttribute(key,String(value));
  p.append(n);return n;
}
function path(p,d,fill,stroke='none',width=1){
  return add(p,'path',{d,fill,stroke,'stroke-width':width,'stroke-linejoin':'round','stroke-linecap':'round'});
}
function dot(p,x,y,r,fill,stroke='none',width=1){
  return add(p,'circle',{cx:x,cy:y,r,fill,stroke,'stroke-width':width});
}
function linear(defs,id,colors){
  const g=add(defs,'linearGradient',{id,x1:'6%',y1:'0%',x2:'91%',y2:'100%'});
  for(const [i,color] of colors.entries())add(g,'stop',{offset:Math.round(i*100/(colors.length-1))+'%','stop-color':color});
  return 'url(#'+id+')';
}
function lens(defs,id){
  const g=add(defs,'radialGradient',{id,cx:'36%',cy:'31%',r:'68%'});
  for(const [offset,color,opacity] of [['0%','#fff6c8',1],['47%','#ffc86c',1],['79%','#c7763d',1],['100%','#5f422e',.82]])
    add(g,'stop',{offset,'stop-color':color,'stop-opacity':opacity});
  return 'url(#'+id+')';
}
function enamel(defs,id,colors) {
  const g=add(defs,'radialGradient',{id,cx:'27%',cy:'20%',r:'88%',fx:'30%',fy:'16%'});
  for(const [i,color] of colors.entries())
    add(g,'stop',{offset:Math.round(i*100/(colors.length-1))+'%','stop-color':color});
  return 'url(#'+id+')';
}
function tire(p,x,r,metal,ink){
  dot(p,x,-r,r,'#35413e',ink,1.6);
  const tread=dot(p,x,-r,r*.9,'none','#66736a',1.1);
  tread.setAttribute('stroke-dasharray','2 2.8');
  dot(p,x,-r,r*.72,metal,ink,1.4);
  dot(p,x,-r,r*.54,'#354843',ink,.7);
  const hub=add(p,'g',{'data-boss-wheel':'hub'});
  for(const angle of [0,90,180,270])
    add(hub,'path',{d:'M-1 -2 L-2 -6 L1 -7 L2 -3Z',fill:metal,transform:'rotate('+angle+')'});
  dot(hub,0,0,2.7,'#d0b989',ink,.7);
  mountColleaguePart(hub,'bell','wheel',[-r*.72,-r*.72,r*1.44,r*1.44]);
  return distance=>{
    const degrees=distance/r*180/Math.PI;
    hub.setAttribute('transform','translate('+x+' '+(-r)+') rotate('+degrees+')');
    tread.setAttribute('stroke-dashoffset',-distance);
  };
}

/** Bell is the fictional floor supervisor. Travel uses signed scene distance. */
export function mountBoss(parent,{country=false}={}){
  const node=add(parent,'g',{'data-office-boss':'bell','pointer-events':'none'});
  const prefix='office-bell-'+(++serial)+'-',defs=add(node,'defs'),ink='#24323b';
  const coat=enamel(defs,prefix+'coat',['#b5c0bf','#8297a0','#4b6977','#2d4554','#233642','#4d6971']);
  const steel=linear(defs,prefix+'steel',['#d9ded0','#819594','#d0d5c7','#495d61','#293a41','#697e7a']);
  const copper=linear(defs,prefix+'copper',['#ffe6b6','#b58c4e','#e6c888','#956835','#5e4328','#a48151']);
  const suit=linear(defs,prefix+'suit',['#354c58','#263b46','#13232e','#20343e']);
  const ivory=enamel(defs,prefix+'ivory',['#faf2dc','#dee2d6','#adbab6','#657572','#364547','#647574']);
  const chin=linear(defs,prefix+'chin',['#c6cbc2','#aab9b5','#5b7072','#354d53','#779093']);
  const eyes=lens(defs,prefix+'amber');
  const visor=linear(defs,prefix+'visor',['#58727b','#334e5c','#111f28','#0b151c','#243641']);
  add(node,'ellipse',{cx:0,cy:0,rx:41,ry:5,fill:'#253531',opacity:.22});
  add(node,'ellipse',{cx:1,cy:-.6,rx:33,ry:2.2,fill:'#192924',opacity:.23});
  const body=add(node,'g',{'data-boss-profile':true});
  const base=add(body,'g',{'data-boss-base':'rolling'});
  const wheels=[tire(base,-23,12,steel,ink),tire(base,24,14,steel,ink)];
  path(base,'M-36 -37 Q-15 -45 16 -42 L38 -34 L38 -23 Q29 -16 8 -16 L-28 -18 L-38 -26Z',coat,ink,1.85);
  path(base,'M-34 -32 Q-2 -25 35 -32 L34 -28 Q4 -22 -32 -27Z',copper)
    .setAttribute('data-boss-vest-band','rolling-base');
  path(base,'M-22 -23 Q0 -20 25 -25','none','#788e8a',.85).setAttribute('opacity',.63);
  path(base,'M-34 -28 L-28 -27 M29 -29 L34 -30','none','#fff0c4',1.4);
  path(base,'M-12 -31 L-9 -28 M-5 -30 L-2 -27 M3 -29 L6 -27 M11 -29 L14 -27','none','#705830',1.5);
  path(base,'M-14 -45 L17 -45 L20 -35 Q-1 -30 -16 -35Z','#43504b',ink,1.7);
  const trunk=add(body,'g',{'data-boss-coat':'foreman'});
  const trunkInk=add(trunk,'g');
  path(trunkInk,'M-30 -90 Q-5 -101 18 -92 L38 -81 L34 -57 L39 -37 Q24 -28 4 -29 L-28 -32 L-36 -38 L-30 -62 L-38 -77Z',coat,ink,1.9);
  path(trunkInk,'M-34 -77 Q-29 -89 -9 -94 Q-19 -87 -24 -77 L-29 -59 L-33 -67Z',ivory).setAttribute('opacity',.55);
  path(trunkInk,'M-34 -48 Q-28 -34 -11 -34 L7 -31 L-12 -30 L-28 -33 L-33 -38Z',steel).setAttribute('opacity',.42);
  path(trunkInk,'M-23 -89 L-4 -92 L18 -87 L14 -53 L-8 -44 L-26 -68Z',suit,ink,1.2);
  path(trunkInk,'M-23 -89 L-5 -80 L-12 -71 L-29 -77 L-21 -79Z',steel,ink,.85);
  path(trunkInk,'M18 -89 L25 -83 L18 -79 L20 -72 L-5 -67 L1 -79Z',steel,ink,.85);
  path(trunkInk,'M-9 -80 L0 -80 L2.5 -75 L-2 -70 L-1 -58 L-6 -52 L-11 -58 L-9 -70 L-12.5 -75Z',copper,ink,.85)
    .setAttribute('data-boss-tie','brass');
  path(trunkInk,'M-10 -74 L1 -76 M-10 -61 L-2 -64','none','#fff2c6',.92).setAttribute('opacity',.68);
  path(trunkInk,'M13 -62 L29 -65 L29 -58 L13 -55Z',steel,ink,.85);
  path(trunkInk,'M16 -61 L24 -62 M16 -58 L22 -59','none','#b6c2b7',.85);
  dot(trunkInk,27,-60.8,1.45,'#bc7438');
  path(trunkInk,'M-33 -52 L-31 -44 L-24 -41 L-23 -44Z M17 -49 L33 -53 L34 -51 L17 -46Z',copper)
    .setAttribute('data-boss-vest-band','jacket');
  for(const y of [-43,-36])dot(trunkInk,-4,y,2,copper,ink,.68);
  path(trunkInk,'M29 -79 Q41 -80 43 -68 L38 -55 L26 -46 L20 -53 L32 -63Z',steel,ink,1.7);
  path(trunkInk,'M30 -77 Q39 -78 41 -72 L38 -65 L33 -64 L31 -70Z',ivory,ink,.8);
  dot(trunkInk,36,-66,4.1,copper,ink,1.15);
  path(trunkInk,'M23 -56 L30 -52 L21 -46 L15 -45 L12 -49 L17 -54Z',coat,ink,1.1);
  mountColleaguePart(trunk,'bell','torso',[-39,-95,82,69],trunkInk);
  path(body,'M-13 -102 L10 -104 L14 -91 Q1 -86 -14 -92Z',steel,ink,1.7);
  const head=add(body,'g',{'data-boss-head':'bell'});
  const headInk=add(head,'g');
  path(headInk,'M-40 -131 Q-31 -143 -10 -143 L19 -140 L37 -132 L37 -114 L26 -103 L3 -97 L-23 -100 L-39 -112Z',ivory,ink,1.55)
    .setAttribute('data-boss-helmet','ivory-shell');
  path(headInk,'M-37 -132 Q-24 -141 -5 -140 Q10 -140 27 -134 L24 -130 Q8 -136 -7 -135 L-32 -128Z',ivory);
  path(headInk,'M-32 -132 Q-18 -143 5 -138 Q13 -138 23 -135','none','#f3e7cb',1.4);
  path(headInk,'M-39 -123 Q-30 -106 -11 -104 L6 -102 L23 -108 L27 -106 L16 -100 L3 -97 L-23 -100 L-38 -112Z',chin);
  path(headInk,'M20 -132 L34 -128 L35 -115 L26 -106 L20 -108Z',steel,ink,1.1);
  path(headInk,'M24 -130 L33 -126 L33 -116 L28 -110 L26 -111Z',copper);
  path(headInk,'M26 -123 L31 -124 M25 -119 L31 -120 M24 -115 L29 -116','none','#624c32',1.05);
  path(headInk,'M-36 -126 Q-15 -134 10 -131 L20 -124 L17 -113 L4 -107 L-25 -109 L-36 -117Z',visor,ink,1.05)
    .setAttribute('data-boss-eye-housing','double-optic');
  path(headInk,'M-32 -125 Q-14 -132 8 -129 L16 -125 L11 -124 Q-13 -128 -31 -121Z',steel).setAttribute('opacity',.40);
  path(headInk,'M-25 -111 Q-1 -107 13 -114','none','#a8bdb3',.70).setAttribute('opacity',.62);
  for(const [x,y] of [[-22,-120],[-2,-121]]){
    add(headInk,'ellipse',{cx:x,cy:y,rx:7.0,ry:5.65,fill:steel,stroke:'#526061','stroke-width':.7});
    add(headInk,'ellipse',{cx:x,cy:y,rx:5.9,ry:4.48,fill:'#121c23'});
    add(headInk,'ellipse',{cx:x,cy:y,rx:4.7,ry:3.4,fill:eyes});
    add(headInk,'ellipse',{cx:x-.2,cy:y-.12,rx:2.08,ry:1.48,fill:'#fff4c0',opacity:.68});
    dot(headInk,x-2.35,y-1.35,.63,'#fff8de');
  }
  const brows=add(headInk,'g',{'data-boss-brows':true});
  path(brows,'M-31 -128 L-14 -124.5 L-14 -121.5 L-30 -124.5Z',steel,ink,.62);
  path(brows,'M-10 -125 L7 -130 L9 -126 L-8 -121Z',steel,ink,.62);
  const speaker=add(headInk,'g',{'data-boss-speaker':true});
  path(speaker,'M-27 -111 Q-16 -115 -3 -111 L2 -106 Q-7 -98 -24 -104Z','#253a43',ink,1.25);
  for(const [x,h] of [[-22,4],[-18,5],[-14,5],[-10,4],[-6,3]])
    path(speaker,'M'+x+' -109 v'+h,'none','#b6a784',1.25);
  const photoHead=mountColleaguePart(head,'bell','head',[-41,-145,80,49],headInk);
  const talk=photoHead?path(head,'M-19 -105 L-8 -104.5','none','#d0a270',.75):null;
  talk?.setAttribute('opacity',0);
  const arm=add(body,'g',{'data-boss-arm':'point'});
  const links=[add(arm,'path',{fill:'none',stroke:ink,'stroke-width':12,'stroke-linecap':'round'}),
    add(arm,'path',{fill:'none',stroke:steel,'stroke-width':8.7,'stroke-linecap':'round'}),
    add(arm,'path',{fill:'none',stroke:'#e6e2c7','stroke-width':1.05,'stroke-linecap':'round',opacity:.64,transform:'translate(-1.8 -1)'})];
  const photoUpper=mountColleagueBone(arm,'bell','upper-arm',11);
  const photoLower=mountColleagueBone(arm,'bell','forearm',10);
  dot(arm,-29,-81,7.4,coat,ink,1.8);
  const elbow=add(arm,'g');dot(elbow,0,0,5.5,steel,ink,1.13);dot(elbow,0,0,3.1,'#263b44');dot(elbow,-.35,-.4,1.96,copper);
  const hand=add(arm,'g',{'data-boss-grip':'pointing'});
  path(hand,'M8 -2 L4 -5 L-4 -6 L-9 -3 L-9 3 L-4 6 L4 5 L9 2Z',coat,ink,1.5);
  const finger=path(hand,'',steel,ink,1.1);
  path(hand,'M-1 0 L-7 2 L-6 4 L-1 6 L3 3Z',copper,ink,1);
  const wear=country?mountCowboyHat(head,'bell'):null;
  wear?.set({x:-3,y:-139,angle:-2,scale:.9});
  let poseWasMoving=false;
  function set({x,y,scale=1,travel=0,point=0,reprimand=0,look=0,tilt=0,lean=0,step=0,turn=0}){
    const gesture=unit(point),yell=unit(reprimand);
    node.setAttribute('transform','translate('+x+' '+y+') scale('+scale+')');
    const profile=unit(turn),mirror=profile>=.5?-1:1;
    const foreshortening=Math.max(.14,Math.abs(Math.cos(Math.PI*profile)));
    body.setAttribute('transform',`scale(${mirror*foreshortening} 1)`);
    node.setAttribute('data-boss-facing',mirror<0?'right':'left');
    // Reflection also flips visible wheel rotation; compensate so a wheel
    // still rolls in the direction of the actor's signed scene travel.
    for(const wheel of wheels)wheel(travel/scale*mirror);
    const ex=-37-9*gesture,ey=-60-11*gesture,hx=-37-21*gesture,hy=-52-34*gesture;
    const d='M-29 -81 L'+ex+' '+ey+' L'+hx+' '+hy;
    for(const link of links)link.setAttribute('d',d);
    photoUpper?.({x:-29,y:-81},{x:ex,y:ey});
    photoLower?.({x:ex,y:ey},{x:hx,y:hy});
    elbow.setAttribute('transform','translate('+ex+' '+ey+')');
    hand.setAttribute('transform','translate('+hx+' '+hy+') rotate('+(12-18*gesture)+')');
    finger.setAttribute('d','M-4 -5 L'+(-9-8*gesture)+' '+(-3-2*gesture)+' Q'+(-13-8*gesture)+' '+(-1-2*gesture)+' '+(-9-8*gesture)+' '+(1-2*gesture)+' L-2 0Z');
    const nod=-2*gesture-yell*2+tilt;
    head.setAttribute('transform',look?'translate('+(look*3)+' 0) rotate('+nod+' 0 -96)':'rotate('+nod+' 0 -96)');
    if(lean||step){
      trunk.setAttribute('transform','rotate('+lean+' 0 -37)');
      arm.setAttribute('transform','rotate('+(-8*step)+' -29 -81)');
    }else if(poseWasMoving){
      trunk.removeAttribute('transform');arm.removeAttribute('transform');
    }
    poseWasMoving=Boolean(lean||step);
    brows.setAttribute('transform','translate(0 '+(1.6*yell)+')');
    speaker.setAttribute('transform','translate(-13 -107) scale(1 '+(1+.45*yell)+') translate(13 107)');
    if(photoHead?.ready())talk.setAttribute('opacity',String(yell*.90));
    node.setAttribute('data-boss-reprimanding',yell>.1?'true':'false');
  }
  set({x:0,y:0});
  return {node,set,remove:()=>node.remove()};
}
