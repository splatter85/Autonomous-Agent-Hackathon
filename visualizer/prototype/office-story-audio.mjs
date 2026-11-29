// Original mono Foley and a nonverbal mechanical voice for Bell. All four
// recipes use the Workshop's existing envelopes, synthesis rate and output bus.
const tau=2*Math.PI;
function swell(t,length,attack,release) {
  return t<0||t>=length ? 0 : Math.min(1,t/attack,(length-t)/release);
}
function ring(t,frequency,decay) {
  return t<0 ? 0 : Math.sin(tau*frequency*t)*Math.exp(-decay*t);
}

export const officeStorySamples=Object.freeze({
  'office-lighter'(t,tune,low,mid,hiss) {
    const wheel=swell(t-.030,.063,.007,.02);
    const flame=swell(t-.085,.14,.017,.094);
    return .47*ring(t,2100*tune,96)+.31*ring(t-.026,970*tune,72)+
      wheel*(.76*hiss+.25*Math.sin(tau*610*t*tune)*mid)+flame*(.58*mid+.67*low);
  },
  'office-drag'(t,tune,low,mid,hiss) {
    const breath=swell(t,.64,.13,.21);
    const pressure=Math.sin(Math.PI*t/.64);
    return breath*(.72*mid+.31*low+.21*hiss+
      .09*pressure*Math.sin(tau*tune*(460*t-115*t*t)));
  },
  'office-boss'(t,tune,low,mid) {
    // Three descending syllables, with a brief silence between each. The
    // shared envelope keeps Bell's clipped delivery distinct from Worker hums.
    let start=0,pitch=156;
    if(t>=.41){start=.41;pitch=113;}else if(t>=.205){start=.205;pitch=138;}
    const q=t-start,gate=swell(q,start===.41?.28:.173,.014,.060);
    const phase=tau*tune*(pitch*q-31*q*q);
    return gate*(.54*Math.sin(phase)+.23*Math.sin(3*phase)+.13*Math.sin(5*phase)+
      .10*Math.sin(7*phase)+.17*mid+.09*low);
  },
  'office-extinguish'(t,tune,low,mid,hiss) {
    const press=swell(t-.022,.17,.013,.11),twist=swell(t-.14,.13,.017,.085);
    return .55*ring(t,184*tune,53)+.31*ring(t,1140*tune,74)+
      press*(.88*mid+.31*low)+twist*(.48*mid+.32*hiss)*(.7+.3*Math.sin(tau*31*t*tune));
  }
});
