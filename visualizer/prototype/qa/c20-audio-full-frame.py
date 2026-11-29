"""Join native cue clock times to every decoded 25 fps video frame with a valid compositor stamp."""
import argparse
from bisect import bisect_left
from collections import Counter
import hashlib
import json
from pathlib import Path
from statistics import median


def read(path):
    return json.loads(path.read_bytes())


def stats(values):
    ordered=sorted(values)
    return {"median":round(median(ordered),3), "p95":ordered[int((len(ordered)-1)*.95)],"max":max(ordered)}


def reconcile(case):
    receipt=read(case/"receipt.json")
    frame_map=read(case/"video-frame-map.json")
    assert frame_map["columns"]==["videoFrame","actualVideoPTS_ms","paintedStateID"]
    assert frame_map["videoSHA256"]==receipt["recordingSHA256"]
    raw=(case/"states.ndjson").read_bytes()
    assert hashlib.sha256(raw).hexdigest()==receipt["telemetrySHA256"]
    states=[json.loads(row) for row in raw.splitlines()]
    samples=frame_map["frames"]
    assert all(a[0]<b[0] and a[1]<b[1] and a[2]<=b[2] for a,b in zip(samples,samples[1:]))
    # Collapse repeated stamped frames only for the clock join. Preserve their presentation extent.
    spans=[]
    for index,pts,state_id in samples:
        if spans and spans[-1]["stateID"]==state_id:
            spans[-1]["lastPtsMs"]=pts
            continue
        spans.append({"frame":index,"firstPtsMs":pts,"lastPtsMs":pts,"stateID":state_id,"stateMs":states[state_id]["ms"]})
    times=[s["stateMs"] for s in spans]
    events=[]
    for row in receipt["result"]["cues"]:
        if row["disposition"]!="played":continue
        cue=row["visualMs"]
        pos=bisect_left(times,cue)
        previous=spans[pos-1] if pos else None
        following=spans[pos] if pos<len(spans) else None
        near=min([s for s in [previous,following] if s],key=lambda s:abs(s["stateMs"]-cue))
        events.append({"name":row["name"],"id":row["id"],"epoch":row["epoch"],
            "visualMs":cue,"scheduledMs":row["scheduledMs"],"scheduleMinusVisualMs":round(row["scheduledMs"]-cue,3),
            "nearestDecodedErrorMs":round(abs(near["stateMs"]-cue),3),"nearest":near,
            "firstAtOrAfterDeltaMs":None if following is None else round(following["stateMs"]-cue,3),
            "previous":previous,"following":following})
    return {"source":receipt["source"],"videoSHA256":frame_map["videoSHA256"],
        "mappedFrames":len(samples),"unmappedFrames":frame_map["unmappedVideoFrames"],
        "uniqueVisibleStates":len(spans),"events":events}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",type=Path)
    p.add_argument("out",type=Path)
    p.add_argument("--expected",type=int,default=16)
    args=p.parse_args()
    cases={c.name:reconcile(c) for c in sorted(args.source.iterdir()) if (c/"video-frame-map.json").is_file()}
    assert len(cases)==args.expected
    all_rows=[{**r,"case":name} for name,c in cases.items() for r in c["events"]]
    after=[r["firstAtOrAfterDeltaMs"] for r in all_rows if r["firstAtOrAfterDeltaMs"] is not None]
    violations=[r for r in all_rows if r["nearestDecodedErrorMs"]>80 or r["firstAtOrAfterDeltaMs"] is None or r["firstAtOrAfterDeltaMs"]>80]
    summary={"cases":len(cases),"sourceCaseCounts":dict(Counter(c["source"] for c in cases.values())),
        "mappedVideoFrames":sum(c["mappedFrames"] for c in cases.values()),"unmappedVideoFrames":sum(c["unmappedFrames"] for c in cases.values()),
        "playedCues":len(all_rows),"scheduleDeltaMs":stats([r["scheduleMinusVisualMs"] for r in all_rows]),
        "nearestPaintedStateErrorMs":stats([r["nearestDecodedErrorMs"] for r in all_rows]),
        "firstAtOrAfterPaintedStateDeltaMs":stats(after),
        "nearestOutside80ms":sum(r["nearestDecodedErrorMs"]>80 for r in all_rows),
        "firstAtOrAfterOutside80msOrUnmapped":sum(r["firstAtOrAfterDeltaMs"] is None or r["firstAtOrAfterDeltaMs"]>80 for r in all_rows),
        "uncertainOrOutside":violations,
        "method":"Every valid 25 fps video frame carries a painted state ID, resolved to the original browser performance clock. A frame spans 40 ms. Repeated frames preserve a previous state; omitted states widen the measured bracket. Nearest and first-at-or-after association are separate comparisons. These do not establish per-cue acoustic onset or speaker/display hardware delay."}
    args.out.mkdir(parents=True,exist_ok=False)
    (args.out/"summary.json").write_text(json.dumps(summary,indent=2)+"\n",encoding="utf8")
    (args.out/"cases.json").write_text(json.dumps(cases,separators=(",",":"))+"\n",encoding="utf8")
    print(json.dumps({k:v for k,v in summary.items() if k!="uncertainOrOutside"},indent=2))
