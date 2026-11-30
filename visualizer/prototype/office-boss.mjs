import {mountCowboyHat} from './cowboy-hats.mjs';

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
  return distance=>{
    const degrees=distance/r*180/Math.PI;
    hub.setAttribute('transform','translate('+x+' '+(-r)+') rotate('+degrees+')');
    tread.setAttribute('stroke-dashoffset',-distance);
  };
}

/** Bell is the fictional floor supervisor. Travel uses signed scene distance. */
export function mountBoss(parent,{country=false}={}){
  const node=add(parent,'g',{'data-office-boss':'bell','pointer-events':'none'});
  const prefix='office-bell-'+(++serial)+'-',defs=add(node,'defs'),ink='#182832';
  const coat=linear(defs,prefix+'coat',['#6593a4','#3a6b80','#284c62','#20394b']);
  const steel=linear(defs,prefix+'steel',['#d9decf','#a5b5ad','#657777','#42565a']);
  const copper=linear(defs,prefix+'copper',['#ffe4a5','#dfad59','#ae793d','#75502e']);
  const suit=linear(defs,prefix+'suit',['#354c59','#263e4c','#172c39']);
  const ivory=linear(defs,prefix+'ivory',['#fff2d6','#e4d7b9','#b9ad94','#a3967c']);
  const eyes=linear(defs,prefix+'amber',['#fff1ab','#ffc86b','#ee9b4e']);
  const visor=linear(defs,prefix+'visor',['#557581','#263f4d','#101f29','#10232b']);
  add(node,'ellipse',{cx:0,cy:0,rx:41,ry:5,fill:'#253531',opacity:.22});
  add(node,'ellipse',{cx:1,cy:-.6,rx:33,ry:2.2,fill:'#192924',opacity:.23});
  const body=add(node,'g',{'data-boss-profile':true});
  const base=add(body,'g',{'data-boss-base':'rolling'});
  const wheels=[tire(base,-23,12,steel,ink),tire(base,24,14,steel,ink)];
  path(base,'M-36 -37 Q-15 -45 16 -42 L38 -34 L38 -23 Q29 -16 8 -16 L-28 -18 L-38 -26Z',coat,ink,2.25);
  path(base,'M-34 -32 Q-2 -25 35 -32 L34 -26 Q4 -20 -32 -25Z',copper)
    .setAttribute('data-boss-vest-band','rolling-base');
  path(base,'M-22 -23 Q0 -20 25 -25','none','#203c4a',1.2);
  path(base,'M-34 -28 L-28 -27 M29 -29 L34 -30','none','#fff0c4',2.05);
  path(base,'M-12 -31 L-9 -28 M-5 -30 L-2 -27 M3 -29 L6 -27 M11 -29 L14 -27','none','#705830',1.5);
  path(base,'M-14 -45 L17 -45 L20 -35 Q-1 -30 -16 -35Z','#43504b',ink,1.7);
  const trunk=add(body,'g',{'data-boss-coat':'foreman'});
  path(trunk,'M-30 -90 Q-5 -101 18 -92 L38 -81 L34 -57 L39 -37 Q24 -28 4 -29 L-28 -32 L-36 -38 L-30 -62 L-38 -77Z',coat,ink,2.3);
  path(trunk,'M-23 -89 L-4 -92 L18 -87 L14 -53 L-8 -44 L-26 -68Z',suit,ink,1.2);
  path(trunk,'M-23 -89 L-5 -80 L-12 -68 L-29 -77 L-21 -79Z',ivory,ink,.95);
  path(trunk,'M18 -89 L25 -83 L18 -79 L20 -72 L-5 -62 L1 -79Z',ivory,ink,.95);
  path(trunk,'M-10 -80 L0 -80 L4 -75 L-2 -69 L0 -57 L-5 -48 L-12 -56 L-9 -70 L-14 -75Z',copper,ink,1)
    .setAttribute('data-boss-tie','brass');
  path(trunk,'M-10 -74 L1 -76 M-9 -65 L-2 -67 M-10 -60 L-1 -64 M-9 -55 L-1 -59','none','#fff2c6',.95);
  path(trunk,'M12 -63 L30 -66 L30 -57 L13 -54Z',ivory,ink,1.1);
  path(trunk,'M16 -61 L24 -62 M16 -58 L22 -59','none','#24475b',1.15);
  dot(trunk,27,-60.8,1.45,'#bc7438');
  path(trunk,'M-33 -52 L-30 -41 L-23 -38 L-22 -46Z M17 -49 L33 -53 L35 -47 L17 -43Z',copper)
    .setAttribute('data-boss-vest-band','jacket');
  for(const y of [-43,-36])dot(trunk,-4,y,2,copper,ink,.68);
  path(trunk,'M29 -79 Q41 -80 43 -68 L38 -55 L26 -46 L20 -53 L32 -63Z',steel,ink,1.7);
  path(trunk,'M30 -77 Q39 -78 41 -72 L38 -65 L33 -64 L31 -70Z',ivory,ink,.8);
  dot(trunk,36,-66,4.1,copper,ink,1.15);
  path(trunk,'M23 -56 L30 -52 L21 -46 L15 -45 L12 -49 L17 -54Z',coat,ink,1.1);
  path(body,'M-13 -102 L10 -104 L14 -91 Q1 -86 -14 -92Z',steel,ink,1.7);
  const head=add(body,'g',{'data-boss-head':'bell'});
  path(head,'M-40 -131 Q-31 -143 -10 -143 L19 -140 L37 -132 L37 -114 L26 -103 L3 -97 L-23 -100 L-39 -112Z',ivory,ink,2.2)
    .setAttribute('data-boss-helmet','ivory-shell');
  path(head,'M-36 -132 Q-21 -141 -5 -140 L19 -137 L32 -132 L24 -128 L-2 -130 L-28 -127Z',coat,ink,1.05);
  path(head,'M-29 -134 Q-13 -140 7 -137 L18 -135','none','#b9d4d5',1.15);
  path(head,'M18 -131 L33 -128 L34 -115 L25 -107 L18 -109Z',copper,ink,1.1);
  path(head,'M26 -123 L31 -124 M25 -119 L31 -120 M24 -115 L29 -116','none','#53442f',1.28);
  path(head,'M-34 -126 Q-14 -133 9 -130 L19 -124 L17 -114 L4 -108 L-25 -110 L-35 -117Z',visor,ink,1.3)
    .setAttribute('data-boss-eye-housing','double-optic');
  path(head,'M-33 -126 Q-14 -132 8 -129 L17 -124 M-25 -112 Q-1 -108 13 -114','none','#c2d2c1',.9).setAttribute('opacity',.7);
  for(const [x,y] of [[-22,-120],[-2,-121]]){
    add(head,'ellipse',{cx:x,cy:y,rx:7.0,ry:5.65,fill:'#172831',stroke:'#a98c58','stroke-width':1.1});
    add(head,'ellipse',{cx:x,cy:y,rx:5.25,ry:3.9,fill:eyes});
    dot(head,x-1.4,y,2.05,'#2d3440');dot(head,x-2,y-1.35,.85,'#fff8de');
  }
  const brows=add(head,'g',{'data-boss-brows':true});
  path(brows,'M-31 -128 L-14 -124.5 L-14 -121.5 L-30 -124.5Z',ivory,ink,.8);
  path(brows,'M-10 -125 L7 -130 L9 -126 L-8 -121Z',ivory,ink,.8);
  const speaker=add(head,'g',{'data-boss-speaker':true});
  path(speaker,'M-27 -111 Q-16 -115 -3 -111 L2 -106 Q-7 -98 -24 -104Z','#253a43',ink,1.25);
  for(const [x,h] of [[-22,4],[-18,5],[-14,5],[-10,4],[-6,3]])
    path(speaker,'M'+x+' -109 v'+h,'none','#b6a784',1.25);
  const arm=add(body,'g',{'data-boss-arm':'point'});
  const links=[add(arm,'path',{fill:'none',stroke:ink,'stroke-width':12,'stroke-linecap':'round'}),
    add(arm,'path',{fill:'none',stroke:steel,'stroke-width':8,'stroke-linecap':'round'}),
    add(arm,'path',{fill:'none',stroke:'#d2d8c0','stroke-width':1.05,'stroke-linecap':'round',transform:'translate(-1.8 -1)'})];
  dot(arm,-29,-81,7.4,coat,ink,1.8);
  const elbow=add(arm,'g');dot(elbow,0,0,5.5,copper,ink,1.3);dot(elbow,0,0,2,'#9e9e8d');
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
    node.setAttribute('data-boss-reprimanding',yell>.1?'true':'false');
  }
  set({x:0,y:0});
  return {node,set,remove:()=>node.remove()};
}
