import test from 'node:test';
import assert from 'node:assert/strict';
import {usesLocalArtworkFallback} from './appearance.js';

test('only optional artwork with its own local fallback is excluded from scene validation',()=>{
 const image=(...attrs)=>({hasAttribute:key=>attrs.includes(key)});
 for(const attribute of ['data-copier-photo','data-photoreal-part','data-equipment-photo']){
  assert.equal(usesLocalArtworkFallback(image(attribute)),true);
 }
 for(const attribute of ['data-environment-plate','data-hero-artwork','href']){
  assert.equal(usesLocalArtworkFallback(image(attribute)),false);
 }
});
