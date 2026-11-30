import {createHandGrip} from "./grips.js";
import {liftShoulderKeepingWrist,linkRotation} from "./worker-groove.mjs";

// Fixed-view Pixel puppet. All joint and clip coordinates are measured in the
// recovered 1086 × 1448 seated image. Positive rotation is clockwise on screen.
const NS = "http://www.w3.org/2000/svg";
const ORIGIN = { x: 768, y: 177, scale: 0.48 };
const NECK = { x: 543, y: 535 };
const SEAT = { x: 543, y: 900 };
const CHAIR = { x: 836, y: 634, scale: 1.55 };
const HINGE = { x: 543, y: 770 };

// The JPEG's white background is clipped by its outer silhouette. The line
// across the collar removes the baked head; the moving head owns that joint.
const BODY_OUTLINE = `M448 508 Q544 534 636 508
  L677 524 692 538 702 556 708 587 704 621 698 631 692 657 664 727
  658 739 648 747 650 769 669 786 678 788 688 796 702 822 708 854 754 878
  780 902 794 924 802 948 802 989 796 1011 786 1030 796 1075 798 1115
  792 1152 778 1197 770 1243 792 1278 798 1337 802 1347 800 1368
  786 1380 730 1386 665 1384 635 1378 616 1363 616 1338 620 1333
  626 1274 648 1243 644 1196 630 1135 630 1103 634 1076 652 1027
  616 1004 589 976 562 980 502 978 460 1023 474 1066 480 1099
  480 1125 468 1192 464 1243 484 1270 494 1334 498 1343 498 1365
  489 1374 477 1380 420 1386 341 1382 323 1376 312 1365 318 1289
  326 1265 342 1244 314 1122 314 1086 326 1037 306 1021 292 1001
  286 971 286 949 296 921 312 897 342 870 380 852 392 807 405 790
  420 786 436 769 438 748 426 739 396 671 388 631 380 619 378 590
  382 555 390 540 409 522 Z`;

const ARMS = {
  left: {
    shoulder: [395, 582], elbow: [281, 724], wrist: [325, 819],
    grip: [356, 867], fingertip: [366, 898], bounds: [211, 501, 442, 927],
    // Each seam runs left to right across a recessed black mechanical joint.
    elbowSeam: "M211 748 L233 733 Q251 716 267 714 Q294 706 322 728 L344 745 442 745",
    wristSeam: "M211 886 L281 872 Q268 854 270 833 Q273 804 296 789 Q327 770 356 788 L382 807 442 807",
    upperEnd: "M211 693 L237 701 Q241 715 248 723 Q279 703 309 718 Q323 723 333 732 Q338 735 343 725 L357 699 442 699",
    elbowCap: [288, 721, 47, 30, 13], wristAxis: -33
  },
  right: {
    shoulder: [689, 582], elbow: [803, 724], wrist: [776, 819],
    grip: [743, 867], fingertip: [732, 898], bounds: [657, 501, 877, 927],
    elbowSeam: "M657 747 L746 747 Q765 722 783 715 Q808 703 834 720 L854 738 877 749",
    wristSeam: "M657 810 L719 802 Q745 776 775 780 Q802 783 821 805 Q844 831 825 873 L877 889",
    upperEnd: "M657 696 L738 696 Q744 720 750 734 Q755 734 765 726 Q796 705 819 713 Q829 713 840 724 Q847 715 850 702 L877 690",
    elbowCap: [795, 721, 47, 30, -13], wristAxis: 33
  }
};

function node(tag, attrs, parent) {
  const element = document.createElementNS(NS, tag);
  for (const [key, value] of Object.entries(attrs)) element.setAttribute(key, String(value));
  if (parent) parent.append(element);
  return element;
}

function pivot(matrix, [x, y], degrees) {
  return matrix.translate(x, y).rotate(degrees).translate(-x, -y);
}

function project(matrix, [x, y]) {
  const p = matrix.transformPoint({ x, y });
  return { x: p.x, y: p.y };
}

