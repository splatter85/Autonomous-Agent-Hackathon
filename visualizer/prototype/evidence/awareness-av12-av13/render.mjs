// Development evidence. Run with Node 22+, sharp and @napi-rs/canvas.
// An optional output directory keeps regeneration separate from recorded proof.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {mkdirSync,readFileSync,writeFileSync} from 'node:fs';
import {createRequire} from 'node:module';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {instantiateCastRig} from '../../cast-rig.js';
import {createPixelRig} from '../../pixel-rig.js';
import {createPixelHead} from '../../pixel-head.js';

const require=createRequire(import.meta.url);
const sharp=require('sharp');
globalThis.DOMMatrix=require('@napi-rs/canvas').DOMMatrix;
const prototype=new URL('../../',import.meta.url);
const directory=process.argv[2] || fileURLToPath(new URL('./',import.meta.url));
mkdirSync(directory,{recursive:true});
const imageURIs=new Map();
const sourceHashes={};
const sha=bytes=>createHash('sha256').update(bytes).digest('hex');
const xml=s=>String(s).replaceAll('&','&amp;').replaceAll('"','&quot;').replaceAll('<','&lt;');
const sourcePath=url=>path.relative(fileURLToPath(prototype),fileURLToPath(url)).split(path.sep).join('/');

function localImage(href) {
  if(href.startsWith('#')) return href;
  const url=new URL(href,prototype), key=sourcePath(url);
  assert.ok(key.startsWith('../assets/'),'Only registered visualizer images are used');
  if(!imageURIs.has(key)){
    const bytes=readFileSync(url);
    sourceHashes[key]=sha(bytes);
    imageURIs.set(key,'data:image/'+(key.endsWith('.png')?'png':'jpeg')+';base64,'+bytes.toString('base64'));
  }
  return imageURIs.get(key);
}

// The rigs create their ordinary SVG tree. These few DOM methods retain their
// original document order; librsvg handles the actual transforms/clips/paint.
class Element {
  constructor(tag){this.tag=tag;this.children=[];this.attributes={};this.ownerDocument=document;}
  setAttribute(key,value){this.attributes[key]=String(value);}
  getAttribute(key){return this.attributes[key]??null;}
  append(child){child.remove();this.children.push(child);child.parentNode=this;}
  appendChild(child){this.append(child);return child;}
  insertBefore(child,reference){
    child.remove();
    const i=reference?this.children.indexOf(reference):this.children.length;
    assert.ok(i>=0);
    this.children.splice(i,0,child);child.parentNode=this;
  }
  removeAttribute(key){delete this.attributes[key];}
  remove(){
    if(!this.parentNode)return;
    const siblings=this.parentNode.children;
    siblings.splice(siblings.indexOf(this),1);
    this.parentNode=null;
  }
  serialize(){
    const attrs={...this.attributes};
    if(attrs.href){attrs['xlink:href']=localImage(attrs.href);delete attrs.href;}
    const text=Object.entries(attrs).map(([k,v])=>' '+k+'="'+xml(v)+'"').join('');
    return '<'+this.tag+text+'>'+this.children.map(c=>c.serialize()).join('')+'</'+this.tag+'>';
  }
}
globalThis.document={baseURI:prototype.href,createElementNS:(_,tag)=>new Element(tag)};

const ids=['pixel','nexus','atlas','aureus'], views=['front','left','right','working','thinking'];
const size={width:460,height:280}, results=[], tiles=[];
const detail={pixel:[445,240],nexus:[240,154],atlas:[220,130],aureus:[175,126]};
const checks=['awareness.js','pixel-head.js','cast-rig.js','cinematic-rig.js','pixel-rig.js','grips.js','cast-registration.json'];
for(const file of checks) sourceHashes[file]=sha(readFileSync(new URL(file,prototype)));
const sheetWidth=1472, sheetHeight=904, col=273, row=196;
const labels=['<svg xmlns="http://www.w3.org/2000/svg" width="'+sheetWidth+'" height="'+sheetHeight+'">',
  '<style>text{font-family:DejaVu Sans,sans-serif;fill:#e5e5e2}.dim{fill:#b8c0be}</style>',
  '<rect width="100%" height="100%" fill="#1d2423"/>',
  '<text x="18" y="32" font-size="23" font-weight="bold">Independent gaze in the five registered head views</text>',
  '<text x="18" y="56" font-size="16" class="dim">Upper image looks up and left. Lower image looks down and right. Each pair uses the same camera and body pose.</text>'];

