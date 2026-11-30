// Coordinates are in each existing finger crop. The dividing lines follow the
// machined gaps at knuckle, middle joint and tip in the registered source atlas.
const hands = {
  nexus: {
    left:  {rows:[[0,21,45,72],[31,38,69,91],[61,56,82,103],[93,67,91,108]], roots:[[17,29],[47,18],[68,13],[88,9]]},
    right: {rows:[[0,52,79,103],[31,32,54,86],[61,21,41,68],[93,17,33,58]], roots:[[35,9],[56,13],[77,18],[107,29]]}
  },
  atlas: {
    left:  {rows:[[0,25,50],[31,38,70],[77,55,83],[139,59,85]], roots:[[18,27],[47,17],[73,12]]},
    right: {rows:[[0,53,74],[30,44,66],[74,31,54],[135,30,52]], roots:[[33,16],[54,23],[76,27]]}
  },
  aureus: {
    left:  {rows:[[0,15,30,44],[35,20,37,50],[69,28,46,61],[105,36,59,78]], roots:[[9,17],[25,17],[39,13],[55,11]]},
    right: {rows:[[0,46,54,68],[39,34,48,60],[79,19,36,52],[119,8,25,43]], roots:[[28,28],[42,31],[54,34],[70,34]]}
  }
};
const ns='http://www.w3.org/2000/svg';
const popperPadPaint=Object.freeze({
  nexus:['#535d60','#bbc3c2','#f2f3ed','#303939'],
  atlas:['#3d4748','#9ba6a3','#e5e8e0','#252e2d'],
  aureus:['#5a492f','#b7a464','#e5cc85','#332b1c']
});
function add(parent,tag,attrs) {
  const el=document.createElementNS(ns,tag);
  for(const [key,value] of Object.entries(attrs)) el.setAttribute(key,value);
  parent.append(el);
  return el;
}
function clipped(parent,defs,id,path) {
  const clip=add(defs,'clipPath',{id,clipPathUnits:'userSpaceOnUse'});
  add(clip,'path',{d:path});
  return add(parent,'g',{'clip-path':'url(#'+id+')'});
}

