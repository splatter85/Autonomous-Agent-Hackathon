/** Physical attachment frames shared by headwear and finite office stories. */
const NS='http://www.w3.org/2000/svg';
const keys=['a','b','c','d','e','f'];
const finitePoint=p=>Number.isFinite(p?.x)&&Number.isFinite(p?.y);
const angle=m=>Math.atan2(m.b,m.a)*180/Math.PI;

export function projectAttachment(matrix,point){
 if(!keys.every(key=>Number.isFinite(matrix?.[key]))||!finitePoint(point))throw new TypeError('A finite physical frame and local point are required.');
 return {x:matrix.a*point.x+matrix.c*point.y+matrix.e,y:matrix.b*point.x+matrix.d*point.y+matrix.f,angle:angle(matrix)};
}

/** Headwear geometry is authored in scene units at a neutral body pose. */
export function attachmentFrame(matrix,{crown,mouth},unitScale){
 if(!Number.isFinite(unitScale)||unitScale<=0)throw new TypeError('A positive neutral rig scale is required.');
 const at=projectAttachment(matrix,crown),intake=projectAttachment(matrix,mouth);
 return {crown:at,mouth:intake,head:{matrix:{a:matrix.a/unitScale,b:matrix.b/unitScale,c:matrix.c/unitScale,d:matrix.d/unitScale,e:at.x,f:at.y}}};
}

/** Mount under the actual head or fixed shell, never a guessed scene crown. */
export function mountHeadAttachment(parent,unitScale){
 const layer=parent.ownerDocument.createElementNS(NS,'g');
 layer.setAttribute('data-worker-attachment','headwear');parent.append(layer);
 let current=null,local='';
 function update(matrix,points){
  const frame=attachmentFrame(matrix,points,unitScale);
  const transform='translate('+points.crown.x+' '+points.crown.y+') scale('+(1/unitScale)+')';
  if(transform!==local){layer.setAttribute('transform',transform);local=transform;}
  current={...frame,head:{...frame.head,layer}};
  return current;
 }
 return {update,read:()=>current,remove:()=>layer.remove()};
}

/** Called after all pose overlays have been composed. No layout/CTM reads. */
export function readWorkerAttachments(rig,head,character){
 const mounted=head?head.getAttachments(rig.getHeadFrame()):rig.getAttachments?.();
 if(!mounted)return null;
 const anchors=rig.getAnchors();
 return {...mounted,character,
  left:{grip:rig.getGripPose('left'),wrist:anchors.leftWrist,geometry:rig.getDecorativeArmGeometry?.('left'),layer:rig.getGripLayer('left')},
  right:{grip:rig.getGripPose('right'),wrist:anchors.rightWrist,geometry:rig.getDecorativeArmGeometry?.('right'),layer:rig.getGripLayer('right')}};
}

/** Plain diagnostics may cross the Studio bridge; DOM ownership stays local. */
export function attachmentSnapshot(value){
 if(!value)return null;
 return {character:value.character,crown:{...value.crown},mouth:{...value.mouth},head:{matrix:{...value.head.matrix}},
  left:{grip:{...value.left.grip}},right:{grip:{...value.right.grip}}};
}
