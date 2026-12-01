// Registered sleeves, panels and optics from the approved background cast.
// All registration lives in SVG coordinates; the original rigs own motion.
const NS='http://www.w3.org/2000/svg';
const SIZE=[1122,1402];
const src=(box,outline,{mirror=false,axis=false}={})=>({box,outline,mirror,axis});
const strip=(box,outline)=>src(box,outline,{axis:true});
const atlas={
  bell:{
    head:src([183,111,592,361],
      'M191 231 Q203 169 245 151L338 116Q350 112 387 116L618 130Q683 136 711 170Q748 192 768 244L766 382Q751 428 710 455L683 467L275 455L223 450Q198 424 187 380Z',{mirror:true}),
    torso:src([151,466,665,552],
      'M250 470Q283 461 326 471L650 476Q702 484 733 524Q768 571 774 632L809 880L812 927L811 1003Q784 1020 741 1016L189 1014L151 996L153 944Q173 899 185 854L209 629L216 532Z',{mirror:true}),
    'upper-arm':strip([836,554,105,102],'M845 570L861 556Q902 560 928 579L938 602L900 646L864 654L840 633Z'),
    forearm:strip([885,478,89,112],'M887 547L909 513L947 480L972 511L964 539L930 580L906 586Z'),
    wheel:src([181,1038,117,207],'M229 1042Q258 1039 275 1074Q296 1117 296 1169Q295 1232 265 1243Q234 1251 213 1231Q187 1197 184 1150Q178 1093 196 1061Z')
  },
  lark:{
    head:src([388,12,283,169],
      'M393 127Q401 113 436 86Q474 58 515 61Q569 61 621 77L642 45L657 18Q663 9 670 19L664 37L650 70L644 85Q661 94 667 103Q666 122 640 134Q616 146 574 160Q544 172 502 173Q451 168 420 148Z'),
    torso:src([442,176,186,374],
      'M508 178L565 178L564 198L557 216Q586 225 610 247Q627 274 622 298L610 379L602 471L592 520Q588 542 570 547L553 542L534 490L519 442L497 391L471 355L459 313L447 252Q462 224 505 217L514 209Z'),
    'upper-arm':strip([386,326,53,119],'M413 328L437 339L407 437L387 442Z'),
    forearm:strip([367,480,45,177],'M375 486L395 481L407 496L411 637L400 654L384 648L371 614Z'),
    'upper-leg':strip([460,621,55,200],'M474 621L511 625L512 719L503 810L477 820L465 806L462 686Z'),
    shin:strip([428,968,52,211],'M460 971L478 981L457 1050L445 1168L429 1178L428 1125L440 1025Z')
  },
  pip:{
    head:src([274,45,526,456],
      'M278 292Q291 212 331 145Q366 89 421 69Q467 48 530 48Q607 50 668 93Q727 134 755 205Q782 223 790 252Q797 290 789 319L766 336Q749 410 704 447Q679 472 634 482L610 493L495 498Q417 498 363 461Q314 422 291 352Z'),
    torso:src([375,486,378,385],
      'M467 489L642 489L664 513Q701 518 720 530L736 572L747 628L741 746Q734 804 709 829Q670 863 614 861L494 855Q433 841 401 814Q380 780 381 738L389 641L418 609L431 557L440 536Q452 516 467 513Z'),
    'upper-arm':strip([287,610,64,71],'M325 610L350 622L330 659L312 679L288 667Z'),
    forearm:strip([254,699,61,113],'M269 700L293 706L311 728L311 794L291 811L260 806L254 790L257 737Z'),
    'upper-leg':strip([436,860,76,99],'M467 862L511 866L504 910L493 946L447 958L438 927Z'),
    shin:strip([370,1032,76,133],'M410 1034L444 1057L434 1094L411 1141L402 1164L372 1161L371 1120Z')
  },
  spool:{
    head:src([150,141,748,286],
      'M151 289Q152 253 178 232Q230 188 317 169Q390 150 508 146Q667 142 756 173Q851 202 880 239Q894 258 893 290Q892 316 878 334Q842 364 767 377Q698 390 632 394L628 414L424 423L420 398Q296 390 242 370Q180 350 160 321Z'),
    torso:src([165,421,703,628],
      'M411 426L640 426L669 437Q726 444 760 472Q785 491 806 524L820 562Q831 626 832 705L842 861L864 977L865 1019Q796 1045 726 1044L270 1047L180 1024L168 984L176 931L204 877L220 803L239 729L268 698L309 670L345 636L360 601L355 561L325 527L274 506L244 502Q271 461 323 444Z'),
    'upper-arm':strip([93,623,94,112],'M143 626L184 638L168 668L138 698L101 731L94 711L112 675Z'),
    forearm:strip([104,766,146,133],'M119 771L147 768L216 806L247 833L241 862L215 893L187 883L132 849L106 813Z'),
    wheel:src([219,1070,92,183],'M257 1072Q284 1072 299 1111L307 1182Q298 1224 274 1246Q250 1255 231 1222L222 1179Q214 1131 244 1086Z')
  },
  'service-spool':{
    head:src([157,31,776,420],
      'M161 304Q167 278 202 253Q274 195 412 169Q549 144 704 159L718 177Q730 154 742 114Q769 64 811 46Q823 29 839 37Q850 45 845 58Q837 72 821 71Q784 90 765 126L745 170L765 181Q836 201 880 239Q919 266 928 297L927 340Q918 379 868 404Q798 436 682 441L406 443Q302 443 226 409Q181 385 166 347Z'),
    torso:src([194,435,691,802],
      'M414 437L683 437L686 480Q759 483 804 515Q825 532 824 544L814 581Q817 638 857 654L876 711L882 866L870 905Q824 873 782 891Q733 914 709 986L697 1094L687 1174Q650 1216 603 1228Q513 1245 409 1213L342 1176L337 1082L329 1008Q312 924 261 905Q236 896 198 918L200 795L207 702Q237 664 264 656L275 612L279 571L272 547Q304 502 360 488L410 481Z'),
    'upper-arm':strip([109,614,108,112],'M164 615L214 629L192 669L170 696L110 725L115 703L136 671Z'),
    forearm:strip([66,687,116,111],'M141 690Q161 687 177 715L164 747L132 774L83 792L68 763L87 723Z'),
    wheel:src([171,958,90,260],'M211 961Q242 964 250 1020L257 1124Q247 1200 221 1215Q196 1215 184 1180L174 1098Q167 1027 187 976Z')
  }
};
let serial=0;
function element(parent,tag,attrs={}) {
  const node=parent.ownerDocument.createElementNS(NS,tag);
  for(const key of Object.keys(attrs))node.setAttribute(key,String(attrs[key]));
  parent.append(node);
  return node;
}
export function photoMatrix({box,mirror,axis},[tx,ty,tw,th]) {
  const [sx,sy,sw,sh]=box;
  if(axis){
    const x=tw/sh,y=th/sw;
    return [0,y,x,0,tx-x*sy,ty-y*sx];
  }
  const x=tw/sw*(mirror?-1:1),y=th/sh;
  return [x,0,0,y,tx+(mirror?tw:0)-x*sx,ty-y*sy];
}
export function mountColleaguePart(parent,cast,part,target,fallback=null) {
  const art=atlas[cast]?.[part];
  if(!art||!parent?.ownerDocument?.documentElement)return null;
  const id='office-photo-'+(++serial);
  const root=element(parent,'g',{opacity:0,'pointer-events':'none','data-photoreal-load':'pending'});
  const clip=element(element(root,'defs'),'clipPath',{id,clipPathUnits:'userSpaceOnUse'});
  element(clip,'path',{d:art.outline});
  const transform=element(root,'g',{transform:'matrix('+photoMatrix(art,target).join(' ')+')'});
  const image=element(transform,'image',{x:0,y:0,width:SIZE[0],height:SIZE[1],preserveAspectRatio:'none',
    'clip-path':'url(#'+id+')','data-photoreal-part':part,'data-photoreal-character':cast});
  let loaded=false;
  image.addEventListener('load',()=>{
    loaded=true;root.setAttribute('data-photoreal-load','ready');root.setAttribute('opacity','1');
    if(fallback)fallback.setAttribute('visibility','hidden');
  },{once:true});
  image.addEventListener('error',()=>{
    loaded=false;root.setAttribute('data-photoreal-load','failed');root.setAttribute('opacity','0');
    if(fallback)fallback.removeAttribute('visibility');
  },{once:true});
  image.setAttribute('href',new URL('../assets/photoreal-background/'+cast+'.webp',import.meta.url).href);
  return {root,ready:()=>loaded};
}
export function mountColleagueBone(parent,cast,part,width) {
  if(!atlas[cast]?.[part]||!parent?.ownerDocument?.documentElement)return null;
  const bone=element(parent,'g');
  const model=mountColleaguePart(bone,cast,part,[1,-width/2,98,width]);
  return (a,b)=>{
    const dx=b.x-a.x,dy=b.y-a.y,angle=Math.atan2(dy,dx)*180/Math.PI,len=Math.hypot(dx,dy);
    bone.setAttribute('transform','translate('+a.x+' '+a.y+') rotate('+angle+') scale('+len/100+' 1)');
    return model.ready();
  };
}
