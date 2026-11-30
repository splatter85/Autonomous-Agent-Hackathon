// Registered trim is only a choreography target. The story lands above the
// room frame, so no contact patch, flash or spray is painted on the ceiling.
const CEILING_EDGES = {
  bright: { x: 923, y: 18 },
  study: { x: 914, y: 19 },
  observatory: { x: 915, y: 22 },
  conservatory: { x: 928, y: 55 }
};

export const CEILING_IMPACT_DELAY_MS = 128;
export const CEILING_FALLOUT_MS = 1890;
const OFFSCREEN_Y = -34;
const SVG = 'http://www.w3.org/2000/svg';
const clamp = value => Math.min(1, Math.max(0, value));

export function ceilingAim(room) {
  return CEILING_EDGES[room] ?? CEILING_EDGES.bright;
}

export function ceilingHit(muzzle, forward, edge) {
  const dx = forward.x - muzzle.x;
  const dy = forward.y - muzzle.y;
  if (![dx, dy, muzzle.x, muzzle.y, edge.x, edge.y].every(Number.isFinite) || dy >= 0 || muzzle.y <= edge.y) return null;
  const project = y => muzzle.x + dx * (y - muzzle.y) / dy;
  // Fail closed if the rendered prop points away from the registered trim.
  if (Math.abs(project(edge.y) - edge.x) > 12) return null;
  return { x: project(OFFSCREEN_Y), y: OFFSCREEN_Y };
}

const fragmentShapes = [
  'M-4 -3 L4 -2 L3 2 L-1 4 L-4 1Z',
  'M-3 -3 L1 -5 L5 1 L2 4 L-4 1Z',
  'M0 -4 L4 0 L2 4 L-4 2 L-3 -1Z',
  'M-3 -2 L4 -3 L3 2 L-1 4 L-4 1Z',
  'M-3 -3 L3 -1 L4 2 L-1 4 L-3 1Z'
];
// [horizontal offset, arrival stagger, lateral drift, initial fall speed,
// size, tumble]. A staggered stream, not a radial burst on the top edge.
const fragments = [
  [-13, 0, -.07, .53, 1.04, -.49],
  [5, 9, .06, .49, .88, .44],
  [-3, 28, -.029, .42, .78, .62],
  [19, 39, .082, .48, .95, -.42],
  [-23, 62, -.095, .34, .74, .39],
  [10, 77, .041, .45, 1.18, -.51],
  [-8, 94, -.045, .41, .70, .73],
  [26, 112, .091, .34, .81, .35],
  [-30, 143, -.10, .36, .88, -.43],
  [1, 172, .008, .39, .61, .62],
  [32, 186, .12, .34, .66, -.52],
  [-17, 213, -.057, .32, .81, .48],
  [17, 236, .05, .38, .62, .38],
  [-4, 256, -.016, .35, .60, -.65],
  [24, 276, .074, .31, .72, -.47],
  [-27, 300, -.082, .28, .69, .45]
];
const dustColors = ['#e4dbcd', '#d7cab4', '#c5bba9', '#ebe2d6'];

function append(parent, tag, attributes) {
  const child = parent.ownerDocument.createElementNS(SVG, tag);
  for (const [key, value] of Object.entries(attributes)) child.setAttribute(key, String(value));
  parent.append(child);
  return child;
}

/** A bounded, deterministic offscreen cascade. Only falling material is drawn. */
export function mountCeilingImpact(parent, hit) {
  const group = append(parent, 'g', {
    'data-ceiling-impact': '',
    'aria-hidden': 'true',
    'pointer-events': 'none',
    transform: `translate(${hit.x} ${hit.y})`
  });
  // Tiny, irregularly seeded specks, not a dust-shaped burst. They trail the
  // rigid descending pieces, drift slowly to the side, and fade in the air.
  const dust = Array.from({ length: 38 }, (_, i) => {
    const radius = .56 + (i * 7 % 17) / 12;
    return {
      offset: (i * 31 % 73) - 36,
      drift: ((i * 29 % 61) - 30) / 570,
      speed: .082 + (i * 13 % 28) / 530,
      delay: 413 + (i * 67 % 290),
      alpha: .26 + (i * 23 % 29) / 100,
      radius,
      shape: append(group, 'ellipse', {
        'data-ceiling-dust': '', rx: radius, ry: radius * (.71 + i % 5 * .09),
        fill: dustColors[i % dustColors.length], opacity: 0
      })
    };
  });
  const chips = fragments.map(([offset, delay, drift, speed, size, spin], i) => ({
    offset, delay, drift, speed, size, spin,
    shape: append(group, 'path', {
      'data-ceiling-chip': '', d: fragmentShapes[i % fragmentShapes.length],
      fill: ['#e7dac4', '#f0e3ce', '#d4c4a9'][i % 3],
      stroke: '#79705e', 'stroke-width': .65, 'stroke-linejoin': 'round', opacity: 0
    })
  }));
  return {
    sample(age) {
      if (!group.parentNode || !Number.isFinite(age)) return;
      if (age >= CEILING_FALLOUT_MS) {
        group.remove();
        return;
      }
      for (const { offset, delay, drift, speed, size, spin, shape } of chips) {
        const ms = Math.max(0, age - delay);
        const y = speed * ms + .00042 * ms ** 2;
        const alpha = age >= delay && hit.y + y > -5 * size ? .96 * (1 - clamp((ms - 540) / 270)) : 0;
        shape.setAttribute('transform', `translate(${offset + drift * ms} ${y}) rotate(${spin * ms}) scale(${size})`);
        shape.setAttribute('opacity', alpha);
      }
      for (const { offset, delay, drift, speed, alpha, radius, shape } of dust) {
        const ms = Math.max(0, age - delay);
        const f = clamp((age - 830) / (CEILING_FALLOUT_MS - 830));
        const y = speed * ms + .000028 * ms ** 2;
        const opacity = age >= delay && hit.y + y > -radius ? alpha * (1 - f) ** 1.5 : 0;
        shape.setAttribute('transform', `translate(${offset + drift * ms} ${y})`);
        shape.setAttribute('opacity', opacity);
      }
    }
  };
}
