// Simulated workshop ambience. This module never reads or modifies work facts.
const clamp=(x,a=0,b=1)=>Math.max(a,Math.min(b,x));
const ease=x=>{x=clamp(x);return x*x*(3-2*x);};
const mod=(n,d)=>((n%d)+d)%d;
export const DAY_LENGTH_MS=18*60*1000;
export const START_HOUR=14.25;
export const TIME_PRESETS=Object.freeze({auto:null,local:null,dawn:6.2,day:13,dusk:18.25,night:23});
const profiles=[
 [0,[.52,.62,.82],.88,0],[4.6,[.52,.62,.82],.88,0],
 [6.2,[.96,.79,.67],.32,.86],[8,[1,.97,.91],0,.24],
 [10,[1,1,1],0,0],[15.5,[1,1,1],0,0],
 [18.25,[1,.79,.65],.24,.96],[20.4,[.52,.62,.82],.88,0],
 [24,[.52,.62,.82],.88,0]
];
export function lightAt(hour,room='bright'){
 hour=mod(hour,24);
 let i=1;while(i<profiles.length-1&&profiles[i][0]<hour)i++;
 const a=profiles[i-1],b=profiles[i],t=ease((hour-a[0])/(b[0]-a[0]));
 let rgb=a[1].map((v,j)=>v+(b[1][j]-v)*t);
 const night=a[2]+(b[2]-a[2])*t,warmth=a[3]+(b[3]-a[3])*t;
 if(room==='observatory')rgb=rgb.map((v,j)=>1+(v-1)*.57+(1-night)*[.035,.025,0][j]);
 if(room==='study')rgb=rgb.map(v=>1+(v-1)*.82);
 const label=hour<5.2||hour>=20?'Night':hour<8?'Dawn':hour<11?'Morning':hour<16?'Afternoon':'Golden hour';
 return {hour,label,rgb,night,warmth,daylight:1-night};
}
export const ROOM_EVENTS=Object.freeze({
 bright:[{id:'balloon',label:'Distant hot-air balloon',ms:15000,light:'day'},{id:'birds',label:'Passing flock of birds',ms:7500,light:'day'},{id:'solo-bird',label:'A passing bird',ms:7500,light:'day'},{id:'airplane',label:'Distant airplane',ms:11000,light:'day'}],
 study:[{id:'leaf',label:'Drifting golden leaves',ms:10000},{id:'fireflies',label:'Fireflies among the trees',ms:14000,light:'night'}],
 observatory:[{id:'satellite',label:'Passing satellite',ms:14000},{id:'meteor',label:'Shooting star',ms:5200,light:'night'}],
 conservatory:[{id:'butterfly',label:'Fluttering butterfly',ms:10000,light:'day'},{id:'dragonfly',label:'Dragonfly by the glass',ms:7500,light:'day'}]
});
export const WEATHER_PRESETS=Object.freeze(['auto','clear','cloudy','rain','snow','storm','rainbow']);
const terrestrial=[['clear',68000],['cloudy',42000],['rain',100000],['rainbow',35000],['clear',88000],['cloudy',42000],['snow',105000],['clear',92000],['cloudy',42000],['storm',110000],['rain',32000],['rainbow',35000],['clear',80000]];
const orbital=[['clear',195000],['cloudy',80000],['clear',230000],['cloudy',65000]];
const cloud={clear:0,cloudy:.62,rain:.67,snow:.58,storm:.93,rainbow:.12};
const wet={rain:.78,snow:.68,storm:1};
const labels={clear:'Clear',cloudy:'Passing clouds',rain:'Rain',snow:'Snow',storm:'Distant storm',rainbow:'Clearing rainbow'};
const offsets={bright:0,study:21000,conservatory:37000,observatory:0};
export function weatherChoices(room){
 return room==='observatory'?['auto','clear','cloudy']:room==='study'?WEATHER_PRESETS.filter(w=>w!=='rainbow'):WEATHER_PRESETS;
}
export function weatherAt(elapsed,room,{preview='auto',previewAge=0,light=lightAt(13,room)}={}){
 const space=room==='observatory',sequence=space?orbital:terrestrial;
 if(!weatherChoices(room).includes(preview))preview='auto';
 let kind,previous,age,length,index,cycle;
 if(preview!=='auto'){
  kind=preview;previous=kind;age=Math.max(0,previewAge);length=Infinity;index=-1;cycle=0;
 }else{
  const span=sequence.reduce((n,entry)=>n+entry[1],0);
  const shifted=Math.max(0,elapsed)+(offsets[room]||0);
  cycle=Math.floor(shifted/span);let time=shifted%span;
  for(index=0;index<sequence.length-1&&time>=sequence[index][1];index++)time-=sequence[index][1];
  [kind,length]=sequence[index];age=time;
  previous=sequence[(index+sequence.length-1)%sequence.length][0];
 }
 const original=kind;
 if(kind==='rainbow'&&(room==='study'||light.daylight<.52))kind='clear';
 const startFade=preview==='auto'?ease(age/11000):1;
 const endFade=preview==='auto'?ease((length-age)/11000):1;
 const coverage=preview==='auto'?cloud[previous]+(cloud[original]-cloud[previous])*startFade:cloud[original];
 const rainbow=kind==='rainbow'?startFade*endFade:0;
 const raining=k=>k==='rain'||k==='storm';
 const nextKind=sequence[(index+1)%sequence.length][0];
 const rainStrength=raining(kind)?(preview==='auto'?((raining(previous)?wet[previous]+(wet[kind]-wet[previous])*startFade:wet[kind]*startFade)*(raining(nextKind)?1:endFade)):wet[kind]):0;
 // The same rain continues when a storm subsides. Keep streaks, wet light,
 // and the existing ambience on one envelope through that boundary.
 const strength=raining(kind)?rainStrength:(wet[kind]||0)*startFade*endFade;
 const thunderTimes=preview==='storm'?[4000]:kind==='storm'?[16000,73000]:[];
 let lightning=0,thunder=null;
 for(let i=0;i<thunderTimes.length;i++){
  const t=age-thunderTimes[i];
  if(t>=0&&t<1050)lightning=Math.max(lightning,Math.sin(Math.PI*t/1050)**1.3*.82);
  if(t>=780&&t<1080)thunder='storm-'+cycle+'-'+index+'-'+i;
 }
 return {kind,label:space&&kind==='cloudy'?'High cloud veil':labels[kind],age,strength,coverage:clamp(coverage),rainbow,lightning,thunder,
  key:cycle+':'+index+':'+original,sound:kind==='storm'||kind==='rain'?'rain':kind==='snow'?'snow':kind==='cloudy'?'wind':null,
  soundStrength:kind==='cloudy'?coverage*.35:strength};
}
export function createAtmosphereDirector({random=Math.random}={}){
 let elapsed=0,room=null,roomElapsed=0,previewAge=0,eventClock=0,event=null,nextEventAt=null,manualEvent=null,serial=0;
 let timePreview='auto',weatherPreview='auto',previewSerial=0,lastThunder='',wasEnabled=false;
 const nextGap=first=>(first?42000:105000)+clamp(random())*(first?48000:115000);
 function cancelEvent(first=false){event=null;manualEvent=null;eventClock=0;nextEventAt=nextGap(first);}
 function setPreview({time=timePreview,weather=weatherPreview}={}){
  if(Object.hasOwn(TIME_PRESETS,time))timePreview=time;
  if(WEATHER_PRESETS.includes(weather))weatherPreview=weather;
  previewAge=0;previewSerial++;lastThunder='';
 }
 function requestEvent(id,{preview=true}={}){if(!room||!ROOM_EVENTS[room]?.some(e=>e.id===id))return false;manualEvent={id,preview};return true;}
 function suspend(){if(event||manualEvent)cancelEvent(false);lastThunder='';wasEnabled=false;}
 function step({dt=0,room:nextRoom,enabled=true,eventEligible=false,localHour=13,automatic=true}={}){
  const delta=Number.isFinite(dt)?clamp(dt,0,60000):0;
  if(room!==nextRoom){room=nextRoom;roomElapsed=0;previewAge=0;cancelEvent(true);lastThunder='';}
  if(!enabled||!ROOM_EVENTS[room]){suspend();return null;}
  const justResumed=!wasEnabled;wasEnabled=true;
  elapsed+=delta;roomElapsed+=delta;previewAge+=delta;
  const hour=timePreview==='local'?localHour:TIME_PRESETS[timePreview]??mod(START_HOUR+elapsed/DAY_LENGTH_MS*24,24);
  const light=lightAt(hour,room),weather=weatherAt(roomElapsed,room,{preview:weatherPreview,previewAge,light});
  const cues=[];
  if(weather.thunder){
   const key=room+':'+previewSerial+':'+weather.thunder;
   if(key!==lastThunder&&!justResumed)cues.push({name:'weather-thunder',id:'atmosphere-'+key,x:820,intensity:.46});
   lastThunder=key;
  }
  const allowed=eventEligible&&weather.kind!=='storm';
  if(!allowed){if(event||manualEvent)cancelEvent(false);}
  else{
   eventClock+=delta;
   if(event){event.age+=delta;if(event.age>=event.spec.ms)cancelEvent(false);}
   if(!event&&(manualEvent||(automatic&&eventClock>=nextEventAt))){
    const choices=ROOM_EVENTS[room].filter(e=>!e.light||(e.light==='night'?light.night>.43:light.daylight>.42));
    const requested=manualEvent,available=requested?.preview?ROOM_EVENTS[room]:choices;
    const spec=requested?available.find(e=>e.id===requested.id):choices[Math.min(choices.length-1,Math.floor(clamp(random(),0,.999999)*choices.length))];
    manualEvent=null;
    if(spec){event={spec,age:0,id:++serial,cued:false,preview:requested?.preview===true,variant:['birds','solo-bird','airplane'].includes(spec.id)?Math.floor(clamp(random(),0,.999999)*6):0};}
    else cancelEvent(false);
   }
   if(event&&!event.cued&&event.age>=event.spec.ms*.26){
    event.cued=true;
    if(event.spec.id==='birds'||event.spec.id==='solo-bird')cues.push({name:'weather-birds',id:'room-birds-'+event.id,x:820,intensity:.27});
   }
  }
  return {elapsed,roomElapsed,room,light,weather,preview:timePreview!=='auto'||weatherPreview!=='auto',
   event:event?{id:event.spec.id,label:event.spec.label,progress:clamp(event.age/event.spec.ms),serial:event.id,preview:event.preview,variant:event.variant}:null,cues};
 }
 return {step,setPreview,requestEvent,suspend,cancelEvent,getPreview:()=>({time:timePreview,weather:weatherPreview})};
}
// Original weather sound beds; rain uses a continuous overlapped loop seam.
export function synthesizeWeatherBed(kind,rate=12000){
 if(!['rain','snow','wind'].includes(kind)||!Number.isInteger(rate)||rate<8000||rate>48000)throw new RangeError('Unsupported weather bed');
 const seconds=12,output=new Float32Array(rate*seconds),overlap=kind==='rain'?Math.round(rate*.5):0;
 const raw=overlap?new Float32Array(output.length+overlap):output;
 let seed=kind==='rain'?4211:kind==='snow'?7399:12381,low=0,mid=0,drop=0;
 for(let i=0;i<raw.length;i++){
  seed^=seed<<13;seed^=seed>>>17;seed^=seed<<5;
  const n=(seed>>>0)/2147483648-1,t=i/rate;
  low+=(kind==='snow'?.006:.018)*(n-low);mid+=.19*(n-mid);
  const breeze=.65+.22*Math.sin(2*Math.PI*t/6)+.13*Math.sin(2*Math.PI*t/3);
  if(kind==='rain'&&n>.985)drop=.065;
  drop*=.986;
  let sample=kind==='rain'?(.15*(n-mid)+.16*mid+.12*low+drop*Math.sin(2*Math.PI*920*t)):
   kind==='snow'?(low*.23+mid*.018)*breeze:(low*.32+mid*.03)*breeze;
  raw[i]=overlap?sample:sample*Math.min(1,t*3,(seconds-t)*3);
 }
 if(overlap){
  output.set(raw.subarray(0,output.length));
  for(let i=0;i<overlap;i++){
   const u=i/(overlap-1),a=Math.cos(Math.PI*u/2),b=Math.sin(Math.PI*u/2);
   output[i]=a*raw[output.length+i]+b*raw[i];
  }
 }else{output[0]=0;output[output.length-1]=0;}
 return output;
}
// Window openings are registered to the original 1536 x 865 plates. Black
// mullion masks preserve the photographic frames as the sun and events pass.
const WINDOWS={
 bright:{outline:'M585 149 A183 183 0 1 0 951 149 A183 183 0 1 0 585 149Z',bars:'M711 -40V339 M824 -40V339 M582 68H954 M582 150H954 M582 232H954',width:7,x:768,y:148,rx:176,ry:176,sky:220,beam:1,lamps:[[495,163],[1040,163]],extent:[585,0,951,333],path:{x0:640,x1:905,top:72,horizon:214}},
 study:{outline:'M551 251 A217 217 0 1 0 985 251 A217 217 0 1 0 551 251Z',bars:'M647 28V480 M768 24V478 M890 28V480 M540 251H996',width:11,x:768,y:250,rx:204,ry:204,sky:305,beam:.82,lamps:[[393,225],[1145,225]],extent:[551,35,985,468],path:{x0:800,x1:880,top:92,horizon:152}},
 observatory:{outline:'M338 405V245 Q345 115 560 62 Q768 44 976 62 Q1192 115 1198 245V405Z',bars:'M460 120V405 M555 80V405 M655 62V405 M768 44V405 M883 62V405 M980 80V405 M1080 120V405 M338 210H1198 M650 178 Q768 83 883 178',width:7,x:768,y:205,rx:203,ry:150,sky:284,beam:.58,lamps:[[185,116],[1349,116]],extent:[340,50,1196,405],path:{x0:630,x1:915,top:118,horizon:294}},
 // The whole room is glass: side panes and roof run edge to edge above the sill; sign plates and the two stone pillars are cut out.
 conservatory:{outline:'M0 0H1536V372H0Z',cut:'M348 18H566V108H348Z M970 18H1186V108H970Z M456 0H486V372H456Z M1062 0H1092V372H1062Z',bars:'M627 85V359 M698 79V359 M768 76V359 M839 79V359 M908 85V359',width:7,x:768,y:214,rx:193,ry:136,sky:294,beam:1,lamps:[],extent:[0,0,1536,372],rain:150,path:{x0:712,x1:805,top:98,horizon:152},moon:[748,106]}
};
export function sunGeometry(light,room){
 const w=WINDOWS[room];if(!w)return null;
 // The sun climbs into the open sky of each window and sets behind that view's
 // horizon (mountains, or the tree canopy). Rendering clips it at path.horizon.
 const h=light.hour,p=clamp((h-5.4)/14),alt=Math.pow(Math.sin(Math.PI*p),1.4),a=w.path;
 const x=a.x0+(a.x1-a.x0)*p,y=a.horizon-(a.horizon-a.top)*Math.max(0,alt);
 const visibility=ease((h-5.5)/1.0)*ease((19.45-h)/.95);
 const reach=clamp((p-.5)*1.65,-.85,.85);
 return {x,y,visibility,reach,radius:room==='study'?13:room==='observatory'?11:17};
}
const NS='http://www.w3.org/2000/svg';
function el(parent,tag,attrs={}){
 const n=parent.ownerDocument.createElementNS(NS,tag);
 for(const [k,v] of Object.entries(attrs))n.setAttribute(k,String(v));
 parent.append(n);return n;
}
function set(n,attrs){for(const [k,v] of Object.entries(attrs))n.setAttribute(k,String(v));}
function show(n,v){n.setAttribute('display',v?'inline':'none');}
function makeGradient(defs,id,tag,attrs,stops){
 const g=el(defs,tag,{id,...attrs});for(const [offset,color,opacity]of stops)el(g,'stop',{offset,'stop-color':color,'stop-opacity':opacity});return 'url(#'+id+')';
}
const lerp=(a,b,t)=>a+(b-a)*t;
const hex=rgb=>'rgb('+rgb.map(x=>Math.round(clamp(x,0,255))).join(',')+')';
// Six stable routes per occurrence. The flock's local negative X axis is
// behind its leader; rotating that basis by the actual velocity keeps the V
// pointed forward on both horizontal and diagonal routes.
export function skyTrafficGeometry(kind,variant,t,extent){
 const [x0,y0,x1,y1]=extent, v=((variant||0)%6+6)%6;
 const right=v%2===0, diagonal=v>=2, slope=diagonal?(v<4?-.14:.14):0;
 const dx=(right?1:-1)*(x1-x0+100),dy=dx*slope;
 const startX=right?x0-50:x1+50, centerY=y0+(y1-y0)*.32;
 const x=startX+dx*t,y=centerY+dy*(t-.5);
 if(kind==='airplane'&&v>=4){
  // A head-on or tail-on view moves subtly toward the viewer or away,
  // while its changing apparent size conveys depth.
  return {x:lerp(x0+(x1-x0)*.38,x0+(x1-x0)*.62,t),y:centerY+(v===4?18:-18)*(t-.5),angle:0,scale:v===4?lerp(.32,1.05,t):lerp(1.05,.32,t),headOn:true};
 }
 return {x,y,angle:Math.atan2(dy,dx)*180/Math.PI,scale:1,headOn:false};
}
export function createAtmosphereRenderer(svg){
 const tree=svg.querySelector('[data-scene]'),roomLayer=tree.querySelector('[data-layer="room"]'),desk=tree.querySelector('[data-layer="desk-foreground"]');
 const defs=el(tree,'defs',{'data-atmosphere-defs':true}),uid='workshop-atmosphere';
 const url=id=>'url(#'+uid+'-'+id+')';
 for(const [id,w] of Object.entries(WINDOWS)){
  const mask=el(defs,'mask',{id:uid+'-'+id,maskUnits:'userSpaceOnUse',x:0,y:0,width:1536,height:865});
  el(mask,'rect',{width:1536,height:865,fill:'#000'});
  el(mask,'path',{d:w.outline,fill:'#fff'});
  el(mask,'path',{d:w.bars,stroke:'#000','stroke-width':w.width,fill:'none'});
  if(w.cut)el(mask,'path',{d:w.cut,fill:'#000'});
 }
 const horizonFeather=makeGradient(defs,uid+'-rainbow-horizon','linearGradient',
  {x1:'0%',y1:'0%',x2:'0%',y2:'100%'},[['0%','#fff',1],['81%','#fff',1],['93%','#fff',.62],['100%','#fff',0]]);
 for(const [id,w] of Object.entries(WINDOWS)){
  const clip=el(defs,'clipPath',{id:uid+'-horizon-'+id});el(clip,'rect',{x:0,y:0,width:1536,height:w.path.horizon});
  const fading=el(defs,'mask',{id:uid+'-rainbow-mask-'+id,maskUnits:'userSpaceOnUse',x:0,y:0,width:1536,height:865});
  el(fading,'rect',{width:1536,height:w.path.horizon,fill:horizonFeather});
 }
 const sunGlow=makeGradient(defs,uid+'-sun-glow','radialGradient',{},[['0%','#fff8c4',.9],['28%','#ffd18d',.68],['65%','#ffb363',.22],['100%','#ffb363',0]]);
 const duskGlow=makeGradient(defs,uid+'-dusk','linearGradient',{x1:'0%',y1:'0%',x2:'0%',y2:'100%'},[['0%','#fb9c67',.03],['50%','#ffc48a',.16],['100%','#ed7b45',.06]]);
 const nightSky=makeGradient(defs,uid+'-night','linearGradient',{x1:'0%',y1:'0%',x2:'0%',y2:'100%'},[['0%','#0a1d48',.88],['65%','#112341',.65],['100%','#13253c',.42]]);
 const moonGlow=makeGradient(defs,uid+'-moon','radialGradient',{},[['0%','#dce9ff',.48],['100%','#c6ddff',0]]);
 const cloudGlow=makeGradient(defs,uid+'-cloud','radialGradient',{},[['0%','#c1ced5',.57],['65%','#a5b6c6',.27],['100%','#9eafbc',0]]);
 const warmLamp=makeGradient(defs,uid+'-lamp','radialGradient',{},[['0%','#fff2ac',.42],['30%','#ffcf82',.25],['100%','#f7ac56',0]]);
 const beamGrad=makeGradient(defs,uid+'-beam','linearGradient',{x1:'0%',y1:'0%',x2:'0%',y2:'100%'},[['0%','#fff7d2',.53],['40%','#fff0c1',.43],['76%','#ffe2ac',.30],['100%','#ffd39a',.025]]);
 const deskGrad=makeGradient(defs,uid+'-desk','linearGradient',{x1:'0%',y1:'0%',x2:'0%',y2:'100%'},[['0%','#ffe6b0',.17],['60%','#ffcf8f',.28],['100%','#ffb776',0]]);
 function colorFilter(name){
  const f=el(defs,'filter',{id:uid+'-'+name,x:'-3%',y:'-3%',width:'106%',height:'106%','color-interpolation-filters':'sRGB'});
  return el(f,'feColorMatrix',{type:'matrix',values:'1 0 0 0 0 0 1 0 0 0 0 0 1 0 0 0 0 0 1 0'});
 }
 const plateColor=colorFilter('plate-light'),castColor=colorFilter('cast-light');
 // Registration by selector also covers equipment installed after this renderer
 // and temporary actors mounted while a stable lighting preset is active.
 // The status panels and board retain their own illuminated paint.
 const lightingRules=el(defs,'style');
 lightingRules.textContent=`
  svg[data-atmosphere="on"] :is([data-receiving-layer="machine"],[data-receiving-layer="outlet-support"],
    [data-receiving-layer="pipe-faces"],[data-receiving-layer="tray-lip"],[data-receiving-layer="roller-lip"]){
    filter:${url('plate-light')};
  }
  svg[data-atmosphere="on"] :is([data-receiving-layer="paper"],
    [data-layer="office-life"] > :is([data-life-layer],[data-courier-actor],
      [data-office-vehicle],[data-office-story-part="bell"])){
    filter:${url('cast-light')};
  }
 `;
 const blur=el(defs,'filter',{id:uid+'-soft',x:'-12%',y:'-12%',width:'124%',height:'124%'});el(blur,'feGaussianBlur',{stdDeviation:6});
 const deskMask=el(defs,'clipPath',{id:uid+'-worktop'});el(deskMask,'path',{d:'M435 544 H1070 V666 H1536 V865 H0 V666 H435Z'});
 const outside=el(tree,'g',{'data-atmosphere-layer':'window',display:'none','pointer-events':'none'});roomLayer.after(outside);
 const tinted=el(outside,'rect',{width:1536,height:865,fill:nightSky,opacity:0});
 const warm=el(outside,'rect',{width:1536,height:865,fill:duskGlow,opacity:0});
 const overcast=el(outside,'rect',{'data-weather-veil':true,width:1536,height:865,fill:'#72869b',opacity:0});
 const clouds=Array.from({length:5},()=>el(outside,'ellipse',{rx:145,ry:44,fill:cloudGlow,opacity:0}));
 const stars=Array.from({length:21},(_,i)=>el(outside,'circle',{r:i%5===0?1.8:1.05,fill:'#e2efff',opacity:0}));
 const sky=el(outside,'g',{'data-sky-bodies':true});
 const moonHalo=el(sky,'circle',{r:43,fill:moonGlow,opacity:0});
 const moon=el(sky,'circle',{r:10,fill:'#e0e8ed',opacity:0});
 const sunSet=el(sky,'g',{'data-sun-set':true});
 const halo=el(sunSet,'circle',{r:65,fill:sunGlow,opacity:0});
 const sun=el(sunSet,'circle',{r:17,fill:'#fff1b9',opacity:0});
 const weather=el(outside,'g',{'data-weather-particles':true});
 // Shared paint adds depth without filters or extra moving elements. The far
 // rain dissolves into the pane, while the near ribbons catch light at the tip.
 const slant={x1:'100%',y1:'0%',x2:'0%',y2:'100%'};
 const nearRain=makeGradient(defs,uid+'-near-rain','linearGradient',slant,
  [['0%','#d3e7ed',.05],['44%','#d8edf4',.52],['90%','#edf8fb',.96],['100%','#edf8fb',.52]]);
 const farRain=makeGradient(defs,uid+'-far-rain','linearGradient',slant,
  [['0%','#ccdfe8',.03],['48%','#dceef4',.46],['88%','#dceef4',.70],['100%','#e6f4f8',.36]]);
 const snowLight=makeGradient(defs,uid+'-snow-light','radialGradient',{cx:'41%',cy:'38%',r:'62%'},
  [['0%','#fffdf4',1],['44%','#f5f8f4',.83],['78%','#dae8ed',.44],['100%','#dae8ed',0]]);
 const rain=Array.from({length:150},(_,i)=>el(weather,'path',{stroke:i%4===0?nearRain:farRain,
  'stroke-width':i%4===0?2.1:1.3,'stroke-linecap':'round',opacity:0}));
 const snow=Array.from({length:48},(_,i)=>el(weather,'circle',{r:1.5+(i%4)*.62,fill:snowLight,opacity:0}));
 // An optically blended radial spectrum, not colored outlines. Brightness
 // tapers into sky on both edges and the horizon hides the lower legs.
 const spectrum=[['0%','#877ade',0],['83%','#a085e4',0],['86.2%','#ad91e6',.32],
  ['89%','#7d8fe3',.55],['91.1%','#79b9e6',.57],['93.2%','#8bcf9f',.54],
  ['95%','#e2db90',.62],['96.8%','#ffc489',.65],['98.25%','#ee938b',.55],['100%','#ef968f',0]];
 const rainbowColor=makeGradient(defs,uid+'-rainbow-spectrum','radialGradient',
  {gradientUnits:'userSpaceOnUse',cx:0,cy:0,r:1},spectrum);
 const rainbowSky=el(outside,'g',{'data-weather-rainbow':true,opacity:0});
 const rainbow=el(rainbowSky,'path',{d:'M-1 0 A1 1 0 0 1 1 0 Z',fill:rainbowColor});
 const balloonLight=makeGradient(defs,uid+'-balloon-sun','radialGradient',
  {cx:'31%',cy:'23%',r:'78%'},[['0%','#fff0cc',.48],['51%','#fff0cc',.10],['100%','#405c71',.34]]);
 const balloonBasket=makeGradient(defs,uid+'-balloon-basket','linearGradient',
  {x1:'0%',y1:'15%',x2:'100%',y2:'90%'},[['0%','#bf9b73',1],['56%','#8d755e',1],['100%','#736b60',1]]);
 const flash=el(outside,'rect',{width:1536,height:865,fill:'#e1ecff',opacity:0});
 const eventLayer=el(outside,'g',{'data-room-event':'none',display:'none'});
 const rays=el(tree,'g',{'data-atmosphere-layer':'sunbeams',display:'none','pointer-events':'none'});outside.after(rays);
 const beamPaths=Array.from({length:3},()=>el(rays,'path',{fill:beamGrad,filter:url('soft')}));
 const dust=Array.from({length:57},(_,i)=>el(rays,'circle',{r:1.05+(i%4)*.55,fill:'#fff4ce',opacity:0,'data-sun-dust':i}));
 const lamps=el(tree,'g',{'data-atmosphere-layer':'lamps',display:'none','pointer-events':'none'});rays.after(lamps);
 const lampGlows=[el(lamps,'ellipse',{rx:104,ry:125,fill:warmLamp}),el(lamps,'ellipse',{rx:104,ry:125,fill:warmLamp})];
 const desktop=el(tree,'g',{'data-atmosphere-layer':'desk-reflection',display:'none','pointer-events':'none','clip-path':url('worktop')});desk.after(desktop);
 const floorBeams=Array.from({length:3},()=>el(desktop,'path',{fill:deskGrad,filter:url('soft')}));
 const lights=[roomLayer,desk,tree.querySelector('[data-layer="near-tray-lips"]')].filter(Boolean);
 const casts=['chair','robot-body','foreground-arms','desk-props','props','intake-paper','behind-desk-storage'].map(x=>tree.querySelector('[data-layer="'+x+'"]')).filter(Boolean);
 const original=new Map(casts.map(n=>[n,n.style.filter]));
 let lastRoom=null,lastFilter='',lastFrame=-Infinity,lastEvent=null,parts=[],snapshot=null;
 function resetEvent(){eventLayer.replaceChildren();parts=[];lastEvent=null;set(eventLayer,{'data-room-event':'none'});show(eventLayer,false);}
 function initEvent(event){
  resetEvent();lastEvent=event.id+':'+event.serial;eventLayer.setAttribute('data-room-event',event.id);show(eventLayer,true);
  const make=()=>{const g=el(eventLayer,'g');parts.push(g);return g;};
  if(event.id==='balloon'){
   const g=make(),envelope='M-5.7 10 C-7.1 6 -12.1 2 -15.4 -3.6 C-20.4 -11.9 -21.2 -23.7 -14.3 -29.3 C-10.1 -32.7 -4.2 -34.4 0 -34.3 C4.2 -34.4 10.1 -32.7 14.3 -29.3 C21.2 -23.7 20.4 -11.9 15.4 -3.6 C12.1 2 7.1 6 5.7 10 Q0 12.3 -5.7 10Z';
   const silk=el(g,'g',{'data-balloon-envelope':true,opacity:.90});
   el(silk,'path',{d:envelope,fill:'#b98269'});
   el(silk,'path',{d:'M-12.8 -30.4 C-20 -23.5 -16.9 -10.4 -14 -4.1 L-6.5 7.4 C-10.8 -1.7 -12.1 -14.8 -10.1 -23.1 Q-9.5 -28.4 -7.3 -33Z',fill:'#c39b80'});
   el(silk,'path',{d:'M-5.7 10 C-12.9 -.4 -12.8 -26.4 -7.4 -33.2 Q-3.5 -34.3 0 -34.3 C-4.4 -25.2 -4.6 -2.9 -1.9 11Z',fill:'#d9ae79'});
   el(silk,'path',{d:'M-1.9 11 C-4.6 -2.9 -4.4 -25.2 0 -34.3 Q4.1 -34.4 7.4 -33.2 C12.8 -26.4 12.9 -.4 5.7 10Z',fill:'#b67967'});
   el(silk,'path',{d:'M5.3 10.1 C12.4 -3.1 12.6 -22.5 7.4 -33.2 Q11.7 -32 14.3 -29.3 C19.8 -21.4 17.3 -9.5 12.7 -2.4 L5.7 10Z',fill:'#be9a79'});
   el(silk,'path',{d:envelope,fill:balloonLight});
   el(silk,'path',{d:'M-5.3 10 Q-12 -2 -11.7 -16.5 Q-11.7 -28 -7.4 -33.2 M-1.9 11 Q-7 -14 0 -34.3 M5.4 10 Q12 -3 11.6 -18 Q11.3 -28 7.4 -33.2 M-15.4 -3.6 Q0 1.1 15.4 -3.6',fill:'none',stroke:'#e8cbb3','stroke-width':.55,opacity:.62});
   el(g,'path',{d:'M-5.7 10 Q0 12 5.7 10 L4.6 13.4 Q0 14.8 -4.6 13.4Z',fill:'#7e8077',opacity:.96});
   const rig=el(g,'g',{'data-balloon-basket':true,opacity:.81});
   el(rig,'path',{d:'M-4.5 12.9 L-4 18.6 M4.5 12.9 L4 18.6 M-1 13.7 L-1.8 18.2 M1.4 13.8 L2.4 18.2',fill:'none',stroke:'#727876','stroke-width':.65});
   el(rig,'path',{d:'M-5.1 18.3 Q0 17.4 5.1 18.3 L4.2 23.6 Q0 25 -4.1 23.6Z',fill:balloonBasket});
   el(rig,'path',{d:'M-4.4 20 Q0 21.3 4.5 20 M-4.3 21.5 Q0 22.8 4.4 21.5 M-4 23 Q0 24.1 4.2 23',fill:'none',stroke:'#d6b98c','stroke-width':.47,opacity:.62});
  }else if(event.id==='birds'||event.id==='solo-bird'){
   for(let i=0;i<(event.id==='birds'?7:1);i++){const g=make();el(g,'path',{d:'M-7 1 Q-4 -5 0 0 Q4 -5 7 1',stroke:'#424d55','stroke-width':1.8,fill:'none','stroke-linecap':'round'});}
  }else if(event.id==='airplane'){
   const g=make();
   if((event.variant||0)>=4){
    el(g,'path',{d:'M0 -12 Q3 -12 3 -5 L5 0 L18 5 L18 7 L4 5 L3 11 L8 14 L8 15 L0 13 L-8 15 L-8 14 L-3 11 L-4 5 L-18 7 L-18 5 L-5 0 L-3 -5 Q-3 -12 0 -12Z',fill:'#687982',stroke:'#dce5e5','stroke-width':.8});
   }else{
    el(g,'path',{d:'M-19 2 L-13 1 L-16 -5 L-13 -5 L-7 0 L2 0 L-2 -8 L1 -8 L8 0 L16 0 Q21 0 22 2 Q20 4 15 4 L7 4 L2 9 L-1 9 L1 4 L-11 4 L-15 6 L-18 6Z',fill:'#697b84',stroke:'#e4eceb','stroke-width':.7});
   }
  }else if(event.id==='leaf'){
   for(let i=0;i<6;i++){const g=make();el(g,'path',{d:'M-6 0 Q-3 -9 8 -6 Q6 5 -6 0Z',fill:i%2?'#d9a05b':'#b97b42',opacity:.85});el(g,'path',{d:'M-6 1L6 -5',stroke:'#765437','stroke-width':.7});}
  }else if(event.id==='fireflies'){
   for(let i=0;i<9;i++){const g=make();el(g,'circle',{r:9,fill:sunGlow});el(g,'circle',{r:1.7,fill:'#fff3ac'});}
  }else if(event.id==='satellite'){
   const g=make();el(g,'rect',{x:-4,y:-4,width:8,height:8,rx:1,fill:'#e4d7b7'});
   for(const x of [-19,7]){el(g,'rect',{x,y:-5,width:12,height:10,fill:'#638cb0',stroke:'#d1e4ee','stroke-width':.8});el(g,'path',{d:'M'+(x+4)+' -5V5 M'+(x+8)+' -5V5',stroke:'#b9d3e4','stroke-width':.6});}el(g,'path',{d:'M-7 0H7 M0 -4V-10',stroke:'#e0ddd0'});
  }else if(event.id==='meteor'){
   const g=make();el(g,'path',{d:'M-105 0H0',stroke:'#b6ddf9','stroke-width':2,'stroke-linecap':'round',opacity:.42});el(g,'path',{d:'M-42 0H0',stroke:'#ecf9ff','stroke-width':1.4,'stroke-linecap':'round'});el(g,'circle',{r:2.4,fill:'#fff'});
  }else{
   const g=make(),c=event.id==='butterfly'?'#eeb466':'#82bcb2';
   el(g,'path',{d:'M0 0 C-18 -16 -22 3 -4 6 C-12 19 -2 17 0 4 C2 17 12 19 4 6 C22 3 18 -16 0 0Z',fill:c,stroke:'#584d43','stroke-width':1});
   if(event.id==='dragonfly'){g.firstChild.setAttribute('d','M0 0 Q-23 -17 -22 -5 Q-18 0 0 3 Q22 -1 22 -8 Q18 -13 0 0 M0 1 Q-18 11 -20 4 Q-13 -2 0 1 Q17 -2 20 4 Q12 11 0 1');g.firstChild.setAttribute('opacity','.8');}
   el(g,'path',{d:'M0 -6V12',stroke:'#493e30','stroke-width':1.6,'stroke-linecap':'round'});
  }
 }
 function drawEvent(event,w){
  if(!event){if(lastEvent)resetEvent();return;}
  if(lastEvent!==event.id+':'+event.serial)initEvent(event);
  const t=event.progress,fade=ease(t/.08)*ease((1-t)/.12),[x0,y0,x1,y1]=w.extent;
  eventLayer.setAttribute('opacity',String(fade*.92));
  const across=lerp(x0-36,x1+36,t),top=y0+(y1-y0)*.27;
  parts.forEach((g,i)=>{
   let x=across,y=top,angle=0,scale=1;
   if(event.id==='balloon'){
    y=top+17-13*t+6*Math.sin(Math.PI*2*t);angle=2.7*Math.sin(Math.PI*2*t-.5);
    scale=.76+.11*Math.sin(Math.PI*t); // small depth change, never a foreground cutout
   }
   if(event.id==='birds'||event.id==='solo-bird'){
    const route=skyTrafficGeometry(event.id,event.variant,t,w.extent),r=route.angle*Math.PI/180;
    const rank=Math.ceil(i/2),side=i===0?0:(i%2?1:-1),back=-rank*18,lateral=side*rank*11;
    x=route.x+back*Math.cos(r)-lateral*Math.sin(r);y=route.y+back*Math.sin(r)+lateral*Math.cos(r)+2*Math.sin(t*15+i);
    scale=.78+.16*Math.sin(t*35+i);
   }
   if(event.id==='airplane'){
    const route=skyTrafficGeometry(event.id,event.variant,t,w.extent);
    x=route.x;y=route.y;angle=route.angle;scale=route.scale*.8;
   }
   if(event.id==='leaf'){x=x0+40+mod(t*170+i*57,x1-x0-65);y=y0+35+mod(t*220+i*39,y1-y0-45);angle=t*270+i*41;scale=.7;}
   if(event.id==='fireflies'){x=x0+25+mod(i*67+Math.sin(t*5+i)*26,x1-x0-50);y=y0+40+mod(i*43+Math.cos(t*4+i)*18,y1-y0-60);scale=.45+.45*Math.sin(t*24+i)**2;}
   if(event.id==='satellite'){y=top+20*Math.sin(t*2);angle=-13;scale=.7;}
   if(event.id==='meteor'){y=y0+35+t*105;angle=15;scale=.83;}
   if(event.id==='butterfly'||event.id==='dragonfly'){y=top+50*Math.sin(t*8)+20*Math.sin(t*17);angle=15*Math.sin(t*12);scale=(event.id==='butterfly'?.85:.67)*(.58+.42*Math.abs(Math.sin(t*62)));}
   g.setAttribute('transform','translate('+x+' '+y+') rotate('+angle+') scale('+scale+')');
  });
 }
 function applyFilter(rgb,room){
  const key=rgb.map(v=>v.toFixed(2)).join('/')+room;
  if(key===lastFilter)return;lastFilter=key;
  const matrix=values=>[values[0],0,0,0,0,0,values[1],0,0,0,0,0,values[2],0,0,0,0,0,1,0].join(' ');
  plateColor.setAttribute('values',matrix(rgb));
  castColor.setAttribute('values',matrix(rgb.map(v=>.37+.63*v)));
  for(const layer of lights)layer.setAttribute('filter',url('plate-light'));
  for(const layer of casts){
   const type=layer.getAttribute('data-layer'),isRobot=['chair','robot-body','foreground-arms'].includes(type);
   const base=isRobot&&room==='observatory'?' brightness(.91) saturate(.87)':isRobot&&room==='conservatory'?' sepia(.075) saturate(1.03) brightness(1.025)':'';
   layer.style.filter=url('cast-light')+base;
  }
 }
 function clear(){
  if(snapshot===null&&lastRoom===null)return;
  for(const node of [outside,rays,lamps,desktop])show(node,false);
  for(const layer of lights)layer.removeAttribute('filter');
  for(const layer of casts)layer.style.filter=original.get(layer)||'';
  resetEvent();lastRoom=null;lastFilter='';lastFrame=-Infinity;snapshot=null;
  delete svg.dataset.atmosphere;delete svg.dataset.atmosphereTime;delete svg.dataset.atmosphereWeather;
 }
 function draw(frame){
  if(!frame){clear();return false;}
  snapshot=frame;
  const {room,light,weather:wx,event,elapsed}=frame,w=WINDOWS[room];
  if(room!==lastRoom){
   outside.setAttribute('mask',url(room));sunSet.setAttribute('clip-path',url('horizon-'+room));
   rainbowSky.setAttribute('clip-path',url('horizon-'+room));
   rainbowSky.setAttribute('mask',url('rainbow-mask-'+room));
   const [x,y,r]=room==='conservatory'?[874,579,487]:[w.x+24,w.path.horizon+51,169];
   rainbow.setAttribute('transform','translate('+x+' '+y+') scale('+r+')');
   lastRoom=room;lastFilter='';lastFrame=-Infinity;resetEvent();
  }
  // Filters and particle transforms are rate limited, avoiding hundreds of
  // mutations per RAF. Independent work animations keep their own clock.
  if(elapsed-lastFrame<38&&(event?event.id+':'+event.serial:null)===lastEvent)return false;
  lastFrame=elapsed;
  svg.dataset.atmosphere='on';svg.dataset.atmosphereTime=light.label;svg.dataset.atmosphereWeather=wx.kind;
  const dim=1-wx.coverage*.12-wx.strength*.07,lightning=wx.lightning*.07;
  applyFilter(light.rgb.map(v=>clamp(v*dim+lightning,.36,1.13)),room);
  show(outside,true);set(tinted,{opacity:light.night*(room==='observatory'?.24:.5)});set(warm,{opacity:light.warmth*(1-wx.coverage*.65)});
  set(overcast,{opacity:wx.coverage*.19+wx.strength*.30});
 const sg=sunGeometry(light,room),sunPower=sg.visibility*(1-wx.coverage*.84)*(1-wx.strength*.94);
  const isOrbit=room==='observatory';
  const sunInView=sunPower*(1-wx.rainbow); // a rainbow faces away from the sun
  set(halo,{cx:sg.x,cy:sg.y,r:sg.radius*4.5,opacity:sunInView*(isOrbit?.38:.82)});
  set(sun,{cx:sg.x,cy:sg.y,r:sg.radius,fill:hex([255,lerp(249,190,light.warmth),lerp(219,100,light.warmth)]),opacity:sunInView*(isOrbit?.13:.93)});
  const [moonX,moonY]=w.moon||[w.x+w.rx*.56,w.y-w.ry*.57];
  set(moonHalo,{cx:moonX,cy:moonY,opacity:!isOrbit?ease((light.night-.4)/.45)*.7:0});
  set(moon,{cx:moonX,cy:moonY,opacity:!isOrbit&&room!=='study'?ease((light.night-.4)/.45)*.76:0});
  const [x0,y0,x1,y1]=w.extent;
  stars.forEach((n,i)=>set(n,{cx:x0+18+mod(i*93+11,x1-x0-36),cy:y0+12+mod(i*37+7,(y1-y0)*.4),
   opacity:(room==='study'?0:light.night*(1-wx.coverage)*(.28+.36*Math.sin(elapsed/1400+i)**2))}));
  clouds.forEach((n,i)=>set(n,{cx:x0-150+mod(elapsed/(180+i*20)+i*179,x1-x0+300),cy:y0+65+i%3*39,
   rx:116+i%3*32,ry:29+i%2*16,opacity:wx.coverage*(room==='study'?.38:.84)}));
  rain.forEach((n,i)=>{
   if((wx.kind!=='rain'&&wx.kind!=='storm')||i>=(w.rain||65)){n.setAttribute('opacity','0');return;}
   const x=x0+mod(i*97-elapsed*.042,x1-x0+30),y=y0-30+mod(i*61+elapsed*(.39+i%5*.028),y1-y0+60),len=21+i%6*5;
   set(n,{d:'M'+x+' '+y+' l-7 '+len,opacity:wx.strength*(.33+i%5*.09)});
  });
  snow.forEach((n,i)=>{
   if(wx.kind!=='snow'){n.setAttribute('opacity','0');return;}
   const y=y0-10+mod(i*67+elapsed*(.022+i%5*.005),y1-y0+20);
   const x=x0+mod(i*89+22*Math.sin(elapsed/1300+i),x1-x0);
   set(n,{cx:x,cy:y,opacity:wx.strength*(.4+i%4*.14)});
  });
  rainbowSky.setAttribute('opacity',String(wx.rainbow*.79));
  flash.setAttribute('opacity',String(wx.lightning*.24));
  drawEvent(event,w);
  // Shafts originate just inside the illuminated window. Moving sunlight and
  // corresponding oblique patches on the desk share one geometric direction.
  const beamPower=sunPower*w.beam*(.25+.64*light.warmth);
  show(rays,beamPower>.017);show(desktop,beamPower>.017);
  rays.setAttribute('opacity',String(beamPower));desktop.setAttribute('opacity',String(beamPower*.9));
  const shift=-sg.reach*745,endY=710,midY=520;
  beamPaths.forEach((n,i)=>{
   const sx=clamp(sg.x+(i-1)*38,x0+14,x1-14),sy=sg.y+15+i*9;
   const ex=clamp(sx+shift+(i-1)*75,160,1376),half=41+i*15;
   n.setAttribute('d','M'+(sx-9)+' '+sy+' L'+(sx+9)+' '+sy+' L'+(ex+half)+' '+endY+' L'+(ex-half)+' '+endY+'Z');
   const m=lerp(sx,ex,(midY-sy)/(endY-sy)),a=half*.78;
   floorBeams[i].setAttribute('d','M'+(m-a)+' '+midY+' L'+(m+a)+' '+midY+' L'+(ex+half+10)+' '+(endY+38)+' L'+(ex-half-10)+' '+(endY+38)+'Z');
  });
  dust.forEach((n,i)=>{
   const index=i%3,sx=clamp(sg.x+(index-1)*38,x0+14,x1-14),sy=sg.y+15+index*9;
   const ex=clamp(sx+shift+(index-1)*75,160,1376),half=41+index*15;
   const t=.09+mod(i*.173+elapsed/(130000+i*317),.87),width=lerp(7,half*.72,t);
   const side=Math.sin(i*7.3+elapsed/(2400+i*57))*.82;
   const x=lerp(sx,ex,t)+width*side,y=lerp(sy,520,t)+Math.sin(i+elapsed/3200)*3.2;
   set(n,{cx:x,cy:y,opacity:.25+.58*Math.sin(i*2.5+elapsed/3700)**2});
  });
  show(lamps,light.night>.04&&w.lamps.length>0);
  lampGlows.forEach((n,i)=>{const point=w.lamps[i];show(n,!!point);if(point)set(n,{cx:point[0],cy:point[1],opacity:light.night*.78});});
  return true;
 }
 function dispose(){clear();for(const n of [outside,rays,lamps,desktop,defs])n.remove();}
 return {draw,clear,dispose,snapshot:()=>snapshot};
}