function setMatrix(layer, m) {
  layer.setAttribute("transform", `matrix(${m.a} ${m.b} ${m.c} ${m.d} ${m.e} ${m.f})`);
}

function turnForearmForHand(lower, hand, spec, offset) {
  const hinge = project(lower, spec.elbow);
  const start = project(hand, spec.wrist);
  const fittedHand = hand.translate(...offset);
  const end = project(fittedHand, spec.wrist);
  const angle = point => Math.atan2(point.y-hinge.y,point.x-hinge.x)*180/Math.PI;
  const length = point => Math.hypot(point.x-hinge.x,point.y-hinge.y);
  // The narrower writing view projects the cuff farther from the fingertips.
  // Pivot on the same elbow and foreshorten only along the lower link.
  const fittedLower = new DOMMatrix().translate(hinge.x,hinge.y).rotate(angle(end))
    .scale(length(end)/length(start),1).rotate(-angle(start)).translate(-hinge.x,-hinge.y).multiply(lower);
  return {lower:fittedLower, hand:fittedHand};
}

function writingElbow(shoulder, elbow, wrist, side, weight) {
  const direction = side === "left" ? -1 : 1;
  const reach = (elbow.x-shoulder.x)*direction;
  const opening = side === "left" ? 47 : 43;
  if (reach >= opening || wrist.y <= shoulder.y) return elbow;
  const upper = Math.hypot(elbow.x-shoulder.x,elbow.y-shoulder.y);
  const lower = Math.hypot(wrist.x-elbow.x,wrist.y-elbow.y);

  function fit(x) {
    const reachAt = (point,length) => Math.sqrt((length*1.26)**2-(x-point.x)**2);
    let top = Math.max(shoulder.y,wrist.y-reachAt(wrist,lower));
    let bottom = Math.min(wrist.y,shoulder.y+reachAt(shoulder,upper));
    if (!(top <= bottom)) return null;
    // Balance the projected link lengths so the bend reads as one arm.
    for (let step=0;step<12;step++) {
      const y = (top+bottom)/2;
      const upperScale = Math.hypot(x-shoulder.x,y-shoulder.y)/upper;
      const lowerScale = Math.hypot(wrist.x-x,wrist.y-y)/lower;
      if (upperScale < lowerScale) top=y;
      else bottom=y;
    }
    return {x,y:(top+bottom)/2};
  }

  const travel = direction*(opening-reach)*weight;
  const target = fit(elbow.x+travel);
  if (target) return target;
  // A lifted or nearly straight arm may need a smaller opening on approach.
  let low = 0, high = 1, result = elbow;
  for (let step=0;step<10;step++) {
    const fraction = (low+high)/2;
    const trial = fit(elbow.x+travel*fraction);
    if (trial) {result=trial;low=fraction;}
    else high=fraction;
  }
  return result;
}

function fitWritingLink(frame, from, to, nextFrom, nextTo) {
  const dx = to.x-from.x, dy = to.y-from.y;
  const nx = nextTo.x-nextFrom.x, ny = nextTo.y-nextFrom.y;
  return new DOMMatrix().translate(nextFrom.x,nextFrom.y).rotate(Math.atan2(ny,nx)*180/Math.PI)
    .scale(Math.hypot(nx,ny)/Math.hypot(dx,dy),1).rotate(-Math.atan2(dy,dx)*180/Math.PI)
    .translate(-from.x,-from.y).multiply(frame);
}

const rotationLimits = { Shoulder: 150, Elbow: 155, Wrist: 110 };

