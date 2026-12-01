import assert from 'node:assert/strict';
import test from 'node:test';
import {createStudioMusic} from './studio-music.mjs';
import {STUDIO_EVENTS} from './test-studio-catalog.mjs';

const owner = {ready:true,source:'synthetic-only',running:false,paused:false};
const work = STUDIO_EVENTS.find(entry => entry.action === 'work').id;
const nonWork = STUDIO_EVENTS.find(entry => entry.action === 'pose').id;

function fixture(fetchFile = async () => new Response('{}')) {
  const browserDocument = new EventTarget();
  const browserWindow = new EventTarget();
  browserDocument.hidden = false;
  const players = [], reports = [];
  const music = createStudioMusic({browserDocument,browserWindow,fetchFile,
    onStatus:state => reports.push(state),
    createDj(options) {
      const player = {options, calls:[], facts:[], state:{status:'loading',message:'Loading real stock catalog.'},
        start() { this.calls.push('start'); },
        unlock() { this.calls.push('unlock'); },
        setVolume(value) { this.calls.push(['volume',value]); },
        observe(value) { this.facts.push(value); },
        getState() { return this.state; },
        requestNextTrack() { this.calls.push('next'); return true; },
        dispose() { this.calls.push('dispose'); }
      };
      players.push(player);
      return player;
    }
  });
  return {music,players,reports,browserDocument,browserWindow};
}

test('Music only constructs and synchronously unlocks the real player on explicit Start', async () => {
  const {music,players} = fixture();
  assert.equal(music.start(), false, 'wait for a legitimate synthetic animation frame');
  assert.equal(music.observe({...owner,source:'live'}), false);
  assert.equal(music.observe(owner), true);
  assert.equal(music.getState().available, true);
  assert.equal(music.getState().volume, .4);
  music.setVolume(.25);
  assert.equal(players.length, 0, 'loading the page or adjusting an inactive slider does not autoplay');
  assert.equal(music.start(), true);
  assert.deepEqual(players[0].calls, [['volume',.25],'start','unlock']);
  assert.equal(players[0].options.storage, null, 'not the live Viewer volume key');
  assert.equal(await players[0].options.readLocalManifest(), null);
  await assert.rejects(players[0].options.readLocalBytes(), /disabled in Studio/);
  assert.equal(music.start(), false, 'no duplicate AudioContext attempt');
  assert.equal(music.getState().enabled, true);
  assert.equal(music.next(), false, 'do not pretend unloaded audio can skip');
  players[0].state = {status:'playing',nextTrackAvailable:true,message:''};
  assert.match(music.getState().message, /Playing/);
  assert.equal(music.next(), true);
  players[0].state.nextTrackPending = true;
  assert.match(music.getState().message, /queued/);
  assert.equal(music.setVolume(0), 0);
  assert.equal(music.getState().enabled, true, 'muting does not discard the playback choice');
  assert.match(music.getState().message, /muted/);
  assert.equal(music.stop(), true);
  assert.equal(players[0].calls.at(-1), 'dispose');
  assert.equal(music.getState().enabled, false);
  music.dispose();
});

test('only monotonic synthetic activity influences pressure; stopping visuals quiets music without muting it', () => {
  const {music,players} = fixture();
  music.observe(owner);
  music.start();
  music.observe({...owner,running:true,activeId:nonWork,speed:2});
  music.observe({...owner,running:true,activeId:work,speed:.5});
  music.observe({...owner,running:true,activeId:work,paused:true});
  music.observe({...owner,running:true,activeId:work,speed:2});
  music.observe(owner);
  const facts = players[0].facts;
  assert.deepEqual(facts.map(({state,pending}) => [state,pending]),
    [['stopped',0],['idle',0],['active',1],['paused',0],['active',1],['stopped',0]]);
  assert.deepEqual(facts.map(fact => fact.sequence), [1,2,3,4,5,6]);
  assert.ok(facts.every(fact => fact.mode === 'demo' && fact.scope === 'animation-test-studio' &&
    fact.ttlMs === 2500 && !('speed' in fact)));
  assert.equal(music.getState().enabled, true);
  music.observe(null);
  assert.equal(players[0].calls.at(-1), 'dispose', 'a departed preview cannot keep ownership');
  assert.equal(music.getState().available, false);
  music.dispose();
});

