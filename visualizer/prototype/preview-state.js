/** State for authored local fixtures only. This is not a live ETHOS adapter. */
export function createPreviewState() {
  return {received:[],queued:[],completed:[],dispatched:[],delivered:[],departures:[],reviews:[],seen:[],history:[],phase:'idle',intake:'off',director:false,continuity:false,activeItem:null,paper:null,status:'Ready for work'};
}

const validType = new Set(['intake','work.started','work.completed','dispatch','delivery','review.open','review.closed','role','idle','sample.interrupted']);

/** Explicit event identity prevents duplicate counters and duplicate departures. */
export function applyPreviewEvent(previous, event) {
  if (!event || typeof event.id!=='string' || !event.id || !validType.has(event.type)) throw new TypeError('A fixture event needs a stable id and known type');
  if (previous.seen.includes(event.id)) return previous;
  if (['intake','work.started','work.completed','dispatch','delivery','sample.interrupted'].includes(event.type) && (typeof event.item!=='string'||!event.item)) throw new TypeError('This event requires an item identity');
  if (event.type.startsWith('review.') && (typeof event.reviewId!=='string'||!event.reviewId)) throw new TypeError('A review transition requires its own identity');
  if (event.type==='role' && (!['director','continuity'].includes(event.role)||typeof event.active!=='boolean')) throw new TypeError('A role transition needs a known role and boolean state');
  if (event.type==='intake' && event.flagged && (event.reviewRoute!==true || !event.reviewId)) throw new TypeError('Flagged intake needs an established review route and review identity');
  const state=structuredClone(previous);
  state.seen.push(event.id);
  const history={id:event.id,type:event.type,label:event.label||event.type};
  for(const key of ['item','reviewId','retainedNote'])if(event[key]!==undefined)history[key]=event[key];
  state.history.push(history);
  const add=(key,item)=>{if(!state[key].includes(item))state[key].push(item);};
  const affectsCurrent=state.activeItem===null||state.activeItem===event.item;
  switch(event.type){
    case 'intake':{
      if(state.received.includes(event.item))break;
      if(event.queued===true||(state.activeItem!==null&&state.activeItem!==event.item&&state.phase!=='idle')){
        add('received',event.item);add('queued',event.item);state.intake=event.flagged?'red':'green';break;
      }
      add('received',event.item);state.activeItem=event.item;state.paper='intake';state.phase='intake';state.intake=event.flagged?'red':'green';state.status=event.flagged?'Flagged paper received · review route':'Paper received at INTAKE';
      break;
    }
    case 'work.started':state.queued=state.queued.filter(id=>id!==event.item);state.activeItem=event.item;state.phase='working';state.paper='working';state.intake='off';state.status='Working on the paper';break;
    case 'work.completed':add('completed',event.item);if(affectsCurrent){state.phase='completed';state.paper='completed';state.intake='off';state.status='Completed locally · waiting to send';}break;
    case 'dispatch':{
      const first=!state.departures.includes(event.item);add('dispatched',event.item);add('departures',event.item);
      if(first&&affectsCurrent){state.phase='dispatch';state.paper=null;state.status='Outbound capsule dispatched';}
      break;
    }
    case 'delivery':{
      add('delivered',event.item);add('departures',event.item);
      if(affectsCurrent){state.phase='delivered';state.paper=null;state.status='Delivery confirmed';}break;
    }
    case 'review.open':add('reviews',event.reviewId);if(affectsCurrent){state.phase='review';state.intake='off';if(!event.retainedNote)state.paper=null;state.status=event.retainedNote?'A separate review note remains on the desk':'Paper routed to the review tray';}break;
    case 'review.closed':state.reviews=state.reviews.filter(id=>id!==event.reviewId);state.status=state.reviews.length?'Review slip resolved · other slips remain':'Review slip resolved';break;
    case 'role':state[event.role]=event.active;break;
    case 'sample.interrupted':
      if (state.activeItem === event.item) {
        state.activeItem=null;state.phase='stopped';state.paper=null;state.intake='off';
        state.status='Ready for the next assignment';
      }
      break;
    case 'idle':state.activeItem=null;state.phase='idle';state.intake='off';state.status=state.queued.length?'At rest · received assignments await a work-start event':state.reviews.length?'At rest · review slips remain':'At rest';break;
  }
  return state;
}

export function counters(state){return {received:state.received.length,completed:state.completed.length,reviewCount:state.reviews.length};}
