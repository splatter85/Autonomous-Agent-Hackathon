import {createAutomaticDj} from './automatic-dj.mjs';
import {isSharedDjManifest} from './automatic-dj-core.mjs';
import {STUDIO_EVENTS} from './test-studio-catalog.mjs';
import {createNativePreviewVolume} from './music-volume-control.mjs';

const defaultVolume = .4;
const workEntries = new Set(STUDIO_EVENTS.filter(({action,args}) =>
  action === 'work' || action === 'camera' && args?.kind === 'pen-work' ||
  action === 'dance' && args?.kind === 'worker-working').map(({id}) => id));

// A top-level opt-in audio player, not part of the iframe's transport. Studio
// time, seek, speed, Inspector poses and manual choreography never read it.
export function createStudioMusic({
  createDj = createAutomaticDj,
  browserDocument = globalThis.document,
  browserWindow = browserDocument?.defaultView,
  fetchFile = globalThis.fetch?.bind(globalThis),
  onStatus = () => {},
  nativeVolume = createNativePreviewVolume('studio',{location:browserWindow?.location,post:fetchFile}),
} = {}) {
  let preview = null, session = null, capture = false, disposed = false;
  let volume = nativeVolume?.value ?? defaultVolume, sequence = 0, notice = '';

  function getState() {
    const player = session?.player?.getState();
    const hasFetch = typeof fetchFile === 'function';
    const available = !disposed && hasFetch && preview !== null && !capture && !browserDocument?.hidden;
    const message = capture ? 'Music is off for capture. Start it again when you finish.' :
      !hasFetch ? 'Music loading is unavailable in this browser.' :
      session?.sharedBlocked ? 'Open the standalone SIM to hear the bundled soundtrack.' :
      !session ? notice || 'Music is off. Start music to hear the bundled soundtrack.' :
      !volume ? 'Music is muted. Raise the volume to listen.' :
      player?.nextTrackPending ? 'Next track queued.' :
      player?.status === 'playing' ? 'Playing the bundled soundtrack.' :
      player?.message || 'Preparing the bundled soundtrack.';
    return Object.freeze({available, enabled:!!session, volume, message, status:player?.status ?? 'off',
      nextAvailable:available && !!player?.nextTrackAvailable});
  }
  function publish() { if (!disposed) onStatus(getState()); }
  function recalculate() {
    if (!session || !preview) return;
    const active = preview.running && workEntries.has(preview.activeId);
    const state = preview.paused ? 'paused' : !preview.running ? 'stopped' : active ? 'active' : 'idle';
    session.player.observe({version:1, mode:'demo', scope:'animation-test-studio',
      sequence:++sequence, ttlMs:2500, state, pending:state === 'active' ? 1 : 0});
  }
  function stop(reason = '') {
    const prior = session;
    session = null;
    notice = reason;
    prior?.player.dispose();
    publish();
    return !!prior;
  }
  function start() {
    if (!getState().available || session) return false;
    const next = {player:null,sharedBlocked:false};
    notice = '';
    try {
      next.player = createDj({
        // It is a stock audition. Do not read/write local Viewer volume,
        // song selections or imported browser audio in this separate mode.
        storage:null, browserDocument, readLocalManifest:async () => null,
        readLocalBytes:async () => { throw new Error('Local music is disabled in Studio'); },
        async fetchFile(url, options) {
          const response = await fetchFile(url, options);
          if (url.pathname.endsWith('/automatic-dj.config.json') && isSharedDjManifest(response)) {
            next.sharedBlocked = true;
            if (session === next) publish();
            throw new Error('Studio needs the bundled soundtrack, not a shared library');
          }
          return response;
        },
        onStatus() { if (session === next) publish(); }
      });
      session = next;
      recalculate();
      next.player.setVolume(volume);
      // Both calls are synchronous within the actual top-level control event.
      // In particular don't await manifest/iframe work before browser unlock.
      next.player.start();
      if (volume) next.player.unlock();
      publish();
      return true;
    } catch {
      stop('Music could not start in this browser.');
      return false;
    }
  }
  function observe(snapshot) {
    if (disposed) return false;
    if (snapshot?.source !== 'synthetic-only' || snapshot.ready !== true) {
      preview = null;
      if (session) stop(); else publish();
      return false;
    }
    preview = {running:snapshot.running === true, paused:snapshot.paused === true, activeId:snapshot.activeId};
    recalculate();
    publish();
    return true;
  }
  function setCapture(active) {
    if (disposed) return;
    capture = active === true;
    if (capture) stop(); else publish();
  }
  function setVolume(value) {
    if (disposed || capture || !Number.isFinite(value)) return volume;
    volume = Math.max(0, Math.min(1, value));
    nativeVolume?.save(volume);
    if (session) {
      session.player.setVolume(volume);
      if (volume && !browserDocument?.hidden) session.player.unlock();
    }
    publish();
    return volume;
  }
  function hide() {
    if (browserDocument?.hidden) {
      if (session) stop('Music stopped while Studio was hidden. Start it again to listen.');
      else publish();
    } else publish();
  }
  function pageHide() {
    if (session) stop('Music stopped when you left Studio. Start it again to listen.');
  }
  function freeze() {
    if (session) stop('Music stopped when Studio was suspended. Start it again to listen.');
  }
  browserDocument?.addEventListener('visibilitychange', hide);
  browserDocument?.addEventListener('freeze', freeze);
  browserWindow?.addEventListener('pagehide', pageHide);
  return {start, stop, observe, setCapture, setVolume, getState,
    next() { return getState().nextAvailable && !!session?.player.requestNextTrack(); },
    dispose() {
      if (disposed) return;
      disposed = true;
      browserDocument?.removeEventListener('visibilitychange', hide);
      browserDocument?.removeEventListener('freeze', freeze);
      browserWindow?.removeEventListener('pagehide', pageHide);
      stop();
    }
  };
}