test('capture, tab hiding, suspension and navigation release playback without an automatic restart', () => {
  const {music,players,reports,browserDocument,browserWindow} = fixture();
  music.observe(owner);
  music.start();
  const retiredOnStatus = players[0].options.onStatus;
  music.setCapture(true);
  assert.equal(players[0].calls.at(-1), 'dispose');
  assert.match(music.getState().message, /off for capture/);
  assert.equal(music.start(), false);
  music.setCapture(false);
  assert.equal(players.length, 1, 'finish/cancel capture never restarts soundtrack');
  music.start();
  const recentReportCount = reports.length;
  retiredOnStatus();
  assert.equal(reports.length, recentReportCount, 'late status from retired playback cannot overwrite replacement UI');
  browserDocument.hidden = true;
  browserDocument.dispatchEvent(new Event('visibilitychange'));
  assert.equal(players[1].calls.at(-1), 'dispose');
  assert.equal(music.start(), false);
  browserDocument.hidden = false;
  browserDocument.dispatchEvent(new Event('visibilitychange'));
  assert.equal(players.length, 2);
  music.start();
  browserDocument.dispatchEvent(new Event('freeze'));
  assert.equal(players[2].calls.at(-1), 'dispose');
  assert.equal(music.getState().enabled, false);
  music.start();
  browserWindow.dispatchEvent(new Event('pagehide'));
  assert.equal(players[3].calls.at(-1), 'dispose');
  music.dispose();
  assert.equal(music.start(), false);
});

test('attached Viewer shared music is rejected instead of mistaken for the bundled soundtrack', async () => {
  const {music,players} = fixture(async () => new Response('{}',
    {headers:{'X-Workshop-Music-Library':'shared-v1'}}));
  music.observe(owner);
  music.start();
  await assert.rejects(players[0].options.fetchFile(
    new URL('http://127.0.0.1:43210/prototype/automatic-dj.config.json'), {}), /not a shared library/);
  assert.match(music.getState().message, /standalone SIM/);
  music.dispose();
});


test('a native Studio reads its mode-specific slider preference without auto-starting playback', () => {
  const saves=[];
  let constructed=0;
  const m=createStudioMusic({
    nativeVolume:{value:0,save:value=>saves.push(value)},
    createDj(){constructed++;throw new Error('must stay stopped');}
  });
  assert.equal(m.getState().volume,0);
  assert.equal(constructed,0);
  m.setVolume(.37);
  assert.deepEqual(saves,[.37]);
  assert.equal(m.getState().volume,.37);
  assert.equal(constructed,0);
  m.dispose();
});

test('native preference bridge accepts only exact standalone pages, restores mute, and sends latest volume last', async () => {
  const {createNativePreviewVolume}=await import('./music-volume-control.mjs');
  const origin='http://127.0.0.1:1234', token='a'.repeat(48);
  const route=new URL(origin+'/prototype/index.html?sim=1#agentdesk-volume-v1='+token+'.0');
  const writes=[];
  const releases=[];
  const post=(path,request)=>{
    writes.push([path,JSON.parse(request.body),request.headers,request.keepalive]);
    return new Promise(resolve=>releases.push(resolve));
  };
  assert.equal(createNativePreviewVolume('studio',{location:route,post}),null);
  assert.equal(createNativePreviewVolume('sim',{location:new URL('https://example.invalid'+route.pathname+route.search+route.hash),post}),null);
  assert.equal(createNativePreviewVolume('sim',{location:new URL(origin+route.pathname+route.hash),post}),null);
  const pref=createNativePreviewVolume('sim',{location:route,post});
  assert.equal(pref.value,0);
  assert.equal(pref.storage.getItem('ignored'),'0');
  pref.save(.12);
  await new Promise(resolve=>setImmediate(resolve));
  pref.save(.20); pref.save(.35);
  assert.equal(pref.value,.35);
  assert.equal(writes.length,1);
  releases.shift()();
  await new Promise(resolve=>setImmediate(resolve));
  assert.deepEqual(writes.map(([path,body,heads,persist])=>[path,body,heads['X-Agent-Desk-Volume'],persist]),
    [['/_agent-desk-sim/volume',{volume:12,sequence:1},token,true],
     ['/_agent-desk-sim/volume',{volume:35,sequence:3},token,true]]);
  releases.shift()();
});