export function createPixelRig({ chairLayer, bodyLayer, armLayer, assetBase, idPrefix = "pixel" }) {
  const mounted = [];
  const root = (parent, part) => {
    const group = node("g", { "data-pixel-part": part, "pointer-events": "none" }, parent);
    mounted.push(group);
    return group;
  };

  const chairRoot = root(chairLayer, "chair");
  const defs = node("defs", {}, chairRoot);
  const url = key => `url(#${idPrefix}-${key})`;
  const pathClip = (id, d) => {
    const clip = node("clipPath", { id: `${idPrefix}-${id}`, clipPathUnits: "userSpaceOnUse" }, defs);
    node("path", { d }, clip);
    return url(id);
  };

  const baseURL = new URL(assetBase.replace(/\/?$/, "/"), document.baseURI);
  function bitmap(parent, file, width, height, clip) {
    return node("image", {
      href: new URL(`recovered-20261127/${file}`, baseURL).href,
      x: 0, y: 0, width, height, "clip-path": clip, preserveAspectRatio: "none"
    }, parent);
  }

  // The pedestal, lever and wheels remain planted while the upholstered
  // assembly foreshortens around the fixed support directly under the seat.
  const stand = node("g", { "data-pixel-part": "chair-base" }, chairRoot);
  const upholstery = node("g", { "data-pixel-part": "chair-seat-back" }, chairRoot);
  const chairFile = "shared-chair-brown-brass.png";
  const chairBaseClip = pathClip("chair-base", "M557 714 H1115 V929 H557 Z");
  const chairSeatClip = pathClip("chair-seat", "M557 228 H1115 V721 H557 Z");
  bitmap(stand, chairFile, 1672, 941, chairBaseClip);
  bitmap(upholstery, chairFile, 1672, 941, chairSeatClip);

  const robotRoot = root(bodyLayer, "body");
  const behind = node("g", { "data-pixel-part": "arms-behind-desk" }, robotRoot);
  const movingSeat = node("g", { "data-pixel-part": "seated-pelvis" }, robotRoot);
  const upperBody = node("g", { "data-pixel-part": "torso" }, movingSeat);
  const outline = pathClip("body-outline", BODY_OUTLINE);
  const bodyFile = "pixel-armless-body-with-head.jpeg";
  const lower = node("g", { "clip-path": outline }, movingSeat);
  // Draw the pelvis under the abdomen, then both arms over the torso even
  // when below the desktop. Chair armrests stay behind all robot layers.
  movingSeat.insertBefore(lower, upperBody);
  bitmap(lower, bodyFile, 1086, 1448, pathClip("legs", "M280 768 Q545 799 806 768 V1392 H280 Z"));
  const torsoClip = node("g", { "clip-path": outline }, upperBody);
  bitmap(torsoClip, bodyFile, 1086, 1448, pathClip("torso", "M280 500 H806 V777 Q545 802 280 777 Z"));
  // The upper shells overlap the torso, but the moving head must paint over
  // them. Forearms and hands remain in their original desk-depth layer.
  const shoulders = node("g", { "data-pixel-part": "shoulders-behind-head" }, upperBody);
  const headMount = node("g", { "data-pixel-part": "head-mount" }, upperBody);
  robotRoot.append(behind);
  const front = root(armLayer, "arms-front-of-desk");
  const restShadow = node("ellipse", {"data-pixel-part": "rest-elbow-contact", rx: 17, ry: 3,
    fill: "#352112", display: "none"}, front);
  // Repaint the portion of a forward upper arm crossing the desk, without
  // bringing the shoulder itself back in front of the face.
  const deskUpperClip = node("clipPath", {id: `${idPrefix}-desk-upper`, clipPathUnits: "userSpaceOnUse"}, defs);
  node("rect", {x: 0, y: 530, width: 1536, height: 335}, deskUpperClip);

  const steel = node("radialGradient", {
    id: idPrefix + "-joint-metal", cx: ".38", cy: ".27", r: ".76"
  }, defs);
  for (const [offset, color] of [["0", "#82786c"], [".32", "#514a42"], [".63", "#302d29"], [".84", "#191919"], ["1", "#080909"]]) {
    node("stop", { offset, "stop-color": color }, steel);
  }

  // Concentric races catch a narrow rim of light where a strongly bent
  // shell reveals its end. The rings stay on their respective joint axes.
  function jointRace(layer, x, y, rx, ry, angle) {
    const race = node("g", {transform: `translate(${x} ${y}) rotate(${angle})`}, layer);
    node("ellipse", {rx, ry, fill: url("joint-metal"), stroke: "#242220", "stroke-width": 1.5}, race);
    node("ellipse", {rx: rx*.92, ry: ry*.87, fill: "none", stroke: "#8d8274",
      "stroke-opacity": .55, "stroke-width": 1.2}, race);
    node("ellipse", {rx: rx*.86, ry: ry*.80, fill: "none", stroke: "#141414", "stroke-width": 1.7}, race);
    return race;
  }

  const armGroups = {};
  const gripPoses = {};
  function installWritingHand(wrist,propLayer,forearm,elbow,spec) {
    // The same empty hand sits behind the pen, with just its index in front.
    const source = idPrefix + "-writing-hand";
    const hand = node("image", {id:source,width:1309,height:1202}, defs);
    const indexClip = pathClip("writing-index",
      "M400 426 Q479 368 539 461 Q580 513 529 592 Q474 671 412 760 Q362 838 351 911 Q342 960 361 1020 Q382 1081 339 1094 Q283 1104 244 1030 Q192 951 204 869 Q210 777 249 687 Q299 568 400 426Z");
    const mount = `translate(${spec.wrist.join(" ")}) rotate(-52) scale(1.26 1.08) rotate(31) scale(.127) translate(-714 -661)`;
    const back = node("g", {"data-writing-plate":"back",transform:mount}, wrist);
    node("use", {href:"#"+source}, back);
    wrist.insertBefore(back,propLayer);
    const front = node("g", {"data-writing-plate":"index",transform:mount}, wrist);
    node("use", {href:"#"+source,"clip-path":indexClip}, front);
    // The forearm lip overlaps the ball where it enters the sleeve.
    const rimId = idPrefix + "-writing-sleeve";
    forearm.id = rimId;
    node("use", {href:"#"+rimId,"data-writing-rim":""}, elbow);
    const active='[data-pixel-part="right-hand"][data-grip="pen"][data-writing-ready]:has(> [data-grip-layer] > [data-prop="pen"][data-pixel-writing-angle][display="inline"])';
    node("style",{},defs).textContent = `
      [data-writing-plate],[data-writing-rim]{display:none}
      ${active} > [data-writing-plate],${active} + [data-writing-rim]{display:inline}
      ${active} > [data-grip-depth]{visibility:hidden}`;
    const probe=new Image();
    probe.addEventListener("load",()=>hand.setAttribute("href",probe.src),{once:true});
    hand.addEventListener("load",()=>wrist.setAttribute("data-writing-ready",""),{once:true});
    probe.src=new URL("continuation-20261127/pixel-grips/pixel-writing-hand.png",baseURL).href;
  }

  for (const [side, spec] of Object.entries(ARMS)) {
    const [x0, y0, x1, y1] = spec.bounds;
    const upperClip = pathClip(`${side}-upper`, `${spec.elbowSeam} L${x1} ${y0} H${x0} Z`);
    const roundedEndClip = pathClip(`${side}-rolled-end`, `${spec.upperEnd} L${x1} ${y0} H${x0} Z`);
    const aboveWrist = pathClip(`${side}-before-wrist`, `${spec.wristSeam} L${x1} ${y0} H${x0} Z`);
    const belowElbow = pathClip(`${side}-after-elbow`, `${spec.elbowSeam} L${x1} ${y1} H${x0} Z`);
    const handClip = pathClip(`${side}-hand`, `${spec.wristSeam} L${x1} ${y1} H${x0} Z`);
    const file = `pixel-arm-viewer-${side}.png`;
    const sourceId = idPrefix + "-" + side + "-source";
    node("image", {id: sourceId, href: new URL("recovered-20261127/" + file, baseURL).href,
      x: 0, y: 0, width: 1086, height: 1448, preserveAspectRatio: "none"}, defs);
    const shell = (layer, clip) => node("use", {href: "#" + sourceId, "clip-path": clip}, layer);
    const shoulderId = `${idPrefix}-${side}-upper-arm`;
    const shoulder = node("g", { id: shoulderId, "data-pixel-part": side + "-upper-arm" }, shoulders);
    const deskUpper = node("g", {"clip-path": url("desk-upper")}, front);
    const deskUpperFrame = node("g", {}, deskUpper);
    node("use", {href: "#" + shoulderId}, deskUpperFrame);
    // The rounded metal end of the upper tube lies behind both moving shells.
    // A neutral elbow uses the unmodified seam so the original pose recomposes.
    const [ex, ey, erx, ery, axis] = spec.elbowCap;
    const elbowBearing = jointRace(shoulder, ex, ey, erx, ery, axis);
    // Fade just the original seam over the rounded shell end as the elbow
    // bends. The socket is exposed progressively during the first 14 degrees.
    const upperImage = shell(shoulder, upperClip);
    const roundedUpper = shell(shoulder, roundedEndClip);
    const elbow = node("g", { "data-pixel-part": side + "-forearm" }, front);
    const [wx, wy] = spec.wrist;
    // The fixed socket belongs to the forearm. Its dark elliptical end meets
    // the rolled cuff while the hand and its smaller ball swivel above it.
    const wristSocket = jointRace(elbow, wx, wy + 8, 64, 39, side === "left" ? -40 : 40);
    const forearm = node("g", { "clip-path": belowElbow }, elbow);
    shell(forearm, aboveWrist);
    const wrist = node("g", { "data-pixel-part": side + "-hand" }, elbow);
    const wristBearing = node("ellipse", {
      cx: wx, cy: wy, rx: 50, ry: 29, transform: `rotate(${spec.wristAxis} ${wx} ${wy})`,
      fill: url("joint-metal")
    }, wrist);
    const hand = createHandGrip({side, wrist, spec, handClip, sourceId,
      jointFill: url("joint-metal"), node, pathClip, setMatrix});
    if (side === "right") installWritingHand(wrist,hand.propLayer,forearm,elbow,spec);
    armGroups[side] = { shoulder, deskUpper, deskUpperFrame, elbow, wrist, elbowBearing, wristBearing, wristSocket, upperImage, roundedUpper, hand };
  }

  const base = new DOMMatrix().translate(ORIGIN.x, ORIGIN.y).scale(ORIGIN.scale).translate(-SEAT.x, 0);
  const chairPlacement = base.translate(SEAT.x, SEAT.y).scale(CHAIR.scale).translate(-CHAIR.x, -CHAIR.y);
  const pose = { recline: 0, lean: 0, shiftX: 0, leftArmDepth: "front", rightArmDepth: "front" };
  for (const side of Object.keys(ARMS)) {
    for (const joint of Object.keys(rotationLimits)) pose[side + joint] = 0;
  }
  const scene = {};
  let physicalHeadFrame=new DOMMatrix();

  function setPose(next = {}) {
    function setNumber(key, lo, hi) {
      if (typeof next[key] === "number" && Number.isFinite(next[key])) {
        pose[key] = Math.min(hi, Math.max(lo, next[key]));
      }
    }
    setNumber("recline", 0, 18);
    setNumber("lean", -10, 10);
    setNumber("shiftX", -280, 180);
    // A shared depth resets both arms. A side supplied on the same call wins.
    for (const side of Object.keys(ARMS)) {
      const key = side + "ArmDepth";
      const depth = next[key] ?? next.armDepth;
      if (depth === "front" || depth === "behind") pose[key] = depth;
    }
    const recline = pose.recline / 18;
    const identity = new DOMMatrix();
    const chairPitch = identity.translate(836, 720).scale(1 - .012 * recline, 1 - .095 * recline).translate(-836, -720);
    const roll = identity.translate(pose.shiftX, 0);
    setMatrix(stand, roll.multiply(chairPlacement));
    setMatrix(upholstery, roll.multiply(chairPlacement).multiply(chairPitch));
    // Seat displacement follows the same hinge as the chair. Only the trunk
    // foreshortens and leans independently; knees stay supported.
    const seatDrop = (720 - CHAIR.y) * .095 * recline * CHAIR.scale;
    const pelvis = roll.multiply(base).translate(0, seatDrop);
    const trunk = pivot(identity, [HINGE.x, HINGE.y], pose.lean)
      .translate(SEAT.x, SEAT.y).scale(1 - .026 * recline, 1 - .095 * recline).translate(-SEAT.x, -SEAT.y);
    const sway = Number.isFinite(next.torsoSway) ? next.torsoSway : 0;
    const swayedTrunk = sway ? pivot(identity, [HINGE.x, HINGE.y], sway).multiply(trunk) : trunk;
    setMatrix(movingSeat, pelvis);
    setMatrix(upperBody, swayedTrunk);
    const trunkScene = pelvis.multiply(trunk);
    const swayedScene = sway ? pelvis.multiply(swayedTrunk) : trunkScene;
    physicalHeadFrame=swayedScene;
    scene.seat = project(pelvis, [SEAT.x, SEAT.y]);
    scene.neck = project(swayedScene, [NECK.x, NECK.y]);
    for (const [side, spec] of Object.entries(ARMS)) {
      for (const [joint, limit] of Object.entries(rotationLimits)) setNumber(side + joint, -limit, limit);
      const chain = armGroups[side];
      const depthGroup = pose[side + "ArmDepth"] === "behind" ? behind : front;
      if (chain.elbow.parentNode !== depthGroup) depthGroup.append(chain.elbow);
      chain.deskUpper.setAttribute("display", depthGroup === front ? "inline" : "none");
      let shoulder = pivot(trunkScene, spec.shoulder, pose[side + "Shoulder"]);
      let elbow = pivot(identity, spec.elbow, pose[side + "Elbow"]);
      let wrist = pivot(identity, spec.wrist, pose[side + "Wrist"]);
      chain.hand.update(next[side + "Grip"], next[side + "GripAmount"]);
      const canonicalHand = shoulder.multiply(elbow).multiply(wrist);
      if (chain.hand.wristOffset) {
        const fitted = turnForearmForHand(shoulder.multiply(elbow),canonicalHand,spec,chain.hand.wristOffset);
        elbow = shoulder.inverse().multiply(fitted.lower);
        wrist = fitted.lower.inverse().multiply(fitted.hand);
      }
      const writing = side === "left" ? next.leftGrip === "sheet" : chain.hand.wristOffset;
      if (writing && next.writingElbowRoom > 0) {
        const lower = shoulder.multiply(elbow), hand = lower.multiply(wrist);
        const s = project(shoulder,spec.shoulder), e = project(lower,spec.elbow), w = project(hand,spec.wrist);
        const opened = writingElbow(s,e,w,side,Math.min(1,next.writingElbowRoom));
        if (opened !== e) {
          const fittedLower = fitWritingLink(lower,e,w,opened,w);
          shoulder = fitWritingLink(shoulder,s,e,s,opened);
          elbow = shoulder.inverse().multiply(fittedLower);
          wrist = fittedLower.inverse().multiply(hand);
        }
      }
      const lift=Number.isFinite(next[side+"ShoulderLift"])?next[side+"ShoulderLift"]:0;
      // Solve from the already fitted cuff and preserve the authored hand matrix.
      if(lift>0||sway){
        const originalElbow=shoulder.multiply(elbow),originalHand=originalElbow.multiply(wrist);
        const s=project(shoulder,spec.shoulder),e=project(originalElbow,spec.elbow),w=project(originalHand,spec.wrist);
        const socket=project(swayedScene,spec.shoulder);
        const raised=liftShoulderKeepingWrist(s,e,w,lift+s.y-socket.y,socket.x-s.x);
        const upperShift=identity.translate(raised.shoulder.x,raised.shoulder.y)
          .rotate(linkRotation(s,e,raised.shoulder,raised.elbow)).translate(-s.x,-s.y);
        const lowerShift=identity.translate(raised.elbow.x,raised.elbow.y)
          .rotate(linkRotation(e,w,raised.elbow,w)).translate(-e.x,-e.y);
        shoulder=upperShift.multiply(shoulder);
        const raisedElbow=lowerShift.multiply(originalElbow);
        elbow=shoulder.inverse().multiply(raisedElbow);
        wrist=raisedElbow.inverse().multiply(originalHand);
        chain.shoulder.setAttribute("data-shoulder-lift",raised.lift.toFixed(4));
      }else chain.shoulder.setAttribute("data-shoulder-lift","0");
      setMatrix(chain.shoulder, swayedScene.inverse().multiply(shoulder));
      setMatrix(chain.deskUpperFrame, swayedScene);
      setMatrix(chain.elbow, shoulder.multiply(elbow));
      setMatrix(chain.wrist, wrist);
      const elbowBlend = Math.min(1, Math.abs(Math.atan2(elbow.b,elbow.a)*180/Math.PI) / 14);
      const wristBlend = Math.min(1, Math.abs(Math.atan2(wrist.b,wrist.a)*180/Math.PI) / 11);
      chain.elbowBearing.setAttribute("opacity", elbowBlend);
      chain.upperImage.setAttribute("opacity", 1 - elbowBlend);
      chain.roundedUpper.setAttribute("visibility", elbowBlend ? "visible" : "hidden");
      chain.wristBearing.setAttribute("opacity", wristBlend);
      chain.wristSocket.setAttribute("opacity", Math.max(wristBlend, chain.hand.amount));
      const elbowScene = shoulder.multiply(elbow);
      const handScene = elbowScene.multiply(wrist);
      scene[side + "Shoulder"] = project(shoulder, spec.shoulder);
      scene[side + "Elbow"] = project(elbowScene, spec.elbow);
      scene[side + "Wrist"] = project(handScene, spec.wrist);
      scene[side + "Grip"] = project(canonicalHand, spec.grip);
      scene[side + "Fingertip"] = project(handScene, chain.hand.contactTip || spec.fingertip);
      gripPoses[side] = {...scene[side + "Grip"], angle: Math.atan2(handScene.b, handScene.a) * 180 / Math.PI};
      setMatrix(chain.hand.propLayer, handScene.inverse());
    }
    // Only the fully planted idle elbow receives a small contact shadow on
    // the exposed wood beside the keyboard, never during work or gestures.
    const restWeight = Number.isFinite(next.restDeskWeight) ? Math.max(0, Math.min(1, next.restDeskWeight)) : 0;
    restShadow.setAttribute("display", restWeight ? "inline" : "none");
    if (restWeight) {
      const { x, y } = scene.rightElbow;
      restShadow.setAttribute("cx", x-3);
      restShadow.setAttribute("cy", y+14);
      restShadow.setAttribute("opacity", .27*restWeight);
    }
  }

  setPose();
  return {
    headMount, setPose,
    getHeadFrame(){return physicalHeadFrame;},
    getGripLayer(side) { return armGroups[side]?.hand.propLayer; },
    getGripPose(side) { return gripPoses[side] && {...gripPoses[side]}; },
    getAnchors() {
      // Neck and width are local for the head installer. All live points
      // (including sceneNeck) are in the 1536 × 865 room coordinate system.
      const { neck, ...points } = scene;
      return { neck: { ...NECK }, headWidth: 555, sceneNeck: { ...neck }, ...structuredClone(points) };
    },
    destroy() {
      for (const group of mounted) group.remove();
    }
  };
}
