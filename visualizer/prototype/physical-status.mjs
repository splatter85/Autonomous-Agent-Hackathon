import {PENDING_PLATE,DISPATCH_PLATE} from './scene.js';

// Physical inspection targets are presentation only; no work facts are written.
const {x,y,width,height,slope}=PENDING_PLATE;
export const STATUS_TARGETS=Object.freeze([
 {facet:'intake',label:'Intake',x,y:y+width*slope,width,height:height-width*slope},
 {facet:'completed',label:'Completed work',x:1207,y:35,width:153,height:38},
 {facet:'dispatch',label:'Dispatch',...DISPATCH_PLATE},
 {facet:'review',label:'Needs review',x:957,y:668,width:158,height:38},
 {facet:'director',label:'Director',x:358,y:29,width:198,height:70},
 {facet:'continuity',label:'Continuity',x:979,y:29,width:198,height:70},
]);
const bound=(value,min,max)=>Math.max(min,Math.min(max,value));

export function createPhysicalStatus({svg,container,buttons}){
 const entries=STATUS_TARGETS.map(target=>({...target,button:buttons.find(button=>button.dataset.statusTarget===target.facet)}));
 let lastKey='';
 function project({force=false}={}){
  const matrix=svg.getScreenCTM();
  if(!matrix)return;
  const stage=svg.getBoundingClientRect(),parent=container.getBoundingClientRect(),view=svg.viewBox.baseVal;
  const key=[stage.width,stage.height,stage.left-parent.left,stage.top-parent.top,matrix.a,matrix.d,matrix.e-parent.left,matrix.f-parent.top,view.x,view.y,view.width,view.height].join('/');
  if(!force&&key===lastKey)return;
  lastKey=key;
  const point=(x,y)=>new DOMPoint(x,y).matrixTransform(matrix);
  const paintedStart=point(view.x,view.y),paintedEnd=point(view.x+view.width,view.y+view.height);
  const left=Math.max(stage.left,paintedStart.x),right=Math.min(stage.right,paintedEnd.x);
  const top=Math.max(stage.top,paintedStart.y),bottom=Math.min(stage.bottom,paintedEnd.y);
  const boxes=[];
  for(const entry of entries){
   const {button}=entry;
   if(!button)continue;
   const center=point(entry.x+entry.width/2,entry.y+entry.height/2);
   // A cropped-away fixture never gets relocated over a visible robot or prop.
   const visible=stage.width>0&&right-left>=44&&bottom-top>=44&&center.x>=left&&center.x<=right&&center.y>=top&&center.y<=bottom;
   button.hidden=!visible;
   if(!visible)continue;
   const width=Math.min(right-left,Math.max(44,entry.width*Math.abs(matrix.a)));
   const height=Math.min(bottom-top,Math.max(44,entry.height*Math.abs(matrix.d)));
   boxes.push({entry,cx:center.x,cy:center.y,width,height,
    left:bound(center.x-width/2,left,right-width),top:bound(center.y-height/2,top,bottom-height)});
  }
  // Small screens may bring the two upper-right plates close together.
  // Separate only their extra touch padding, while retaining each painted center.
  boxes.sort((a,b)=>a.cx-b.cx);
  for(let i=0;i<boxes.length;i++)for(let j=i+1;j<boxes.length;j++){
   const a=boxes[i],b=boxes[j];
   const overlapX=Math.min(a.left+a.width,b.left+b.width)-Math.max(a.left,b.left);
   const overlapY=Math.min(a.top+a.height,b.top+b.height)-Math.max(a.top,b.top);
   if(overlapX<=0||overlapY<=0)continue;
   const split=(a.cx+b.cx)/2;
   const al=Math.min(a.left,split-2-a.width),bl=Math.max(b.left,split+2);
   if(al>=left&&bl+b.width<=right&&a.cx>=al&&a.cx<=al+a.width&&b.cx>=bl&&b.cx<=bl+b.width){
    a.left=al;b.left=bl;
   }else{
    // The panel selector remains the equivalent accessible destination.
    b.entry.button.hidden=true;
   }
  }
  for(const box of boxes){
   const button=box.entry.button;
   if(button.hidden)continue;
   button.style.left=(box.left-parent.left-container.clientLeft)+'px';
   button.style.top=(box.top-parent.top-container.clientTop)+'px';
   button.style.width=box.width+'px';button.style.height=box.height+'px';
   if(box.entry.facet==='dispatch'){
    button.style.setProperty('--plate-width',(box.entry.width*Math.abs(matrix.a))+'px');
    button.style.setProperty('--plate-height',(box.entry.height*Math.abs(matrix.d))+'px');
    button.style.setProperty('--plate-x',(box.cx-box.left)+'px');
    button.style.setProperty('--plate-y',(box.cy-box.top)+'px');
   }
  }
 }
 function labels(values,selected){
  for(const {button,facet,label} of entries){
   if(!button)continue;
   const text='Inspect '+label+(values[facet]?' · '+values[facet]:'');
   if(button.getAttribute('aria-label')!==text){button.setAttribute('aria-label',text);button.title=text;}
   button.setAttribute('aria-expanded',String(selected===facet));
  }
 }
 return {project,labels,invalidate(){lastKey='';}};
}
