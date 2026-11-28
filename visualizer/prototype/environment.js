const ROOM_FILES = Object.freeze({
  bright: 'recovered-20261127/bright-room-intake-role-panels.jpeg',
  study: 'continuation-20261127/cast-and-room/study-registered.png'
});

/** Switch the single source sampled by the room, desk, glass and near lips. */
export function installEnvironment(svg, { assetBase = '../assets/' } = {}) {
  const room = svg.querySelector('[data-layer="room"] use');
  const id = room?.getAttribute('href');
  const plate = id?.startsWith('#') && svg.querySelector(id);
  if (!plate) throw new Error('Install the environment after the workstation scene.');
  const base = new URL(assetBase.replace(/\/?$/, '/'), svg.ownerDocument.baseURI);
  function imageURL(name) {
    if (!Object.hasOwn(ROOM_FILES, name)) throw new RangeError('Unknown room: ' + name);
    return new URL(ROOM_FILES[name], base).href;
  }
  function setRoom(name) {
    plate.setAttribute('href', imageURL(name));
    svg.setAttribute('data-room', name);
    svg.removeAttribute('data-room-image');
  }
  if (new URL(plate.getAttribute('href'),svg.ownerDocument.baseURI).href===imageURL('bright')) {
    svg.setAttribute('data-room','bright');
  } else setRoom('bright');
  return { imageURL, setRoom, destroy() { setRoom('bright'); } };
}
