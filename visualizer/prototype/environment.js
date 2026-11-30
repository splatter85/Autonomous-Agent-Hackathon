const ROOMS = Object.freeze({
  bright: ['Bright studio', 'recovered-20261127/bright-room-intake-role-panels.jpeg'],
  study: ['Teal study', 'continuation-20261127/cast-and-room/study-registered.png'],
  observatory: ['Orbit observatory', 'c18-environments/observatory.webp'],
  conservatory: ['Glasshouse atelier', 'c18-environments/conservatory.webp']
});
const DESKS = Object.freeze({
  original: ['Original walnut'], slate: ['Architect’s slate', 'c18-environments/slate.webp'],
  maple: ['Pale maple', 'c18-environments/maple.webp']
});
const TUBES = Object.freeze({
  original: ['Original brass'], nickel: ['Satin nickel', 'c18-environments/nickel.webp'],
  copper: ['Burnished copper', 'c18-environments/copper.webp']
});
const choices = catalog => Object.freeze(Object.entries(catalog).map(([id, [label]]) => Object.freeze({id, label})));
export const ROOM_CHOICES = choices(ROOMS);
export const DESK_CHOICES = choices(DESKS);
export const TUBE_CHOICES = choices(TUBES);

/** The same registered local artwork used by the Viewer, for menu thumbs. */
export function sceneArtwork(kind,id) {
  const catalog=kind==='room'?ROOMS:kind==='desk'?DESKS:kind==='tube'?TUBES:null;
  return catalog&&Object.hasOwn(catalog,id)?catalog[id][1]??null:null;
}

/** Every sampled crop uses the same registered room and its two material layers. */
export function installEnvironment(svg, {assetBase = '../assets/'} = {}) {
  const room = svg.querySelector('[data-environment-plate="room"]');
  const desk = svg.querySelector('[data-environment-plate="desk"]');
  const tube = svg.querySelector('[data-environment-plate="tube"]');
  if (!room || !desk || !tube) throw new Error('Install the environment after the workstation scene.');
  const base = new URL(assetBase.replace(/\/?$/, '/'), svg.ownerDocument.baseURI);
  function urlFor(catalog, id) {
    if (!Object.hasOwn(catalog, id)) throw new RangeError('Unknown environment choice: '+id);
    return catalog[id][1] ? new URL(catalog[id][1], base).href : null;
  }
  const imageURL = id => urlFor(ROOMS, id);
  const deskURL = id => urlFor(DESKS, id);
  const tubeURL = id => urlFor(TUBES, id);
  function setRoom(id) {
    const href = imageURL(id);
    if (new URL(room.getAttribute('href'), svg.ownerDocument.baseURI).href !== href) room.setAttribute('href', href);
    svg.setAttribute('data-room', id);
    svg.removeAttribute('data-room-image');
  }
  function material(node, type, id, url) {
    if (url) node.setAttribute('href', url);
    else node.removeAttribute('href');
    node.setAttribute('display', url ? 'inline' : 'none');
    svg.setAttribute('data-'+type, id);
  }
  const setDesk = id => material(desk,'desk',id,deskURL(id));
  const setTube = id => material(tube,'tube',id,tubeURL(id));
  setRoom(svg.getAttribute('data-room') || 'bright');
  setDesk(svg.getAttribute('data-desk') || 'original');
  setTube(svg.getAttribute('data-tube') || 'original');
  return {imageURL, deskURL, tubeURL, setRoom, setDesk, setTube, destroy() {
    setRoom('bright'); setDesk('original'); setTube('original');
  }};
}