export function installCastFingers({character,side,curl,defs,sprite,uid,spec}) {
  const key=side+'Fingers';
  const open=sprite(curl,key);
  const articulated=add(curl,'g',{'data-articulated-digits':side,display:'none'});
  const {rows,roots}=hands[character][side];
  const [,,width,,sx,sy]=spec.atlas.sprites[key];
  const sonnyWritingHand=character==='nexus'&&side==='right';
  const atlasPopperHand=character==='atlas'&&side==='right';
  const sonnyHinges=[[27,33],[48,36],[71,36],[94,35]];
  const atlasHinges=[[27,69],[47,65],[70,57]];
  const sonnyCurl=[[-55,.54],[-17,.32],[12,.33],[30,.34]];
  const segments=roots.map(([x,y],i)=>{
    const left=rows.map(([v,...cuts])=>[sx+(i===0?-1:cuts[i-1]),sy+v]);
    const right=rows.map(([v,...cuts])=>[sx+(i===roots.length-1?width+1:cuts[i]),sy+v]);
    const band='M'+left.concat(right.reverse()).map(p=>p.join(' ')).join(' L')+' Z';
    const pivot=add(articulated,'g',{'data-digit':i+1});
    const digitId=uid+'-'+side+'-digit-'+i;
    const straight=sprite(clipped(pivot,defs,digitId,band),key);
    let folded=null;
    if(character==='aureus'||sonnyWritingHand||atlasPopperHand){
      // The brass fingers have a visible middle bearing. Keep both original
      // plates and bend at that bearing as the rear thumb supports the page.
      const hinges=side==='left'?[[15,59],[34,62],[50,61],[68,59]]:[[13,60],[30,65],[46,69],[65,75]];
      const [px,py]=(atlasPopperHand?atlasHinges:sonnyWritingHand?sonnyHinges:hinges)[i];
      const hx=sx+px,hy=sy+py;
      const group=add(pivot,'g',{display:'none',
        [atlasPopperHand?'data-popper-finger':sonnyWritingHand?'data-pen-finger':'data-sheet-finger']:i+1});
      const distal=add(group,'g',{});
      function plate(parent,id,top,bottom){
        const strip=add(parent,'g',{'clip-path':'url(#'+digitId+')'});
        const cut=`M${sx-2} ${top} h${width+4} V${bottom} H${sx-2}Z`;
        sprite(clipped(strip,defs,digitId+'-'+id,cut),key);
      }
      const nativeTip=add(distal,'g',{});
      plate(nativeTip,'tip',hy-2,sy+spec.atlas.sprites[key][3]+2);
      plate(group,'base',sy-2,hy+2);
      let wrap=null;
      if(side==='right'){
        // The projected side of the finger is absent from the flat atlas.
        // Preserve its original upper segment and joint; a contoured cap
        // replaces only the compressed nail plate on the paper grip.
        const [edge,body,light,seam]=popperPadPaint[character];
        const w=character==='atlas'?8.8:character==='aureus'?7.3:7.8;
        const length=(character==='atlas'?31:27)-2*i;
        wrap=add(distal,'g',{'data-popper-wrap-pad':i+1,display:'none',transform:'translate('+hx+' '+hy+')'});
        add(wrap,'path',{d:`M-${w} -2 Q0 -6 ${w} -2 L ${w*.83} ${length-5}
          Q ${w*.77} ${length} 0 ${length} Q-${w*.82} ${length} -${w*.85} ${length-5}Z`,
          fill:edge,stroke:seam,'stroke-width':1.05,'stroke-linejoin':'round'});
        add(wrap,'path',{d:`M-${w*.73} 2 Q0 -1 ${w*.71} 2 L ${w*.62} ${length-7}
          Q0 ${length-1} -${w*.66} ${length-7}Z`,fill:body});
        add(wrap,'path',{d:`M-${w*.55} 4 Q-${w*.68} 11 -${w*.42} ${length-9}
          M-${w*.47} ${length-7} Q0 ${length-4} ${w*.51} ${length-7}`,fill:'none',
          stroke:light,opacity:.77,'stroke-width':1.22,'stroke-linecap':'round'});
        add(wrap,'path',{d:`M-${w*.62} 1 Q0 -1 ${w*.61} 1`,fill:'none',stroke:seam,
          opacity:.73,'stroke-width':1,'stroke-linecap':'round'});
      }
      folded={group,distal,hx,hy,nativeTip,wrap};
    }
    return {pivot,x:x+sx,y:y+sy,straight,folded};
  });
  let previous='';
  return (mode,amount)=>{
    const value=Number.isFinite(amount)?Math.min(1,Math.max(0,amount)):0;
    const stamp=mode+'/'+value;
    if(stamp===previous)return;
    previous=stamp;
    const active=value>0&&['sheet','pen','capsule','popper','pistol','thumbs-up'].includes(mode);
    open.setAttribute('display',active?'none':'inline');
    articulated.setAttribute('display',active?'inline':'none');
    if(!active)return;
    for(const [i,{pivot,x,y,straight,folded}] of segments.entries()){
      // The index stays long on a sheet; outer fingers tuck toward the palm.
      // Narrow pen grips stagger more deeply than a broad cylindrical carrier.
      const outside=(side==='left'?segments.length-i-1:i)/(segments.length-1);
      if(folded){
        const bent=mode==='popper'||mode==='pen'&&sonnyWritingHand||mode==='sheet'&&character==='aureus';
        straight.setAttribute('display',bent?'none':'inline');
        folded.group.setAttribute('display',bent?'inline':'none');
        if(folded.wrap){
          const wrapping=mode==='popper';
          folded.nativeTip.setAttribute('display',wrapping?'none':'inline');
          folded.wrap.setAttribute('display',wrapping?'inline':'none');
        }
        if(mode==='popper'){
          // Each visible finger folds inward toward the tube from its own
          // machined joint, rather than hanging in the broad carrier grip.
          const [gripX]=spec[side][3],toward=Math.sign(folded.hx-gripX)||(side==='right'?1:-1);
          // Fold inward at the native mid hinge, with a different closing
          // plane per finger to read as a wrap around the paper tube.
          const turn=toward*(12+17*outside)*value;
          const length=1-(.29+.24*outside)*value;
          const close=toward*(62+18*outside)*value;
          const tipLength=1-(.28+.16*outside)*value;
          const {distal,hx,hy}=folded;
          pivot.setAttribute('transform',`translate(${x} ${y}) rotate(${turn}) scale(1 ${length}) translate(${-x} ${-y})`);
          distal.setAttribute('transform',`translate(${hx} ${hy}) rotate(${close}) scale(1 ${tipLength}) translate(${-hx} ${-hy})`);
          continue;
        }
        if(bent&&sonnyWritingHand){
          const [angle,length]=sonnyCurl[i],{distal,hx,hy}=folded;
          pivot.removeAttribute('transform');
          distal.setAttribute('transform',`translate(${hx} ${hy}) rotate(${angle*value}) scale(1 ${1+(length-1)*value}) translate(${-hx} ${-hy})`);
          continue;
        }
        if(bent){
          const towardPalm=side==='left'?1:-1;
          const angle=towardPalm*(18+6*outside)*value;
          const length=1-(.37+.22*outside)*value;
          const bend=towardPalm*(57+62*outside)*value;
          const tipLength=1-(.22+.25*outside)*value;
          pivot.setAttribute('transform',`translate(${x} ${y}) rotate(${angle}) scale(1 ${length}) translate(${-x} ${-y})`);
          const {distal,hx,hy}=folded;
          distal.setAttribute('transform',`translate(${hx} ${hy}) rotate(${bend}) scale(1 ${tipLength}) translate(${-hx} ${-hy})`);
          continue;
        }
      }
      // Oppose the innermost digit while the remaining digits fold into
      // their registered knuckles. Atlas uses its three-finger gripper.
      if(mode==='pistol'){
        const sign=side==='right'?-1:1;
        const turn=sign*(8+outside*15)*value;
        const length=1-(.42+.19*outside)*value;
        pivot.setAttribute('transform',`translate(${x} ${y}) rotate(${turn}) scale(1 ${length}) translate(${-x} ${-y})`);
        continue;
      }
      if(mode==='thumbs-up'){
        const opposed=character!=='aureus'&&outside===0,sign=side==='right'?-1:1;
        const turn=sign*(opposed?176:-(22+16*outside))*value;
        const closedLength=opposed?(character==='atlas'?.78:1.03):.31-.05*outside;
        const length=1+(closedLength-1)*value;
        pivot.setAttribute('transform',`translate(${x} ${y}) rotate(${turn}) scale(1 ${length}) translate(${-x} ${-y})`);
        continue;
      }
      const bend=(mode==='sheet'?.08:mode==='pen'?.25:.16)*value;
      const articulation=character==='aureus'&&mode==='pen'?1.6:1;
      const turn=(side==='left'?-1:1)*bend*(2+outside*16)*articulation;
      const scale=1-bend*(.25+.75*outside)*articulation;
      pivot.setAttribute('transform',`translate(${x} ${y}) rotate(${turn}) scale(1 ${scale}) translate(${-x} ${-y})`);
    }
  };
}