for(const [colIndex,view] of views.entries())labels.push('<text x="'+(137+colIndex*col)+'" y="86" font-size="16">'+view+'</text>');
for(const [rowIndex,character] of ids.entries()){
  const svg=new Element('svg'), chairLayer=new Element('g'), bodyLayer=new Element('g'), armLayer=new Element('g');
  svg.append(chairLayer);svg.append(bodyLayer);svg.append(armLayer);
  const mount={chairLayer,bodyLayer,armLayer,assetBase:'../assets/'};
  const rig=character==='pixel'?createPixelRig(mount):instantiateCastRig(character,mount);
  const head=character==='pixel'?createPixelHead(rig.headMount,{neck:rig.getAnchors().neck,headWidth:rig.getAnchors().headWidth}):null;
  const frame=head?{x:rig.getAnchors().sceneNeck.x,y:rig.getAnchors().sceneNeck.y-91}:rig.getGazeFrame();
  svg.attributes={xmlns:'http://www.w3.org/2000/svg','xmlns:xlink':'http://www.w3.org/1999/xlink',...size,
    viewBox:[frame.x-115,frame.y-70,230,140].join(' ')};
  labels.push('<text x="18" y="'+(188+rowIndex*row)+'" font-size="19">'+character[0].toUpperCase()+character.slice(1)+'</text>');
  for(const [colIndex,view] of views.entries()){
    const buffers=[], grips=[];
    for(const direction of [-1,1]){
      const pose={view,gazeX:direction,gazeY:direction,expression:'neutral',lean:0,tilt:0};
      rig.setPose(pose);head?.setPose(pose);
      grips.push(['left','right'].map(side=>rig.getGripPose(side)));
      buffers.push(await sharp(Buffer.from(svg.serialize())).flatten({background:'#555555'}).removeAlpha().raw().toBuffer());
    }
    assert.deepEqual(grips[0],grips[1],character+' '+view+' grip moved');
    const [a,b]=buffers;let changed=0,maximum=0,minX=460,minY=280,maxX=0,maxY=0;
    for(let i=0;i<a.length;i+=3){
      const delta=Math.max(Math.abs(a[i]-b[i]),Math.abs(a[i+1]-b[i+1]),Math.abs(a[i+2]-b[i+2]));
      maximum=Math.max(delta,maximum);
      if(delta<=12)continue;
      changed++;
      const x=i/3%size.width,y=Math.floor(i/3/size.width);
      minX=Math.min(x,minX);minY=Math.min(y,minY);maxX=Math.max(x,maxX);maxY=Math.max(y,maxY);
    }
    assert.ok(changed>0,character+' '+view+' gaze had no visible travel');
    results.push({character,view,changedPixels:changed,maxDifference:maximum,bounds:[minX,minY,maxX,maxY],maxGripCoordinateOrAngleDifference:0});
    const [width,height]=detail[character], x=Math.max(0,Math.min(size.width-width,Math.round((minX+maxX-width)/2))),
      y=Math.max(0,Math.min(size.height-height,Math.round((minY+maxY-height)/2)));
    for(const [i,buffer] of buffers.entries()){
      const input=await sharp(buffer,{raw:{...size,channels:3}}).extract({left:x,top:y,width,height})
        .resize(253,90,{fit:'contain',background:'#293230'}).png().toBuffer();
      tiles.push({input,left:108+colIndex*col,top:95+rowIndex*row+i*94});
    }
  }
  head?.destroy();rig.destroy();
}
labels.push('<text x="18" y="891" font-size="14" class="dim">Deterministic SVG renders • Original photographic assets • Crops enlarged separately by character • No browser timing or runtime activity represented</text></svg>');
const output=await sharp(Buffer.from(labels.join(''))).composite(tiles).png().toBuffer();
writeFileSync(path.join(directory,'gaze-comparison.png'),output);
const report={renderer:'sharp '+sharp.versions.sharp+' / librsvg '+sharp.versions.rsvg,
  coordinateSpace:'460 × 280 RGB crop, 2 raster pixels per room unit', threshold:'maximum absolute RGB channel difference > 12',
  input:'Opposite normalized gazes (-1,-1), (+1,+1) at identical neutral body/arm pose',
  sourceSHA256:sourceHashes,contactSheetSHA256:sha(output),results};
writeFileSync(path.join(directory,'measurements.json'),JSON.stringify(report,null,2)+'\n');
console.log('Rendered and checked '+results.length+' gaze pairs. '+report.contactSheetSHA256);
