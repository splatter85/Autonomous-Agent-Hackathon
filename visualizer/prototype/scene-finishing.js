// Cast contact and pen/ink positions remain under the scene's existing owner.
// These world-space details follow those measured positions as passive lighting.
const ns='http://www.w3.org/2000/svg';
function add(parent,tag,attrs) {
  const el=document.createElementNS(ns,tag);
  for(const [key,value] of Object.entries(attrs))el.setAttribute(key,value);
  parent.append(el);
  return el;
}
function falloff(defs,id,color) {
  const gradient=add(defs,'radialGradient',{id});
  for(const [offset,opacity] of [[0,1],[.48,.55],[1,0]])
    add(gradient,'stop',{offset,'stop-color':color,'stop-opacity':opacity});
  return 'url(#'+id+')';
}
const shapes={paper:[64,9,0],note:[62,8,0],pen:[33,3.3,-32],cap:[9.5,4,0],capsule:[32,7,0],stamp:[19,5,0]};

export function installSceneFinishing({defs,deskPropsLayer,propsLayer,props,id}) {
  const shadow=falloff(defs,id('desk-contact-falloff'),'#24190f');
  const light=falloff(defs,id('glass-reflection-falloff'),'#bbf5ea');
  const floor=add(deskPropsLayer,'g',{'data-detail':'desk-contact-shadows'});
  deskPropsLayer.insertBefore(floor,deskPropsLayer.children[0]);
  const shadows={};
  function placeShadow(name) {
    const shape=shadows[name],prop=props[name];
    if(shape&&prop.previousSibling!==shape)prop.before(shape);
  }
  for(const [name,[rx,ry]] of Object.entries(shapes)){
    shadows[name]=add(props[name].parentNode,'ellipse',{'data-prop-shadow':name,rx,ry,fill:shadow,display:'none','pointer-events':'none'});
    placeShadow(name);
  }
  // Fixed-camera tabletop receives diffuse torso occlusion and two tighter
  // moving contact pools. Paint behind the props and clip to the desk plane.
  const cast=add(floor,'g',{'data-detail':'cast-contact-shadows','clip-path':'url(#'+id('desk')+')','pointer-events':'none'});
  const bodyShadow=add(cast,'ellipse',{rx:126,ry:17,fill:shadow,display:'none',opacity:.28});
  const hands={};
  for(const side of ['left','right']){
    hands[side]=add(cast,'ellipse',{'data-shadow-hand':side,fill:shadow,display:'none'});
  }
  function setCastContact(anchors={},pose={},hidden=false){
    const seat=anchors.seat;
    const bodyVisible=!hidden&&Number.isFinite(seat?.x);
    bodyShadow.setAttribute('display',bodyVisible?'inline':'none');
    if(bodyVisible){
      bodyShadow.setAttribute('cx',seat.x+6);bodyShadow.setAttribute('cy',535);
    }
    for(const side of ['left','right']){
      const point=anchors[side+'Grip'],finger=anchors[side+'Fingertip'];
      const depth=pose[side+'ArmDepth']??pose.armDepth;
      const valid=!hidden&&depth!=='behind'&&Number.isFinite(point?.x)&&Number.isFinite(point?.y)&&point.y>=465&&point.y<790;
      const pool=hands[side];
      pool.setAttribute('display',valid?'inline':'none');
      if(!valid)continue;
      const fingertipOK=Number.isFinite(finger?.x)&&Number.isFinite(finger?.y);
      const x=fingertipOK ? .75*point.x+.25*finger.x : point.x;
      const y=fingertipOK ? .75*point.y+.25*finger.y : point.y;
      const height=Math.max(0,Math.min(1,(605-y)/136));
      pool.setAttribute('cx',x+3+height*11);
      pool.setAttribute('cy',Math.max(533,y+9+height*34));
      pool.setAttribute('rx',24+height*26);pool.setAttribute('ry',6+height*7);
      pool.setAttribute('opacity',(.32-.24*height).toFixed(3));
    }
  }
  const trails=add(propsLayer,'g',{'clip-path':'url(#'+id('tube-shells')+')','data-detail':'glass-reflections'});
  propsLayer.insertBefore(trails,props.incoming);
  const reflections={};
  for(const name of ['incoming','capsule'])
    reflections[name]=add(trails,'ellipse',{rx:42,ry:21,fill:light,opacity:.20,display:'none'});
  // A second raised lip catches the room light at the outer edge of the
  // detached cap. The cap is still drawn underneath its actual gripping digits.
  add(props.cap,'path',{d:'M3.6 -11.8 Q-6.2 -13 -8.9 -4.1 M-9.2 3.6 Q-8.5 8.4 -5.9 10.6',
    fill:'none',stroke:'#ffe2a7','stroke-width':1.6,'stroke-linecap':'round'});
  function update(name,pose,owner) {
    const on=Boolean(pose?.visible&&Number.isFinite(pose.x)&&Number.isFinite(pose.y));
    const reflection=reflections[name];
    if(reflection){
      const inTube=on&&!owner&&(name==='incoming'?pose.x<335&&pose.y<=430:pose.x>=1120&&pose.y<=491);
      reflection.setAttribute('display',inTube?'inline':'none');
      if(inTube)reflection.setAttribute('transform',`translate(${pose.x+3} ${pose.y-3}) rotate(${pose.rotation||0})`);
    }
    if(!shadows[name])return;
    const grounded=on&&pose.y>=582&&pose.x>257&&pose.x<1180;
    const shape=shadows[name];
    shape.setAttribute('display',grounded?'inline':'none');
    if(!grounded)return;
    const [rx,ry,local]=shapes[name];
    const angle=(pose.rotation||0)*Math.PI/180;
    const scale=pose.scale||1;
    const height=owner?Math.max(0,Math.min(1,(635-pose.y)/58)):0;
    const x=pose.x+Math.cos(angle)*local*scale+2+height*5;
    const y=pose.y+Math.sin(angle)*local*scale+ry*.52+height*16+2;
    shape.setAttribute('transform',`translate(${x} ${y}) rotate(${name==='pen'?pose.rotation||0:0}) scale(${scale*(1+height*.30)})`);
    shape.setAttribute('opacity',owner ? .24-height*.17 : .33);
  }
  return {update,setCastContact,placeShadow};
}
