// Installed only in a private QA page. Read the composed SVG independently of the score.
export function installDanceWitness() {
  const identities = new WeakMap();
  let nextId = 0;
  const round = value => Math.round(value * 100) / 100;

  function read() {
    const api = window.pixelPreview;
    const svg = document.querySelector('#workstation');
    const box = svg.getBoundingClientRect();
    const point = (element, x = 0, y = 0) => {
      const matrix = element?.getScreenCTM();
      if (!matrix) return null;
      return {
        x: round(matrix.a * x + matrix.c * y + matrix.e - box.left),
        y: round(matrix.b * x + matrix.d * y + matrix.f - box.top)
      };
    };
    const bounds = element => {
      const rect = element.getBoundingClientRect();
      return {x: round(rect.left - box.left), y: round(rect.top - box.top),
        width: round(rect.width), height: round(rect.height)};
    };
    const members = Array.from(svg.querySelectorAll('[data-music-performance] [data-dance-slot]')).map(element => {
      if (!identities.has(element)) identities.set(element, ++nextId);
      const feet = Array.from(element.querySelectorAll('[data-colleague-support]')).map(support => {
        const shoe = support.querySelector('[data-colleague-shoe]');
        const hub = support.querySelector('[data-colleague-wheel]');
        const tire = hub && support.querySelector('circle');
        // The level underside of the shoe passes through (3,0). The wheel's lowest point
        // is on its tire, outside the rotating hub.
        return {side: support.dataset.colleagueSupport,
          contact: shoe ? point(shoe, 3, 0) : tire ? point(support, 0, tire.r.baseVal.value) : null,
          center: tire ? point(support) : null, hub: hub?.getAttribute('transform') ?? null};
      });
      const hands = Object.fromEntries(Array.from(element.querySelectorAll('[data-colleague-grip]'),
        hand => [hand.dataset.colleagueGrip, point(hand)]));
      return {instance: identities.get(element), slot: Number(element.dataset.danceSlot), opacity: Number(element.getAttribute('opacity') ?? 1), design: element.dataset.colleague,
        kind: element.dataset.officeExtra, bounds: bounds(element), floor: point(element),
        feet, hands, head: bounds(element.querySelector('[data-colleague-head]') ?? element)};
    });
    const anchors = api.getAnchors();
    const worker = Object.fromEntries(Object.entries(anchors).filter(([name, value]) =>
      /Shoulder|Elbow|Wrist|Grip/.test(name) && Number.isFinite(value?.x) && Number.isFinite(value?.y)
    ).map(([name, p]) => [name, point(svg, p.x, p.y)]));
    const motion = api.getMotion();
    const held = Object.entries(motion.held ?? {}).map(([name, grip]) => {
      const prop = motion.props?.[name], target = anchors[grip.side + 'Grip'];
      if (!prop || !grip.point || !target) return {name, side: grip.side, error: null};
      const angle = prop.rotation * Math.PI / 180;
      const dx = prop.scale * (Math.cos(angle) * grip.point.x - Math.sin(angle) * grip.point.y);
      const dy = prop.scale * (Math.sin(angle) * grip.point.x + Math.cos(angle) * grip.point.y);
      return {name, side: grip.side, error: round(Math.hypot(prop.x + dx - target.x, prop.y + dy - target.y))};
    });
    const s = api.getMusicPerformance?.() ?? window.visualizerStudio?.status().performance ?? {};
    return {at: round(performance.now()), active: !!s.active, phase: s.phase ?? null,
      routineId: s.routineId ?? null, genre: s.genre ?? null, count: s.count ?? null,
      formation: s.formation ?? null, displayedFormation: svg.querySelector('[data-music-performance]')?.dataset.formation ?? null,
      stageCount: svg.querySelectorAll('[data-music-performance]').length,
      entrance: s.entrance ?? null, scoreBeat: s.scoreBeat ?? null, totalBeats: s.totalBeats ?? null,
      elapsedMs: s.elapsedMs ?? null, reason: s.reason ?? null, groove: s.groove ?? null,
      bounds: {left: round(box.left), top: round(box.top), width: round(box.width), height: round(box.height)},
      actors: members, worker, held, work: motion.phase};
  }

  let frames = [], handle = null;
  window.__danceAudit = {
    read,
    start() {
      frames = [];
      function sample() {
        frames.push(read());
        handle = requestAnimationFrame(sample);
      }
      handle = requestAnimationFrame(sample);
    },
    finish() {
      cancelAnimationFrame(handle);
      handle = null;
      return frames;
    }
  };
}
