"""Run existing qualification tools sequentially and preserve every exit receipt."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

parser = argparse.ArgumentParser()
parser.add_argument("output", type=Path)
parser.add_argument("--group", choices=["regression", "visual", "native", "performance"], required=True)
args = parser.parse_args()
prototype = Path(__file__).resolve().parents[1]
output = args.output.resolve()
output.mkdir(parents=True, exist_ok=True)
os.chdir(prototype)

def pin():
    files = sorted(p for p in prototype.iterdir() if p.is_file() and p.suffix in [".js", ".mjs", ".html", ".css", ".json"])
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in files}

def harness_pin():
    files = sorted(p for p in (prototype/"qa").rglob("*") if p.is_file() and p.suffix in [".js", ".mjs", ".py", ".html"])
    return {str(p.relative_to(prototype)): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}

groups = {
    "regression": [
        ("unit", ["npm", "test"]),
        ("a-desk", ["node", "qa/polish-a-desk.mjs", str(output/"a-desk")]),
        ("a-work", ["node", "qa/polish-a-work-browser.mjs", str(output/"a-work")]),
        ("owner-feedback", ["node", "qa/owner-feedback-browser.mjs", str(output/"owner-feedback")]),
        ("b-colleague", ["node", "qa/polish-b-colleague.mjs", str(output/"b-colleague")]),
        ("b-vehicles", ["node", "qa/polish-b-vehicles.mjs", str(output/"b-vehicles")]),
        ("vehicle-disposal", ["node", "qa/vehicle-disposal.mjs", str(output/"vehicle-disposal")]),
        ("ceiling", ["node", "qa/desk-pop-ceiling.mjs", str(output/"ceiling")]),
        ("c-browser", ["node", "qa/polish-c-browser.mjs", str(output/"c-browser")]),
    ],
    "visual": [
        ("full-cast", ["node", "qa/visual-audit.mjs", str(output/"full-cast"), "--step=32", "--strict-depth"]),
        ("contact-sheets", ["python3", "qa/visual-audit-sheets.py", str(output/"full-cast")]),
        ("gallery", ["python3", "qa/visual-audit-review.py", str(output/"full-cast")]),
        ("recurring", ["node", "qa/visual-audit.mjs", str(output/"recurring"), "--recurring", "--strict-depth"]),
        ("recurring-sheets", ["python3", "qa/visual-audit-sheets.py", str(output/"recurring")]),
        ("recurring-gallery", ["python3", "qa/visual-audit-review.py", str(output/"recurring")]),
    ],
    "native": [
        ("b-native", ["node", "qa/polish-b-native.mjs", str(output/"b-native")]),
        ("ceiling-native", ["node", "qa/desk-pop-native.mjs", str(output/"ceiling-native")]),
        ("c-native", ["node", "qa/polish-c-native.mjs", str(output/"c-native")]),
        ("paper-native", ["node", "qa/polish-c-native.mjs", str(output/"paper-native"), "--paper"]),
    ],
    "performance": [
        ("c-performance", ["node", "qa/polish-c-performance.mjs", str(output/"performance")]),
    ],
}
receipt = {"completed": False, "group": args.group,
           "sourceCommit": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
           "gitStatus": subprocess.check_output(["git", "status", "--short"], text=True),
           "sourceBefore": pin(), "harnessBefore": harness_pin(), "commands": [], "startedAt": time.time()}
target = output/(args.group+"-run.json")
if target.exists():
    raise SystemExit("Refusing to overwrite a retained run: "+str(target))
try:
    for name, command in groups[args.group]:
        log = output/(name+".log")
        if log.exists():
            raise RuntimeError("Refusing to overwrite retained log: "+str(log))
        started = time.time()
        print("Starting", name, flush=True)
        with log.open("w") as stream:
            result = subprocess.run(command, stdout=stream, stderr=subprocess.STDOUT, check=False)
        receipt["commands"].append({"name": name, "argv": command, "exitCode": result.returncode,
                                    "elapsedSeconds": time.time()-started, "log": str(log)})
        target.write_text(json.dumps(receipt, indent=2)+"\n")
        if result.returncode:
            raise RuntimeError(name+" exited "+str(result.returncode))
    receipt["sourceAfter"] = pin()
    receipt["harnessAfter"] = harness_pin()
    if receipt["sourceAfter"] != receipt["sourceBefore"]:
        raise RuntimeError("Runtime/test source changed during qualification")
    if receipt["harnessAfter"] != receipt["harnessBefore"]:
        raise RuntimeError("Qualification harness changed during execution")
    receipt["completed"] = True
except BaseException as error:
    receipt["failure"] = str(error)
    raise
finally:
    receipt["finishedAt"] = time.time()
    target.write_text(json.dumps(receipt, indent=2)+"\n")