export function installSeatedSupport({character,trunk,lapParent=trunk,defs,sprite,uid}) {
  if(character!=='aureus'){sprite(trunk,'torso');return;}
  // Use the existing hip shell and short inner-thigh panels. Bring the thighs
  // forward about the two hip bearings and foreshorten them in the desk view.
  // The desk itself continues to occlude the lap; its edge/seat are untouched.
  const lap=add(lapParent,'g',{'data-cast-part':'seated-lap'});
  for(const [key,pivot,path,angle] of [
    ['left',193,'M148 603 Q170 601 205 614 L235 648 225 720 147 720Z',33],
    ['right',350,'M318 623 Q345 592 377 603 L377 720 313 720Z',-33]
  ]){
    const thigh=add(lap,'g',{transform:`translate(${pivot} 547) rotate(${angle}) scale(1.12 .50) translate(${-pivot} -607)`});
    sprite(clipped(thigh,defs,uid+'-lap-'+key,path),'torso');
  }
  const hips=add(lap,'g',{transform:'translate(274 471) scale(1.055 .60) translate(-274 -470)'});
  sprite(clipped(hips,defs,uid+'-pelvis','M144 467 H394 V621 Q380 637 344 646 Q285 696 245 663 L163 615Z'),'torso');
  sprite(clipped(trunk,defs,uid+'-chest','M144 207 H408 V468 Q355 456 333 471 Q280 490 238 476 Q206 466 144 475Z'),'torso');
}
