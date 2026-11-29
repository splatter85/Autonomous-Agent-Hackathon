"""Map Rick's twenty named actions onto decoded intervals, objects and ownership for every native outcome."""
from pathlib import Path
import json
BASE=Path('evidence/c20/visual');LINK='../evidence/c20/visual/decoded/';out=Path('work-notes/c20-visual-owner-phases.md')
N=['Reaching toward the intake tray','Initial finger contact with the paper’s left edge','Closing the grip','Lifting the paper from the tray','Paper bending during pickup','Raising it into the reading position','Holding and visually examining the document','Lowering it toward the desk','Placing it on the desk and releasing the grip','Retrieving and holding the pen','Writing while maintaining correct nib contact','Repositioning or retrieving the paper','Rolling the paper into a cylinder','Transferring the rolled paper into its loading position','Inserting the paper into the outbound capsule','Retrieving and gripping the capsule','Transporting it toward the outbound tube','Inserting it behind the tube’s rim and releasing it','Placing review notes into the appropriate holder','Returning the hands and arms naturally to their resting positions']
C=['aureus','nexus','atlas','pixel'];D=['dispatch','review','split','local']
def intervals(name,idx,states):
    def phase(s):return [r for r in idx if r['act']=='work' and s.lower() in r['phase'].lower()]
    def around(c,before,after):
        return [r for r in idx if r['act']=='work' and c-before<=r['videoSeconds']<=c+after]
    def part(rows,a,b):
        if not rows:return []
        t=rows[0]['videoSeconds'];d=rows[-1]['videoSeconds']-t
        return [r for r in rows if t+d*a-1e-7<=r['videoSeconds']<=t+d*b+1e-7]
    reach=phase('reaching for the edge');lift=phase('lifting and reading');handoff=phase('passing the flagged')
    raised=lift or handoff;contact=next(r['videoSeconds'] for r in reach+raised if states[r['stateID']]['held'].get('paper')=='left')
    mat=phase('lowering the sheet');u=next((r['videoSeconds'] for r in mat if 'paper' not in states[r['stateID']]['held']),None)
    outlet=phase('carrying the closed');travel=phase('travelling inside');file=phase('carrying the sheet to review')
    ret=phase('taking the sheet by');roll=phase('folding and rolling');rest=[r for r in idx if r['act']=='settled']
    align=phase('aligning the rolled');insert=phase('sliding the result');grab=phase('retrieving the empty');up=phase('lifting the empty')
    terminal=travel or file or phase('placing the completed')
    return [reach,around(contact,.32,.08),around(contact,.16,.32),part(raised,0,.38),part(raised,0,.42),part(lift,.05,.56),part(lift,.48,1),part(mat,0,.78),
          around(u,.32,.40) if u else [],phase('picking up the pen')+phase('considering the assignment'),phase('writing with the nib'),
          (ret+part(phase('placing the completed'),0,.30)) if name=='local' else (handoff if name=='review' else (ret+part(roll,0,.24) if name=='split' else part(roll,0,.30))),
          roll,align,insert,grab+up,outlet,(part(outlet,.78,1)+part(travel,0,.32)),file,part(terminal,.78,1)+rest]
notes={
'dispatch':'The completed sheet leaves through the outbound tube. No review filing occurs.',
'review':'The red-flagged original travels directly from the intake hand to the other hand and into the review holder. Its short lift and bend are visible in the handoff window. The robot bypasses a reading hold, writing, rolling and packing. Row 19 follows the original flagged document.',
'split':'The marked result remains on the mat while the separate pre-staged red-tab note is retrieved and filed. Row 12 has two intervals for that distinct note and the later retrieval of the result. Only the result enters the capsule.',
'local':'The finished sheet goes into the local holding area. This route has no review-holder action or outbound carrier. Its later idle and celebration clips start after the hands settle.'}
lines=['# Owner-requested twenty motion phases','', 'The links below open chronological native contact sheets for the actual four outcomes and four casts. The first and last linked sheet delimit a review window. Adjacent sheets use consecutive sequence numbers. Time units are seconds on that case’s original WebM. The 80/160 ms photos bracket a contact or change of owner. Video frame, exact PTS and painted state ID are printed on every sheet. The recorded per-frame map also retains repeated encoded frames.','', 'Rows 2–5 and 8–9 overlap because the hand closes as the sheet starts to move and opens as it lands. Row 16 occurs before row 13 in the animation. The opaque desktop hides initial contact with the stored capsule. The reaching arm, continuous emergence, visible grasp above the desk and later two-hand uncapping support the retrieval. See the [cast-by-cast physical critique](c20-visual-review.md) for silhouette, bend, finger, nib and reach observations and the four contact boards.','']
signed=[]
for outcome in D:
    cells=[[] for _ in N];lines.extend(['## '+{'dispatch':'Outbound result','review':'Direct review','split':'Split review and dispatch','local':'Local completion'}[outcome],'',notes[outcome],'','| Requested phase | C-3PO | Sonny | Atlas | Pixel |','|---|---|---|---|---|'])
    for cast in C:
        src=next((BASE/'decoded').glob(cast+'-*-'+outcome+'-normal'));idx=json.loads((src/'frames.json').read_text());raw=BASE/'extended-matrix'/src.name
        states=[json.loads(q) for q in (raw/'states.ndjson').read_text().splitlines()];cert=json.loads((raw/'receipt.json').read_text())
        for j,row in enumerate(intervals(outcome,idx,states)):
            if not row:cells[j].append('—');continue
            row=sorted({r['videoFrame']:r for r in row}.values(),key=lambda r:r['videoFrame']);runs=[];cur=[]
            for r in row:
                if cur and r['videoSeconds']-cur[-1]['videoSeconds']>.49:runs.append(cur);cur=[]
                cur.append(r)
            if cur:runs.append(cur)
            label=[]
            for x in runs:
                start,end=x[0],x[-1];base=LINK+src.name+'/'
                if start['sheet']==end['sheet']:label.append(f"[{start['videoSeconds']:.2f}–{end['videoSeconds']:.2f}]({base}{start['sheet']})")
                else:label.append(f"[{start['videoSeconds']:.2f}]({base}{start['sheet']})–[{end['videoSeconds']:.2f}]({base}{end['sheet']})")
                signed.append({'phase':j+1,'action':N[j],'case':src.name,'source':cert['source'],'webm':cert['recordingSHA256'],'first':start,'last':end})
            cells[j].append(' / '.join(label))
    lines.extend('| '+str(j+1)+'. '+name+' | '+' | '.join(cells[j])+' |' for j,name in enumerate(N));lines.append('')
lines.extend(['A dash marks an action absent from that outcome. The close-up can show the fingers around the paper edge while the opposing pad is hidden behind the sheet. The rolling and tray handoff observations use the neighboring full-stage view wherever the contact crop occludes a second object.',''])
out.write_text('\n'.join(lines),encoding='utf8');(BASE/'cross-cast'/'owner-phase-intervals.json').write_text(json.dumps(signed,indent=1),encoding='utf8');print(len(signed),'intervals',out)
