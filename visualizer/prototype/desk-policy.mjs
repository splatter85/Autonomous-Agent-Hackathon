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

// These are office fiction, never indicators that a role is working or a job finished.
// Some producers cannot report Director or Continuity. A never-observed role is
// not a positive conflict; a previously observed but stale role is not clearance.
// Operational work facts and ordinary foreground desk gestures retain their stricter rules.
export function groundedOfficeCutEligible({phase,activeItem,queueCount,reviewCount,director,continuity,quality:q}={}){
 if(!q||q.activity!=='current'||!['idle','stopped'].includes(phase)||activeItem!==null||
    q.workerQueue!=='current'||queueCount!==0||q.reviews!=='current'||reviewCount!==0)return false;
 const clear=(quality,flag)=>quality==='current'?flag===false:quality==='unavailable'&&flag===null;
 return clear(q.director,director)&&clear(q.continuity,continuity);
}
export function groundedOfficeSourceEligible({observation=null,feedCurrent=false,attached=false,demoState}={}){
 if(!observation)return deskSourceEligible({demoState,attached});
 return attached===true&&feedCurrent===true&&groundedOfficeCutEligible({
  ...observation,queueCount:observation.workload?.pending,quality:{
   ...observation.quality,workerQueue:observation.workload?.pendingQuality}});
}
