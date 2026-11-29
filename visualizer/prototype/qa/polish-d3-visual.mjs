// Capture and decode all four actual Chromium presentations using the qualified D1 phase definitions.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {mkdir, readFile, readdir, writeFile} from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {baseline, click, configure, sha} from './polish-d1-browser.mjs';
import {setup} from './polish-a-review-browser.mjs';

const [mode, rawOutput, sourcePin, rawControlled, calibrationScript] = process.argv.slice(2);
assert.ok(['--controlled','--decode','--affordances','--bind'].includes(mode) && rawOutput && (/^[a-f0-9]{40}$/.test(sourcePin??'') || (['--controlled','--affordances'].includes(mode) && sourcePin==='working')),
  'Usage: node qa/polish-d3-visual.mjs --controlled|--affordances OUTPUT PIN | --decode NATIVE_OUTPUT PIN CONTROLLED_OUTPUT D1_GEOMETRY_SCRIPT');
const out=path.resolve(rawOutput), repo=fileURLToPath(new URL('../../../',import.meta.url));
const git=(...args)=>execFileSync('git',args,{cwd:repo,maxBuffer:32*1024*1024});
if(sourcePin!=='working')assert.equal(git('rev-parse','--verify',sourcePin+'^{commit}').toString().trim(),sourcePin);
const load=async f=>JSON.parse(await readFile(f,'utf8'));
const save=(name,obj)=>writeFile(path.join(out,name),JSON.stringify(obj,null,2)+'\n');
const driverSha256=sha(await readFile(fileURLToPath(import.meta.url)));
if(mode==='--controlled'){
  await mkdir(out,{recursive:true});
  assert.deepEqual(await readdir(out), [], 'Use a fresh output directory');
  execFileSync(process.execPath,[fileURLToPath(new URL('./polish-d1-browser.mjs',import.meta.url)),out],{stdio:'inherit'});
  const receipt=await load(path.join(out,'browser.json'));
  assert.ok(receipt.completed && receipt.samples.length===9 && receipt.files.length===45);
  const served=Object.keys(receipt.sources);
  if(sourcePin!=='working')git('diff','--quiet',sourcePin,'--',...served);
  for(const rel of served){
    if(sourcePin!=='working')git('cat-file','-e',sourcePin+':'+rel);
    assert.equal(sha(await readFile(path.join(repo,rel))),receipt.sources[rel],rel);
  }
  for(const {file,sha256} of receipt.files)assert.equal(sha(await readFile(path.join(out,file))),sha256,file);
  // Two exact phase sheets; each original is preserved and indexed in browser.json.
  execFileSync('python',['-c',String.raw`
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import json,sys
p=Path(sys.argv[1]); src=json.loads((p/'browser.json').read_text())
phase=['wide','enter','hold','return','settled']
for group,rows in [('a',src['samples'][:4]),('b',src['samples'][4:])]:
    img=Image.new('RGB',(1700,216*len(rows)),'#202222'); d=ImageDraw.Draw(img)
    for row,s in enumerate(rows):
        for col,name in enumerate(phase):
            file=s['cast']+'-'+s['action']+'-'+name+'.jpg'
            with Image.open(p/file) as frame:
                frame.thumbnail((340,191),Image.Resampling.LANCZOS)
                x,y=col*340,row*216;img.paste(frame,(x,y+25))
                d.text((x+5,y+5),s['cast']+' / '+s['action']+' / '+name,fill='white')
    img.save(p/('controlled-'+group+'.jpg'),quality=94)
`,out],{stdio:'inherit'});
  await save('controlled-verification.json',{sourcePin,driverSha256,servedCount:served.length,originals:receipt.files.length,
    browserSha256:sha(await readFile(path.join(out,'browser.json'))),sheets:await Promise.all(['a','b'].map(async key=>{
      const file='controlled-'+key+'.jpg';return {file,sha256:sha(await readFile(path.join(out,file)))};}))});
}else if(mode==='--affordances'){
  await mkdir(out,{recursive:true});
  assert.deepEqual(await readdir(out),[],'Use a fresh output directory');
  const h=await setup({baseline}),captures=[];
  async function tabTo(page,selector){
    for(let n=0;n<90;n++){
      if(await page.locator(selector).evaluate(e=>e===document.activeElement))return;
      await page.keyboard.press('Tab');
    }
    throw Error('No keyboard path to '+selector);
  }
  try {
    for(const [cast,kind] of [['pixel','completed'],['nexus','dispatch'],['atlas','review'],['aureus','continuity']]){
      const {page,context}=await h.pageFor('current',{controlled:true,viewport:{width:1440,height:900}});
      try{
        await configure(page,cast);
        const selector='[data-status-target="'+kind+'"]',target=page.locator(selector),svg=page.locator('#workstation');
        const stem=cast+'-'+kind, row={cast,kind,images:{}};
        async function shot(phase){
          const file=stem+'-'+phase+'.jpg';
          const bytes=await svg.screenshot({path:path.join(out,file),type:'jpeg',quality:94});
          row.images[phase]={file,sha256:sha(bytes)};
        }
        await shot('rest');
        if(cast!=='aureus'){
          await click(page,'load-example');
          await page.waitForFunction(()=>!!pixelPreview.getObservation(),null,{polling:50});
        }
        await target.evaluate(el=>el.scrollIntoView({block:'nearest',behavior:'instant'}));
        const box=await target.boundingBox();
        assert.ok(box && box.width>0 && box.height>0);
        const x=box.x+box.width/2,y=box.y+box.height/2;
        row.stageCSS=await svg.boundingBox();
        await shot('before-hover');
        await page.mouse.move(x,y);
        assert.ok(await target.evaluate((el,{x,y})=>el.contains(document.elementFromPoint(x,y)),{x,y}));
        row.hoverStyle=await target.evaluate(el=>({fill:getComputedStyle(el).backgroundColor,border:getComputedStyle(el).borderColor}));
        await shot('hover');
        await page.mouse.move(1,1);
        await tabTo(page,selector);
        await page.keyboard.press('Enter');
        assert.equal(await page.locator('#work-view').inputValue(),kind);
        await tabTo(page,'#work-return'); await page.keyboard.press('Enter');
        assert.ok(await target.evaluate(el=>el===document.activeElement));
        await shot('returned-focus');
        row.focusVisible=await target.evaluate(el=>el.matches(':focus-visible'));
        assert.ok(row.focusVisible);
        row.targetCSS=box;captures.push(row);
      }finally{await context.close();}
    }
    assert.deepEqual(h.errors,[]);
    const paths=Object.keys(h.sources.current);
    if(sourcePin!=='working')git('diff','--quiet',sourcePin,'--',...paths);
    for(const rel of paths){
      if(sourcePin!=='working')git('cat-file','-e',sourcePin+':'+rel);
      assert.equal(sha(await readFile(path.join(repo,rel))),h.sources.current[rel]);
    }
    await save('affordances.json',{sourcePin,driverSha256,browser:h.browser.version(),captures,sources:h.sources.current,
      method:'Resting scene, actual mouse hover and keyboard Enter/Return-to-scene focus for one physical destination on each cast/room, captured through the normal stage.'});
    execFileSync('python',['-c',String.raw`
from pathlib import Path
from PIL import Image,ImageDraw
import json,sys,numpy as np
p=Path(sys.argv[1]);s=json.loads((p/'affordances.json').read_text());out=Image.new('RGB',(1800,4*280),'#202222');d=ImageDraw.Draw(out);metrics=[]
for row,r in enumerate(s['captures']):
    src=Image.open(p/r['images']['before-hover']['file']).convert('RGB');dst=Image.open(p/r['images']['hover']['file']).convert('RGB')
    stage,target=r['stageCSS'],r['targetCSS'];sx,sy=src.width/stage['width'],src.height/stage['height']
    x=(target['x']-stage['x'])*sx;y=(target['y']-stage['y'])*sy;w=target['width']*sx;h=target['height']*sy
    box=(round(x+5),round(y+5),round(x+w-5),round(y+h-5));a=np.array(src.crop(box),dtype=float);b=np.array(dst.crop(box),dtype=float)
    lum=np.array([.2126,.7152,.0722]);ratio=np.std(b@lum)/max(1,np.std(a@lum));mae=np.abs(a-b).mean()
    assert ratio>.65 and mae<38,(r['cast'],ratio,mae)
    metrics.append({'cast':r['cast'],'facet':r['kind'],'interiorPixelBox':box,'luminanceStdRatio':float(ratio),'meanAbsoluteRgbDelta':float(mae),'hoverStyle':r['hoverStyle']})
    for col,(k,im) in enumerate(r['images'].items()):
        with Image.open(p/im['file']) as f:
            f.thumbnail((450,253),Image.Resampling.LANCZOS);x,y=col*450,row*280
            out.paste(f,(x,y+25));d.text((x+5,y+5),r['cast']+' / '+r['kind']+' / '+k,fill='white')
out.save(p/'affordance-contact.jpg',quality=94)
(p/'hover-pixels.json').write_text(json.dumps({'method':'Matched source/room/clock before and during actual mouse hover; inspected target interior omitting five image pixels of outline. Luminance standard deviation and RGB difference measure preservation of the original physical paint.','metrics':metrics},indent=2)+'\n')
`,out],{stdio:'inherit'});
  }finally{await h.close();}
}else if(mode==='--bind'){
  const files=await readdir(out);
  const sourceReceipt=files.includes('affordances.json')?'affordances.json':'browser.json';
  const captured=await load(path.join(out,sourceReceipt));
  const paths=Object.keys(captured.sources);
  assert.ok(paths.length>0);
  git('diff','--quiet',sourcePin,'--',...paths);
  for(const rel of paths){
    git('cat-file','-e',sourcePin+':'+rel);
    assert.equal(sha(await readFile(path.join(repo,rel))),captured.sources[rel],rel);
  }
  await save('bound-source.json',{sourcePin,sourceReceipt,sha256:sha(await readFile(path.join(out,sourceReceipt))),paths:paths.length});
}else{
  assert.ok(rawControlled && calibrationScript,'Both the controlled reference and retained D1 calibration script are required');
  const controlled=path.resolve(rawControlled);
  const receipt=await load(path.join(out,'native.json')), ctrl=await load(path.join(controlled,'bound-source.json'));
  assert.ok(receipt.completed && receipt.rows.length===4 && receipt.sourcePin===sourcePin && ctrl.sourcePin===sourcePin);
  const original=await readFile(calibrationScript), decoderSha256=sha(original);
  assert.equal(decoderSha256,'39998f3935e9dec5b5365e1ffd7818ca69abec39231cb532ebfa7ffe94acbb4e');
  // Keep D1's algorithm byte-for-byte apart from the explicit controlled-reference directory.
  const hardcoded="controlled=p.parent/'controlled-02'";
  const decode=original.toString('utf8');
  assert.equal(decode.split(hardcoded).length,2);
  execFileSync('python',['-c',decode.replace(hardcoded,'controlled=Path(sys.argv[2])'),out,controlled],{stdio:'inherit'});
  const geometry=await load(path.join(out,'decoded-geometry.json'));
  assert.deepEqual(geometry.videos.map(v=>v.cast),['pixel','nexus','atlas','aureus']);
  const media=[];
  for(const row of receipt.rows){
    const movie=path.join(out,row.video.file), trace=path.join(out,row.trace.file);
    assert.equal(sha(await readFile(movie)),row.video.sha256);
    assert.equal(sha(await readFile(trace)),row.trace.sha256);
    const info=JSON.parse(execFileSync('ffprobe',['-v','error','-count_frames','-show_entries',
      'format=duration:stream=codec_type,codec_name,width,height,nb_read_frames','-of','json',movie]));
    assert.equal(info.streams.length,1);assert.equal(info.streams[0].codec_name,'vp8');
    assert.deepEqual([info.streams[0].width,info.streams[0].height],[1440,900]);
    const g=geometry.videos.find(v=>v.cast===row.cast);
    assert.deepEqual(g.frames.map(f=>f.phase),['wide','push','hold','return','settled']);
    assert.ok(g.frames.every((f,i,a)=>!i || f.pts>a[i-1].pts));
    media.push({cast:row.cast,...row.video,trace:row.trace,frames:Number(info.streams[0].nb_read_frames),
      durationSeconds:Number(info.format.duration),holdMagnification:g.frames[2].estimatedMagnification});
  }
  // Inspect additional intermediate frames from the video itself at regular encoded-time intervals.
  execFileSync('python',['-c',String.raw`
from pathlib import Path
from PIL import Image, ImageDraw
import io,json,sys,subprocess
p=Path(sys.argv[1]);src=json.loads((p/'decoded-geometry.json').read_text())
for i,v in enumerate(src['videos']):
    times=[f['pts'] for f in v['frames']];x,y,w,h=v['stageBoxAt432px'];n=8
    pts=[times[0]+(times[-1]-times[0])*j/(n-1) for j in range(n)]
    sheet=Image.new('RGB',(4*410,2*260),'#202222');draw=ImageDraw.Draw(sheet)
    for j,t in enumerate(pts):
        data=subprocess.check_output(['ffmpeg','-v','error','-threads','2','-ss',str(max(0,t-.015)),'-i',str(p/v['file']),'-frames:v','1','-f','image2pipe','-vcodec','png','-'])
        with Image.open(io.BytesIO(data)) as frame:
            b=[round(z*1440/432) for z in (x,y,x+w,y+h)]
            frame=frame.crop(b).resize((410,231),Image.Resampling.LANCZOS)
            px,py=j%4*410,j//4*260;sheet.paste(frame,(px,py+25));draw.text((px+4,py+5),f"{v['cast']} / requested {t:.2f}s",fill='white')
    sheet.save(p/(v['cast']+'-motion.jpg'),quality=94)
`,out],{stdio:'inherit'});
  const assets=['decoded-geometry.json','native-geometry-contact.jpg',...media.map(r=>r.cast+'-motion.jpg')];
  const hashes={};for(const f of assets)hashes[f]=sha(await readFile(path.join(out,f)));
  await save('native-verification.json',{sourcePin,driverSha256,decoderSha256,media,hashes,
    method:'Decoded encoded PTS and registered peripheral room pixels determine the five geometry phases. Eight supplemental frames per robot are regular requested video times across that interval. The native recordings contain no audio.'});
}
