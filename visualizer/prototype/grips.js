// Pixel's four plated digits, measured at the dark knuckle, middle hinge and tip
// on each original arm. Left/right always mean the viewer's side of the desk.
export const GRIP_MODES = Object.freeze(["open", "sheet", "pen", "capsule", "popper", "pistol", "thumbs-up"]);

const FINGERS = {
  left: [
    [[310, 862], [322, 889], [340, 919], 10.6],
    [[340, 843], [360, 870], [373, 909], 12.4],
    [[370, 830], [392, 858], [401, 897], 12.1],
    [[393, 822], [414, 843], [429, 874], 8.1]
  ],
  right: [
    [[805, 861], [792, 889], [779, 919], 10.6],
    [[772, 843], [756, 871], [743, 909], 12.4],
    [[741, 830], [724, 858], [708, 897], 12.1],
    [[717, 822], [696, 843], [678, 874], 8.1]
  ]
};

// Lower outline of the palm cup follows the four scallops of the original
// casting. The cut extends slightly into the dark sockets for overlap.
const PALMS = {
  left: 'M245 757 H445 V806 L399 809 Q392 813 393 819 Q384 820 384 828 Q379 819 371 821 Q358 823 357 836 Q349 829 339 834 Q330 836 326 850 Q315 846 308 853 Q302 856 299 865 Q295 873 298 882 Q289 885 279 879 L245 879 Z',
  right: 'M654 757 H860 V879 L834 879 Q823 885 814 882 Q817 872 814 864 Q813 855 808 852 Q800 849 790 850 Q786 837 777 833 Q767 830 755 836 Q753 824 743 821 Q733 818 727 828 Q725 819 718 819 Q718 812 709 807 L654 806 Z'
};

// Closing targets are middle-hinge and fingertip offsets from the registered
// grip, in native pixels toward the center of the workstation and downward.
// Distal and proximal segments keep independent projections and depth.
const CLOSED = {
  sheet:   [[-34, 17, -26, 29], [-9, -1, -5, 15], [18, -15, 0, 2], [30, -18, 3, 0]],
  pen:     [[-31, 13, -16, 11], [-7, -1, 2, 8], [17, -17, 0, 1], [29, -16, 1, -1]],
  capsule: [[-34, 13, -20, 19], [-15, -2, -1, 8], [8, -15, 2, 1], [30, -19, 18, -4]],
  // The right thumb comes around the outer side above the three curled
  // digits. The middle fingers close across the wrapper, not below its foot.
  popper:  [[-45, -8, -13, -13], [-25, 3, 0, 6], [13, 5, -5, 8], [28, -6, 9, 5]],
  pistol: [[-27, 7, -10, 2], [-10, -5, 4, 2], [5, -12, 8, -3], [25, -17, 15, -13]],
  'thumbs-up': [[-97, -23, -132, -39], [-15, -2, -1, 8], [8, -15, 2, 1], [30, -19, 18, -4]]
};
const NEAR_DIGITS = { sheet: [2], pen: [0, 2], capsule: [0, 1, 2], popper: [0, 1, 2], pistol: [0, 1, 2], 'thumbs-up': [0, 1, 2] };
// Right writing hand in side projection, in source pixels. The thumb opposes
// the index tip while the middle finger props up the barrel from below.
const WRITING_DIGITS = [
  [[758, 815], [727, 815], [709, 838], .83],
  [[764, 829], [743, 817], [737, 836], .77],
  [[766, 841], [744, 849], [720, 854], .75],
  [[774, 846], [763, 860], [750, 862], .85]
];
const WRITING_WRIST = [26,-5];

function clamp01(value) {
  return Math.min(1, Math.max(0, value));
}

function between(a, b, t) {
  return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t];
}

// A frame aligned to the original finger. X runs along the bone; Y cuts
// across it. Clips restrict each sample to the photographed ceramic plate.
function frame(a, b) {
  const angle = Math.atan2(b[1] - a[1], b[0] - a[0]) * 180 / Math.PI;
  return new DOMMatrix().translate(...a).rotate(angle);
}

