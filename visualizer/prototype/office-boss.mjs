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
  const prefix='office-bell-'+(++serial)+'-',defs=add(node,'defs'),ink='#283536';
  const coat=linear(defs,prefix+'coat',['#abc0b5','#657e78','#425e5c','#344c4b']);
  const steel=linear(defs,prefix+'steel',['#d5d4c4','#999e93','#616e66','#404e48']);
  const copper=linear(defs,prefix+'copper',['#e0b48d','#bd865e','#8b5b43','#674536']);
  const suit=linear(defs,prefix+'suit',['#8d6860','#664a47','#463c3c']);
  const eyes=linear(defs,prefix+'amber',['#ffe3a1','#e7b573','#b77b4c']);
  const visor=linear(defs,prefix+'visor',['#6c8d80','#304e49','#1c3536','#142b2c']);
  add(node,'ellipse',{cx:0,cy:0,rx:41,ry:5,fill:'#253531',opacity:.22});
  add(node,'ellipse',{cx:1,cy:-.6,rx:33,ry:2.2,fill:'#192924',opacity:.23});
  const body=add(node,'g',{'data-boss-profile':true});
  const base=add(body,'g',{'data-boss-base':'rolling'});
  const wheels=[tire(base,-23,12,steel,ink),tire(base,24,14,steel,ink)];
  path(base,'M-36 -37 Q-15 -45 16 -42 L37 -34 L37 -23 Q29 -16 8 -16 L-27 -18 L-37 -26Z',coat,ink,2.5);
  path(base,'M-32 -33 L-11 -37 L24 -36 L31 -32 L6 -30Z','#b8c1ae');
  path(base,'M-24 -23 Q0 -19 25 -25','none','#9ba89b',1.7);
  path(base,'M-33 -27 L-23 -25 M28 -28 L33 -31','none','#e4d7a5',1.25);
  path(base,'M-14 -24 L-12 -21 M-8 -23 L-6 -20 M-2 -22 L0 -20 M4 -22 L6 -20','none','#263c39',1.25);
  path(base,'M-14 -45 L17 -45 L20 -35 Q-1 -30 -16 -35Z','#43504b',ink,1.7);
  const trunk=add(body,'g',{'data-boss-coat':'foreman'});
  path(trunk,'M-28 -91 Q-6 -100 17 -91 L35 -81 L32 -58 L38 -37 Q25 -28 4 -29 L-26 -32 L-33 -38 L-29 -62 L-36 -78Z',coat,ink,2.5);
  path(trunk,'M-22 -89 L-4 -92 L17 -87 L11 -53 L-8 -48 L-20 -64Z',suit,ink,1.4);
  path(trunk,'M-23 -89 L-5 -80 L-10 -68 L-26 -76 L-18 -77Z','#b4c2b7',ink,1.2);
  path(trunk,'M17 -89 L23 -83 L16 -79 L19 -74 L-3 -57 L1 -78Z','#8ea99d',ink,1.3);
  path(trunk,'M-7 -80 L0 -80 L2 -75 L-3 -70 L-2 -60 L-6 -54 L-10 -61 L-8 -71 L-11 -75Z',copper,ink,1);
  path(trunk,'M12 -63 L27 -65 L27 -58 L13 -56Z','#546963',ink,1.2);
  path(trunk,'M14 -62 L25 -64 L25 -59 L14 -57Z',steel);
  path(trunk,'M16 -60 L22 -61','none','#3d5149',.85);
  dot(trunk,24,-61.8,1,'#e5b278');
  path(trunk,'M-26 -55 L-26 -40 Q-22 -36 -14 -35 M16 -50 L30 -52 M16 -47 L28 -49','none','#819589',1);
  path(trunk,'M-23 -87 L-7 -79 M3 -78 L19 -87','none','#d3d9c5',.85);
  for(const y of [-48,-39])dot(trunk,-2,y,2.3,'#bba77a',ink,.8);
  path(trunk,'M29 -79 Q40 -80 41 -68 L37 -55 L25 -47 L20 -53 L31 -63Z',steel,ink,2);
  dot(trunk,35,-65,4.5,copper,ink,1.3);
  path(trunk,'M23 -55 L29 -52 L21 -46 L15 -45 L12 -49 L17 -54Z',coat,ink,1.3);
  path(body,'M-13 -102 L10 -104 L14 -91 Q1 -86 -14 -92Z',steel,ink,1.7);
  const head=add(body,'g',{'data-boss-head':'bell'});
  path(head,'M-38 -128 Q-32 -142 -10 -143 L18 -140 L34 -130 L34 -114 L25 -103 L3 -97 L-22 -100 L-36 -112Z',copper,ink,2.5);
  path(head,'M-34 -132 Q-23 -141 -4 -139 L20 -136 L26 -130 L9 -130 L-17 -133Z','#ddae82');
  path(head,'M17 -130 L32 -126 L30 -112 L23 -106 L16 -107Z','#8e624a',ink,1.2);
  for(const [x,y] of [[26,-122],[23,-110],[-31,-125]])dot(head,x,y,2,'#c6b39a',ink,.8);
  path(head,'M-32 -127 Q-15 -132 8 -129 L17 -124 L14 -113 L1 -110 L-24 -112 L-33 -117Z',visor,ink,1.5);
  path(head,'M-30 -126 Q-14 -130 6 -128 L14 -124 M-25 -114 Q-2 -110 11 -115','none','#a6c1a9',.95).setAttribute('opacity',.67);
  path(head,'M-26 -135 Q-14 -139 2 -137 L15 -135 M31 -126 L29 -114','none','#f3c797',1.1);
  path(head,'M28 -119 l-4 1 m3 2 l-4 1 m2 2 l-3 1','none','#533b36',.92);
  for(const [x,y] of [[-21,-120],[-2,-121]]){
    add(head,'ellipse',{cx:x,cy:y,rx:5.2,ry:4.6,fill:eyes,stroke:'#796849','stroke-width':1.2});
    dot(head,x-1,y,2.1,'#423f35');dot(head,x-2,y-1.3,.9,'#fff3c2');
  }
  const brows=add(head,'g',{'data-boss-brows':true});
  path(brows,'M-30 -127 L-15 -124 L-14 -121 L-29 -123Z',steel,ink,1.2);
  path(brows,'M-10 -125 L7 -130 L9 -126 L-8 -121Z',steel,ink,1.2);
  const speaker=add(head,'g',{'data-boss-speaker':true});
  path(speaker,'M-27 -111 Q-16 -115 -3 -111 L2 -106 Q-7 -98 -24 -104Z','#293837',ink,1.5);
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
