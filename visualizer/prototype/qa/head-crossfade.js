// Browser regression for the two photographed heads. Run from the prototype
// with await (await import('./qa/head-crossfade.js')).checkHeadCrossfade().
import {createPixelHead} from '../pixel-head.js';
import {instantiateCastRig} from '../cast-rig.js';

const svg = tag => document.createElementNS('http://www.w3.org/2000/svg',tag);
const size = {width:350,height:310};

function headFixture(character) {
  const root=svg('svg');
  for (const [k,v] of Object.entries(size)) root.setAttribute(k,v);
  if(character==='pixel') {
    return {root,rig:createPixelHead(root,{neck:{x:175,y:271},headWidth:555*.48})};
  }
  const bodyLayer=svg('g');
  const rig=instantiateCastRig('nexus',{chairLayer:svg('g'),bodyLayer,armLayer:svg('g')});
  root.append(bodyLayer.querySelector('defs'));
  const placed=svg('g');
  placed.setAttribute('transform','translate(175 271) scale(.54) translate(-504 -302)');
  placed.append(bodyLayer.querySelector('[data-cast-part="head"]'));
  root.append(placed);
  return {root,rig};
}

async function embedImages(root) {
  const images=new Map();
  for (const image of root.querySelectorAll('image')) {
    const url=image.getAttribute('href');
    if (!images.has(url)) {
      const response=await fetch(url);
      if (!response.ok) throw Error('Head fixture asset unavailable');
      const blob=await response.blob();
      const reader=new FileReader();
      const data=new Promise((resolve,reject)=>{
        reader.onload=()=>resolve(reader.result);
        reader.onerror=()=>reject(reader.error);
      });
      reader.readAsDataURL(blob);
      images.set(url,await data);
    }
    image.setAttribute('href',images.get(url));
  }
}

async function pixels(root) {
  const markup=new XMLSerializer().serializeToString(root);
  const url=URL.createObjectURL(new Blob([markup],{type:'image/svg+xml'}));
  try {
    const image=new Image();
    image.src=url;
    await image.decode();
    const context=new OffscreenCanvas(size.width,size.height).getContext('2d');
    context.drawImage(image,0,0);
    return context.getImageData(0,0,size.width,size.height).data;
  } finally { URL.revokeObjectURL(url); }
}

function checkBlend(source,target,actual,weight) {
  let contour=0, interior=0, wrongContour=0, dimInterior=0;
  for(let i=3;i<actual.length;i+=4) {
    const a=source[i],b=target[i];
    const expected=a*(1-weight)+b*weight;
    if (Math.abs(a-b)>240) {
      contour++;
      if(Math.abs(actual[i]-expected)>8) wrongContour++;
    }
    if(a>=248&&b>=248) {
      interior++;
      if(actual[i]<Math.min(a,b)-4) dimInterior++;
    }
  }
  if(contour<20||interior<1000||wrongContour>contour*.02||dimInterior>interior*.002) {
    throw Error(JSON.stringify({weight,contour,wrongContour,interior,dimInterior}));
  }
  return {weight,contour,wrongContour,interior,dimInterior};
}

export async function checkHeadCrossfade() {
  const results=[];
  for (const character of ['pixel','nexus']) {
    const {root,rig}=headFixture(character);
    await embedImages(root);
    const frame=async weights=>{
      rig.setPose({view:'front',expression:'neutral',viewWeights:weights});
      return pixels(root);
    };
    const front=await frame({front:1});
    for (const view of ['left','right','working','thinking']) {
      const target=await frame({[view]:1});
      for(const weight of [.5,.999]) {
        const actual=await frame({front:1-weight,[view]:weight});
        try { results.push({character,view,...checkBlend(front,target,actual,weight)}); }
        catch(e) { throw Error(character+' '+view+' '+e.message); }
      }
    }
  }
  return results;
}
