// Foreground desk play needs affirmative idle, review and role evidence.
// Saved/imported observations never acquire the right to animate themselves.
export function deskSourceEligible({observation=null,feedCurrent=false,attached=false,demoState}={}) {
  if (observation) {
    const q=observation.quality,work=observation.workload;
    return attached===true && feedCurrent===true && q?.activity==='current' &&
      observation.phase==='idle' && observation.activeItem===null &&
      work?.pendingQuality==='current' && work.pending===0 &&
      q.reviews==='current' && observation.reviewCount===0 &&
      q.director==='current' && observation.director===false &&
      q.continuity==='current' && observation.continuity===false;
  }
  return !attached && demoState?.phase==='idle' && demoState.activeItem===null &&
    Array.isArray(demoState.queued) && demoState.queued.length===0 &&
    Array.isArray(demoState.reviews) && demoState.reviews.length===0 &&
    demoState.director===false && demoState.continuity===false;
}
