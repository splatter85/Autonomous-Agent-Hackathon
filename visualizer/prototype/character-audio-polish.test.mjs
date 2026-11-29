import test from 'node:test';
import assert from 'node:assert/strict';
import {characterProgress,acousticProfile,MAX_ACOUSTIC_BUFFERS,createPunctuationPolicy,MOTION_STYLES} from './character-audio-polish.mjs';
import {synthesizeCue} from './sound.js';
const sample=(name,options)=>synthesizeCue(name,options).samples;
test('four motion styles are monotonic, distinct and preserve exact contact boundaries',()=>{
 const styles=Object.keys(MOTION_STYLES), signatures=new Set();
 for(const character of styles){let previous=-1;const series=[];for(let i=0;i<=1000;i++){const t=i/1000,q=characterProgress(character,t);assert.ok(q>previous&&q>=0&&q<=1);previous=q;assert.equal(characterProgress(character,t,{precision:true}),t);assert.equal(characterProgress(character,t,{reduced:true}),t);if(i%100===0)series.push(q.toFixed(4));}assert.equal(characterProgress(character,0),0);assert.equal(previous,1);signatures.add(series.join(','));}assert.equal(signatures.size,4);
});
test('room reflections and materials produce distinct bounded PCM without changing duration',()=>{
 for(const [name,key,choices] of [['pen-tap','desk',['original','slate','maple']],['valve-hiss','tube',['original','nickel','copper']],['thought','room',['bright','study','observatory','conservatory']]]){
 const variants=choices.map(choice=>sample(name,{[key]:choice}));for(const s of variants){assert.equal(s.length,variants[0].length);assert.equal(s[0],0);assert.equal(s.at(-1),0);assert.ok(s.every(x=>Number.isFinite(x)&&Math.abs(x)<.81));}for(let i=1;i<variants.length;i++)assert.notDeepEqual(variants[0],variants[i]);}
 assert.equal(acousticProfile('pen-tap',{desk:'slate'}).material,'slate');assert.equal(acousticProfile('outlet',{tube:'nickel'}).material,'nickel');assert.equal(acousticProfile('pen-tap',{room:'invalid',desk:'invalid'}).key,'bright/walnut');assert.equal(acousticProfile('director',{room:'study'}).key,'role/dry');
 assert.deepEqual(sample('director',{room:'bright',desk:'maple'}),sample('director',{room:'conservatory',tube:'copper'}));
 assert.deepEqual(sample('continuity',{room:'bright'}),sample('continuity',{room:'observatory'}));assert.equal(MAX_ACOUSTIC_BUFFERS,96);
});
test('cast voices have independent articulation patterns for every supported vocabulary cue',()=>{
 for(const name of ['thought','hum','affirmation','surprise','wake-soft']){const voices=Object.keys(MOTION_STYLES).map(character=>sample(name,{character}));for(let i=0;i<voices.length;i++)for(let j=0;j<i;j++)assert.notDeepEqual(voices[i],voices[j]);for(const s of voices)assert.ok(s.every(Number.isFinite));}
});
test('punctuation has a bounded cooldown, consumes blocked events and is key-neutral over music',()=>{
 const p=createPunctuationPolicy({cooldownMs:75000});assert.equal(p.consider({id:'muted',kind:'wonder',now:0,eligible:false}),null);assert.equal(p.consider({id:'muted',kind:'wonder',now:1}),null);assert.equal(p.consider({id:'completed',kind:'milestone',now:10}), 'motif-success');assert.equal(p.consider({id:'rare',kind:'wonder',now:1000}),null);assert.equal(p.consider({id:'rare',kind:'wonder',now:80000}),null);assert.equal(p.consider({id:'meteor',kind:'wonder',now:80000,music:true}),'motif-rhythm');assert.equal(p.consider({id:'fireflies',kind:'wonder',now:160000}),'motif-wonder');
 for(const name of ['motif-success','motif-wonder','motif-rhythm']){const s=sample(name,{});assert.ok(s.some(x=>Math.abs(x)>.01));assert.ok(s.every(Number.isFinite));}
});