function drawUprightThumb({outline, plates, highlights, jointBearing}, points) {
  const [base, joint, tip] = points;
  outline.setAttribute('d', `M${base[0]} ${base[1]}L${joint[0]} ${joint[1]}L${tip[0]} ${tip[1]}`);
  jointBearing.setAttribute('cx', joint[0]);
  jointBearing.setAttribute('cy', joint[1]);
  for (const [index, plate] of plates.entries()) {
    const [x, y] = points[index];
    const end = points[index + 1];
    const dx = end[0] - x, dy = end[1] - y;
    const distance = Math.hypot(dx, dy) || 1;
    const hx = 3 * dy / distance, hy = -3 * dx / distance;
    plate.setAttribute('d', `M${x + dx * .17} ${y + dy * .17}L${x + dx * .83} ${y + dy * .83}`);
    highlights[index].setAttribute('d', `M${x + dx * .24 + hx} ${y + dy * .24 + hy}L${x + dx * .72 + hx} ${y + dy * .72 + hy}`);
  }
}

export function createHandGrip({ side, wrist, spec, handClip, sourceId, jointFill, node, pathClip, setMatrix }) {
  const use = (parent, clip) => node('use', {href: '#' + sourceId, 'clip-path': clip}, parent);
  const openHand = use(wrist, handClip);
  const back = node('g', {'data-grip-depth': 'palm', display: 'none'}, wrist);
  // Rear casting recessed below the ceramic palm. It remains visible through
  // the spaces between flexed knuckles, especially when seen from the side.
  const knuckles = node('g', side === 'left' ? {} : {transform: 'translate(1113 0) scale(-1 1)'}, back);
  node('path', {d: 'M291 851 Q291 867 301 871 Q307 875 315 870 Q332 863 343 855 Q360 845 376 838 Q394 835 399 828 Q402 822 393 816 Q379 811 356 824 Z',
    fill: jointFill, stroke: '#292420', 'stroke-width': 1.15}, knuckles);
  const palm = node('g', {'clip-path': handClip}, back);
  use(palm, pathClip(side + '-palm', PALMS[side]));
  const farFingers = node('g', {}, back);
  // Props use world coordinates inside this group; the rig supplies the
  // inverse wrist transform. Only the contacting fingers cover the object.
  const propLayer = node('g', {'data-grip-layer': side}, wrist);
  const [gripX, gripY] = spec.grip;
  const nearFingers = node('g', {'data-grip-depth': 'fingers', 'data-grip-origin': side,
    'data-grip-x': gripX, 'data-grip-y': gripY, display: 'none'}, wrist);
  const digits = FINGERS[side].map(([base, joint, tip, width], i) => {
    const group = node('g', {'data-digit': i}, farFingers);
    const segments = [[base, joint], [joint, tip]].map(([a, b], index) => {
      const length = Math.hypot(b[0] - a[0], b[1] - a[1]);
      const basis = frame(a, b);
      // Generate the same silhouette in the source coordinate frame as the
      // original PNG. The circular pad at the far end of a fingertip stays soft.
      const p = (x, y) => {
        const v = basis.transformPoint({x, y});
        return v.x.toFixed(2) + ' ' + v.y.toFixed(2);
      };
      const end = length;
      const w = width * (index ? .98 : 1);
      const path = index
        ? `M ${p(-2,-w*.68)}
           Q ${p(1,-w)} ${p(end*.27,-w)} L ${p(end*.72,-w*.94)}
           Q ${p(end+1,-w*.74)} ${p(end,0)}
           Q ${p(end,w*.72)} ${p(end*.76,w*.88)}
           Q ${p(end*.44,w*1.02)} ${p(end*.17,w*.93)}
           Q ${p(-3,w*.8)} ${p(-2,w*.48)} Z`
        : `M ${p(-3,-w*.62)}
           Q ${p(0,-w)} ${p(end*.25,-w)} L ${p(end*.79,-w*.96)}
           Q ${p(end+1,-w*.85)} ${p(end+2,-w*.46)} L ${p(end+2,w*.53)}
           Q ${p(end,w*.95)} ${p(end*.8,w*.98)} L ${p(end*.2,w)}
           Q ${p(-2,w*.95)} ${p(-3,w*.52)} Z`;
      const layer = node('g', {}, group);
      const bearing = node('ellipse', {cx: a[0], cy: a[1], rx: w*.83, ry: w*.85, fill: jointFill}, layer);
      const plate = node('g', {}, layer);
      use(plate, pathClip(side + '-digit-' + i + '-' + index, path));
      return {layer, bearing, plate, length, width:w, inverseBasis: basis.inverse()};
    });
    let uprightThumb = null;
    if (side === 'right' && i === 0) {
      const art = node('g', {'data-vector-thumb': 'true', display: 'none'}, group);
      const outline = node('path', {fill: 'none', stroke: '#25282a', 'stroke-width': 25,
        'stroke-linecap': 'round', 'stroke-linejoin': 'round'}, art);
      const plates = [
        node('path', {fill: 'none', stroke: '#dce1de', 'stroke-width': 18, 'stroke-linecap': 'round'}, art),
        node('path', {fill: 'none', stroke: '#edf0ec', 'stroke-width': 16, 'stroke-linecap': 'round'}, art)
      ];
      const highlights = plates.map(() => node('path', {fill: 'none', stroke: '#acb3af',
        'stroke-width': 2, 'stroke-linecap': 'round'}, art));
      const jointBearing = node('circle', {r: 6, fill: '#777f7e', stroke: '#292d2d', 'stroke-width': 3}, art);
      uprightThumb = {art, outline, plates, highlights, jointBearing};
    }
    return {group, base, joint, tip, segments, uprightThumb};
  });
  let mode = 'open';
  let amount = 0;
  let contactTip = null;
  let wristOffset = null;

  function update(nextMode, nextAmount) {
    const targetMode = GRIP_MODES.includes(nextMode) ? nextMode : mode;
    let t = targetMode === mode ? amount : 1;
    if (Number.isFinite(nextAmount)) t = clamp01(nextAmount);
    if (targetMode === 'open') t = 0;
    if (targetMode === mode && t === amount) return;
    const visible = t > 0;
    const writing = side === 'right' && targetMode === 'pen';
    const cylinder = side === 'right' && targetMode === 'popper';
    // Turn the palm away from the shaft around the existing wrist socket.
    // The prop layer and its world contact do not turn with the palm.
    const [wx, wy] = spec.wrist;
    const handRoll = new DOMMatrix().translate(wx, wy).rotate(writing ? -34*t : 0).translate(-wx, -wy);
    for (const layer of [back, nearFingers]) setMatrix(layer, handRoll);
    wristOffset = writing && visible ? WRITING_WRIST.map(value=>value*t) : null;
    const [dx,dy] = wristOffset ?? [0,0];
    const inverseRoll = handRoll.inverse();
    const wristInHand = inverseRoll.transformPoint({x:wx+dx,y:wy+dy});
    if (side === 'right') {
      const turn = writing ? t : 0;
      const cylinderTurn = cylinder ? t : 0;
      const palmDepth = new DOMMatrix().translate(wx, wy)
        .scale(1-.28*turn-.13*cylinderTurn, 1-.31*turn-.11*cylinderTurn).translate(-wx,-wy);
      setMatrix(palm, palmDepth);
      setMatrix(knuckles, palmDepth.translate(1113,0).scale(-1,1));
    }
    const contact = inverseRoll.transformPoint({x:gripX-dx,y:gripY-dy});
    nearFingers.setAttribute('data-grip-x', contact.x);
    nearFingers.setAttribute('data-grip-y', contact.y);
    contactTip = null;
    // At the start of a pickup, ease from the intact photo into the matched
    // segmented plates. Small differences in their antialiased edges stay quiet.
    const shellBlend = clamp01(t / .18);
    for (const layer of [back, nearFingers]) {
      layer.setAttribute('display', visible ? 'inline' : 'none');
      layer.setAttribute('opacity', shellBlend*(targetMode==='pistol'?1-clamp01((t-.25)/.5):1));
    }
    openHand.setAttribute('display', shellBlend < 1 ? 'inline' : 'none');
    openHand.setAttribute('opacity', 1 - shellBlend);
    wrist.setAttribute('data-grip', targetMode);
    const thumbDigit = digits[0];
    const thumb = thumbDigit.uprightThumb;
    const visibleThumb = Boolean(thumb && visible && targetMode === 'thumbs-up');
    if (thumb) {
      thumb.art.setAttribute('display', visibleThumb ? 'inline' : 'none');
      for (const segment of thumbDigit.segments) {
        segment.layer.setAttribute('display', visibleThumb ? 'none' : 'inline');
      }
    }
    // The thumb crosses the shaft in depth. Its distal pad stays visible on
    // the near side even though its base runs behind the pen.
    if (side === 'right') {
      const pad = thumbDigit.segments[1].layer;
      const layer = writing && visible ? nearFingers : thumbDigit.group;
      if (pad.parentNode !== layer) layer.append(pad);
    }
    if (visible) {
      const near = writing ? [1] : NEAR_DIGITS[targetMode];
      const inward = side === 'left' ? 1 : -1;
      for (const [i, digit] of digits.entries()) {
        const parent = near.includes(i) ? nearFingers : farFingers;
        if (digit.group.parentNode !== parent) parent.append(digit.group);
        const [mx, my, tx, ty] = CLOSED[targetMode][i];
        const [gx, gy] = spec.grip;
        const [closedBase, closedJoint, closedTip, width] = writing ? WRITING_DIGITS[i] :
          [digit.base,[gx + inward*mx, gy + my], [gx + inward*tx, gy + ty],1];
        const base = between(digit.base, closedBase, t);
        const depth = 1+(width-1-(cylinder?(i===0?.08:.14):0))*t;
        const joint = between(digit.joint, closedJoint, t);
        const tip = between(digit.tip, closedTip, t);
        if (writing) {
          joint[0]-=(wristInHand.x-wx)*.58;
          joint[1]-=(wristInHand.y-wy)*.58;
          tip[0]-=wristInHand.x-wx;
          tip[1]-=wristInHand.y-wy;
        }
        if (i === (writing ? 1 : 2)) {
          const point = handRoll.transformPoint({x:tip[0],y:tip[1]});
          contactTip = [point.x,point.y];
        }
        const points = [base, joint, tip];
        if (visibleThumb && digit === thumbDigit) drawUprightThumb(thumb, points);
        digit.segments.forEach((segment, j) => {
          const a = points[j], b = points[j+1];
          const distance = Math.hypot(b[0]-a[0], b[1]-a[1]);
          // Rotate each photographed plate about its hinge. The writing view
          // foreshortens its width as the palm turns edge-on.
          const placed = frame(a, b).scale(distance / segment.length, depth);
          setMatrix(segment.plate, placed.multiply(segment.inverseBasis));
          segment.bearing.setAttribute('cx', a[0]);
          segment.bearing.setAttribute('cy', a[1]);
          segment.bearing.setAttribute('rx', segment.width*.83*depth);
          segment.bearing.setAttribute('ry', segment.width*.85*depth);
        });
      }
    }
    mode = targetMode;
    amount = t;
  }

  wrist.setAttribute('data-grip', mode);
  return {propLayer, update, get amount() { return amount; }, get contactTip() { return contactTip; }, get wristOffset() { return wristOffset; }};
}
