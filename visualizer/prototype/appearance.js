import {createPixelRig} from './pixel-rig.js';
import {createPixelHead} from './pixel-head.js';

export const CHARACTER_DISPLAY_NAMES = Object.freeze({pixel:'Pixel', nexus:'Sonny', atlas:'Atlas', aureus:'C-3PO'});

/** These decorations own a vector fallback and never invalidate the scene. */
export function usesLocalArtworkFallback(image) {
  return image.hasAttribute('data-copier-photo')||image.hasAttribute('data-photoreal-part')||image.hasAttribute('data-equipment-photo');
}

const layers = ['chairLayer','bodyLayer','armLayer'];
let nextPixel = 0;

/** Build a complete rig off-screen. Public artwork URLs come from its SVG. */
export function stageCharacter(character, instantiateCastRig, document, assetBase) {
  const staging = Object.fromEntries(layers.map(key => [key,
    document.createElementNS('http://www.w3.org/2000/svg','g')]));
  const options = {...staging,assetBase};
  const rig = character === 'pixel'
    ? createPixelRig({...options,idPrefix:'pixel-appearance-'+(++nextPixel)})
    : instantiateCastRig(character,options);
  const head = character === 'pixel'
    ? createPixelHead(rig.headMount,{assetBase,neck:rig.getAnchors().neck,headWidth:rig.getAnchors().headWidth})
    : null;
  const images = new Set();
  const used = new Set();
  for (const group of Object.values(staging)) {
    for (const use of group.querySelectorAll('use')) used.add(use.getAttribute('href'));
  }
  for (const group of Object.values(staging)) {
    for (const img of group.querySelectorAll('image')) {
      // The shared chair's detached driver also defines two unused Pixel arm images.
      if (img.parentNode.localName==='defs' && img.id && !used.has('#'+img.id)) {
        img.remove();
        continue;
      }
      const href=img.getAttribute('href');
      if (href && !href.startsWith('#')) images.add(new URL(href,document.baseURI).href);
    }
  }
  return {
    rig,head,images,
    mount(scene) {
      for (const key of layers) {
        for (const child of [...staging[key].children]) scene[key].append(child);
      }
    },
    destroy() { head?.destroy(); rig.destroy(); }
  };
}

/** A rejected decode belongs to this selection. A later selection can retry the same URL. */
export async function preloadArtwork(urls) {
  await Promise.all([...new Set(urls)].map(async url => {
    const bitmap = new Image();
    if (typeof bitmap.decode === 'function') {
      bitmap.src = url;
      await bitmap.decode();
      return;
    }
    await new Promise((resolve,reject) => {
      bitmap.onload = resolve;
      bitmap.onerror = () => reject(new Error('Artwork unavailable'));
      bitmap.src = url;
    });
  }));
}
