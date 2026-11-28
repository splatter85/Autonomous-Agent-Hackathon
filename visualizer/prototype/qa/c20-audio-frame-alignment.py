"""Align recorded production cue receipts to observed rAF states and decoded compositor stamps."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def extremes(rows, key):
    values = sorted(abs(r[key]) for r in rows)
    return {"medianMs": values[len(values) // 2], "p95Ms": values[int((len(values)-1)*0.95)], "maxMs": values[-1]}


def audit(case, decoded, source):
    receipt = read(case / "receipt.json")
    assert receipt["source"] == source
    states = [json.loads(line) for line in (case / "states.ndjson").read_bytes().splitlines()]
    times = {s["id"]: s["ms"] for s in states}
    stamps = read(decoded / "frames.json")
    media = read(decoded / "media.json")
    assert not media["invalidOrReversedAfterFirst"]
    assert digest(case / "states.ndjson") == receipt["telemetrySHA256"]
    played, suppressed = [], []
    for cue in receipt["result"]["cues"]:
        if cue["disposition"] != "played":
            suppressed.append({"name":cue["name"], "id":cue["id"], "disposition":cue["disposition"]})
            continue
        visual = cue["visualMs"]
        near = min(states, key=lambda row: abs(row["ms"] - visual))
        stamp = min(stamps, key=lambda row: abs(times[row["stateID"]] - visual))
        played.append({"name":cue["name"], "epoch":cue["epoch"], "id":cue["id"], "visualMs":visual,
            "audioTime":cue["audioTime"], "scheduleMinusVisualMs":round(cue["scheduledMs"] - visual, 3),
            "nearestRAFState":near["id"], "phase":near["phase"], "rafMinusVisualMs":round(near["ms"]-visual, 3),
            "nearestDecodedState":stamp["stateID"], "decodedMinusVisualMs":round(times[stamp["stateID"]]-visual, 3),
            "videoSeconds":stamp["videoSeconds"], "sheet":stamp["sheet"], "tile":stamp["tile"]})
    keys = [(r["epoch"], r["name"], r["id"]) for r in played]
    return {"source":source, "videoSha256":receipt["recordingSHA256"], "stateSha256":receipt["telemetrySHA256"],
        "framesIndexSha256":digest(decoded/"frames.json"), "events":played, "suppressed":suppressed,
        "played":dict(Counter(c["name"] for c in played)), "repeatedPlayedOccurrences":len(keys)-len(set(keys))}


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--visual",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--source",required=True)
    p.add_argument("--expected-cases",type=int,default=16)
    args=p.parse_args()
    cases = {case.name:audit(case,args.visual/"decoded"/case.name,args.source)
        for case in sorted((args.visual/"extended-matrix").iterdir()) if (case/"states.ndjson").is_file() and (args.visual/"decoded"/case.name/"media.json").is_file()}
    assert len(cases)==args.expected_cases
    events = [event for case in cases.values() for event in case["events"]]
    summary = {"source":args.source,"nativeCases":len(cases),"playedEvents":len(events),
        "cueCounts":dict(Counter(e["name"] for e in events)),
        "suppressedCounts":dict(Counter((e["name"]+" / "+e["disposition"]) for case in cases.values() for e in case["suppressed"])),
        "duplicatePlayedIds":sum(c["repeatedPlayedOccurrences"] for c in cases.values()),
        "requestedVisualToScheduled":extremes(events,"scheduleMinusVisualMs"),
        "nearestRenderedStateToRequestedVisual":extremes(events,"rafMinusVisualMs"),
        "nearestDecodedSampleToRequestedVisual":extremes(events,"decodedMinusVisualMs"),
        "sampling":"Nearest decoded compositor state is sampled at 80 or 160 ms. Timing measures clock registration and sampled visual proximity. Physical acoustic latency and human judgment are outside this measurement."}
    args.out.mkdir(parents=True,exist_ok=False)
    (args.out/"cases.json").write_text(json.dumps(cases,separators=(",",":"))+"\n",encoding="utf8")
    (args.out/"summary.json").write_text(json.dumps(summary,indent=2)+"\n",encoding="utf8")
    print(json.dumps(summary,indent=2))