export function mountStudioMusic({controls,volumeControl,status}) {
  const browserDocument = controls.ownerDocument;
  const make = name => browserDocument.createElement(name);
  const play = make('button'), next = make('button');
  const slider = make('input'), level = make('output');
  play.type = next.type = 'button';
  next.textContent = 'Next track';
  slider.type = 'range';
  slider.id = 'studio-music-level';
  slider.min = '0';
  slider.max = '100';
  slider.step = '1';
  slider.setAttribute('aria-describedby','studio-music-status');
  slider.setAttribute('aria-label','Music volume');
  level.setAttribute('for', slider.id);
  volumeControl.insertBefore(level,volumeControl.querySelector('.audio-panel'));
  volumeControl.insertBefore(slider,volumeControl.querySelector('.audio-panel'));
  controls.append(play, next);
  if (!status.hasAttribute('role')) status.setAttribute('role', 'status');

  const setText = (node, text) => { if (node.textContent !== text) node.textContent = text; };
  function render(state) {
    setText(play, state.enabled ? 'Stop music' : 'Start music');
    play.disabled = !state.available;
    next.disabled = !state.nextAvailable;
    slider.disabled = !state.available;
    const value = String(Math.round(state.volume * 100));
    if (slider.value !== value) slider.value = value;
    setText(level, slider.value + '%');
    setText(status, state.message);
  }
  const music = createStudioMusic({browserDocument,onStatus:render});
  const listener = new AbortController();
  play.addEventListener('click', () => music.getState().enabled ? music.stop() : music.start(), {signal:listener.signal});
  next.addEventListener('click', () => music.next(), {signal:listener.signal});
  slider.addEventListener('input', () => music.setVolume(Number(slider.value) / 100), {signal:listener.signal});
  render(music.getState());
  return {...music, dispose() { listener.abort(); music.dispose(); }};
}
