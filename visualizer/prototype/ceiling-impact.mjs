// Registered upper trim in each fixed room plate, in scene coordinates.
const CEILING_EDGES = {
  bright: { x: 923, y: 18 },
  study: { x: 914, y: 19 },
  observatory: { x: 915, y: 22 },
  conservatory: { x: 928, y: 55 }
};

export const CEILING_IMPACT_DELAY_MS = 128;
const FALLOUT_MS = 1560;
const SVG = 'http://www.w3.org/2000/svg';
const clamp = value => Math.min(1, Math.max(0, value));

export function ceilingAim(room) {
  return CEILING_EDGES[room] ?? CEILING_EDGES.bright;
}

export function ceilingHit(muzzle, forward, edge) {
  const dx = forward.x - muzzle.x;
  const dy = forward.y - muzzle.y;
  if (![dx, dy, muzzle.x, muzzle.y, edge.x, edge.y].every(Number.isFinite) || dy >= 0 || muzzle.y <= edge.y) return null;
  const x = muzzle.x + dx * (edge.y - muzzle.y) / dy;
  // Fail closed if the projected prop points away from the registered trim.
  return Math.abs(x - edge.x) <= 12 ? { x, y: edge.y } : null;
}

function append(parent, tag, attributes) {
  const child = parent.ownerDocument.createElementNS(SVG, tag);
  for (const [key, value] of Object.entries(attributes)) child.setAttribute(key, String(value));
  parent.append(child);
  return child;
}

/** A single short-lived fallout group at the registered impact point. */
export function mountCeilingImpact(parent, hit) {
  const group = append(parent, 'g', {
    'data-ceiling-impact': '',
    'aria-hidden': 'true',
    'pointer-events': 'none',
    transform: `translate(${hit.x} ${hit.y})`
  });
  const contact = append(group, 'path', {
    'data-ceiling-contact': '',
    d: 'M-16 -2 L-9 -4 L-6 -1 L0 -5 L7 -2 L13 -4 L17 0 L10 3 L3 2 L-4 5 L-11 3Z',
    fill: '#f4e8d0',
    stroke: '#695e4e',
    'stroke-width': 1
  });
  const dust = [
    [-10, -22, 67, 17, 10, .52, 0],
    [3, 15, 109, 20, 11, .44, 40],
    [-1, -17, 151, 15, 9, .35, 110],
    [8, 37, 91, 13, 8, .39, 65]
  ].map(([offset, drift, fall, rx, ry, alpha, delay]) => ({
    offset, drift, fall, alpha, delay,
    shape: append(group, 'ellipse', { 'data-ceiling-dust': '', rx, ry, fill: '#d9c5a7', style: 'filter:blur(3px)' })
  }));
  const chips = [
    [-13, -38, 222, -128, 0, 'M-3 -3 L4 -2 L3 3 L-2 4Z'],
    [-6, -25, 247, 154, 55, 'M-4 -2 L1 -5 L5 1 L1 4 L-3 2Z'],
    [4, 22, 202, -175, 30, 'M0 -4 L4 0 L1 5 L-4 1Z'],
    [12, 44, 231, 122, 5, 'M-3 -2 L4 -3 L3 2 L-1 5Z'],
    [2, -4, 187, 193, 105, 'M-2 -3 L3 0 L2 4 L-2 3Z']
  ].map(([offset, drift, fall, spin, delay, d]) => ({
    offset, drift, fall, spin, delay,
    shape: append(group, 'path', { 'data-ceiling-chip': '', d, fill: '#f1e3c8', stroke: '#756b5a', 'stroke-width': .75 })
  }));
  return {
    sample(age) {
      if (!group.parentNode) return;
      if (age >= FALLOUT_MS) {
        group.remove();
        return;
      }
      contact.setAttribute('opacity', .82 * (1 - clamp((age - 330) / 560)));
      for (const { offset, drift, fall, alpha, delay, shape } of dust) {
        const t = clamp((age - delay) / (FALLOUT_MS - delay));
        const scale = .5 + 1.32 * t;
        shape.setAttribute('transform', `translate(${offset + drift * t} ${-1 + fall * t ** 1.26}) scale(${scale})`);
        shape.setAttribute('opacity', age >= delay ? alpha * (.55 + .45 * clamp(t * 13)) * (1 - t) ** 1.23 : 0);
      }
      for (const { offset, drift, fall, spin, delay, shape } of chips) {
        const t = clamp((age - delay) / 1030);
        shape.setAttribute('transform', `translate(${offset + drift * t} ${2 + 13 * t + fall * t * t}) rotate(${spin * t})`);
        shape.setAttribute('opacity', age >= delay ? .94 * (1 - clamp((t - .72) / .28)) : 0);
      }
    }
  };
}
