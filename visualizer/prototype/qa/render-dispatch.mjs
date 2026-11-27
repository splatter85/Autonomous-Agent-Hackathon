// Optional renderer for the non-browser listener fixture. It captures the live
// SVG tree, including its real arm/depth order and mounted props, on a fixed clock.
import {createRequire} from 'node:module';
import {tmpdir} from 'node:os';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {spawnSync} from 'node:child_process';
import {copyFileSync,mkdirSync,mkdtempSync,rmSync,writeFileSync} from 'node:fs';

const require = createRequire(import.meta.url);
const xml = value => String(value).replaceAll('&','&amp;').replaceAll('"','&quot;').replaceAll('<','&lt;');

export async function renderDispatch({stage,start,tick,app,pageURL,destination}) {
  const sharp = require('sharp');
  const work = mkdtempSync(path.join(tmpdir(),'pixel-dispatch-'));
  const assetRoot = fileURLToPath(new URL('../assets/',pageURL));
  const copied = new Set();
  let frames = 0;
  function asset(href) {
    if (href.startsWith('#')) return href;
    const original = fileURLToPath(new URL(href,pageURL));
    const relative = path.relative(assetRoot,original);
    if (relative.startsWith('..') || path.isAbsolute(relative)) throw new Error('Unexpected external image');
    const local = path.join(work,'assets',relative);
    if (!copied.has(original)) {
      mkdirSync(path.dirname(local),{recursive:true});
      copyFileSync(original,local);
      copied.add(original);
    }
    return 'assets/' + relative.split(path.sep).join('/');
  }
  function serialize(el) {
    const a = Object.fromEntries(el.attributes);
    if (a.display==='none' || a.visibility==='hidden' || a.opacity==='0') return '';
    if (a.href) { a['xlink:href']=asset(a.href); delete a.href; }
    if (el===stage) {
      a.width=1024; a.height=576;
      delete a.id;
    }
    const attributes = Object.entries(a).map(([k,v])=>' '+k+'="'+xml(v)+'"').join('');
    return '<'+el.tagName+attributes+'>'+xml(el.textContent||'')+el.children.map(serialize).join('')+'</'+el.tagName+'>';
  }
  const prefix = index => path.join(work,'frame-'+String(index).padStart(4,'0'));
  function capture() {
    const label = xml(app.getMotion().phase);
    const frame = `<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="1024" height="616">
      ${serialize(stage)}
      <rect x="0" y="576" width="1024" height="40" fill="#f5f4ef"/>
      <text x="17" y="602" font-family="DejaVu Sans" font-size="16" fill="#29352f">${label}</text>
      <text x="1007" y="602" text-anchor="end" font-family="DejaVu Sans" font-size="13" fill="#546159">Pixel · authored demonstration</text>
      </svg>`;
    writeFileSync(prefix(frames++)+'.svg',frame);
  }
  try {
    start('dispatch',false);
    for (let i=0;i<4;i++) capture();
    let nextFrame=0;
    for (let i=0;i<2200 && app.getMotion().busy;i++) {
      await tick();
      if (i*32>=nextFrame) { capture(); nextFrame+=80; }
    }
    const state=app.getState();
    if (app.getMotion().busy || state.phase!=='idle' || state.departures.length!==1) {
      throw new Error('Dispatch did not finish with a single departure');
    }
    for (let i=0;i<9;i++) capture();

    // Bound native rendering concurrency; the source may be tested on a
    // workstation already running other services. Encoding uses two threads.
    let next=0;
    sharp.concurrency(1);
    await Promise.all(Array.from({length:3},async()=>{
      while (next<frames) {
        const file=prefix(next++);
        await sharp(file+'.svg').jpeg({quality:96,chromaSubsampling:'4:4:4'}).toFile(file+'.jpg');
      }
    }));
    const encoded=spawnSync('ffmpeg',['-hide_banner','-loglevel','error','-n','-framerate','12.5',
      '-i',path.join(work,'frame-%04d.jpg'),'-c:v','libx264','-threads','2','-preset','fast',
      '-crf','19','-pix_fmt','yuv420p','-movflags','+faststart',destination],{encoding:'utf8'});
    if (encoded.error) throw encoded.error;
    if (encoded.status!==0) throw new Error('FFmpeg failed: '+encoded.stderr);
    console.log('Wrote',frames,'deterministic frames to',destination);
  } finally {
    rmSync(work,{recursive:true,force:true});
  }
}
