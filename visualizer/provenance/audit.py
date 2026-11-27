"""Read two committed Visualizer trees and write a new audit directory (Python 3.12+)."""
import argparse
import csv
import hashlib
import json
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

SOURCE_REV = "0465bdd5288a08b89a5e2852b8a9f0c9af7f1984"
IMPORT_REV = "e740ee8a1ba0e577af830e73bcc606448b140695"
APL = "docs/contests/AGENTWARE-2026/Agent Visualizer/"
DEST = "visualizer/"
MEDIA = {".png", ".jpeg", ".jpg", ".webp", ".mp4"}
CODE = {".js", ".mjs", ".css", ".html", ".py"}
C2PA_CREATED = re.compile(rb"c2pa\.createddwhen\xc0x.([0-9T:.Z+-]{20,35})")


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args])


def tree(repo, rev, prefix):
    result = {}
    for entry in git(repo, "ls-tree", "-rz", rev, "--", prefix.rstrip("/")).split(b"\0"):
        if entry:
            desc, path = entry.decode("utf-8").split("\t", 1)
            result[path.removeprefix(prefix)] = desc.split()[2]
    return result


def iso_ns(value):
    seconds, nanoseconds = divmod(value, 1_000_000_000)
    return datetime.fromtimestamp(seconds, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S") + f".{nanoseconds:09d}Z"


def native(path):
    if not path.is_file():
        return "", "", ""
    stat = path.stat()
    birth = getattr(stat, "st_birthtime_ns", None)
    return (iso_ns(birth) if birth is not None else "",
            iso_ns(stat.st_mtime_ns), hashlib.sha256(path.read_bytes()).hexdigest())


def history(repo, revision, path):
    lines = git(repo, "log", "--follow", "--diff-filter=A", "--format=%H|%aI|%cI",
                revision, "--", path).decode().splitlines()
    if len(lines) != 1:
        raise ValueError(f"Expected one introduction for {path}, found {lines}")
    latest = git(repo, "log", "-1", "--format=%H|%aI|%cI", revision, "--", path).decode().strip()
    return [*lines[0].split("|"), *latest.split("|")]


def created_action(data):
    """Read an embedded created-action claim from PNG caBX without authenticating its signature."""
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        return ""
    offset = 8
    while offset + 12 <= len(data):
        size = int.from_bytes(data[offset:offset + 4], "big")
        if data[offset + 4:offset + 8] == b"caBX":
            match = C2PA_CREATED.search(data[offset + 8:offset + 8 + size])
            if match:
                return match[1].decode()
        offset += size + 12
    return ""


def category(path):
    if Path(path).suffix in CODE:
        return "code"
    if path in {".gitattributes", "prototype/package.json"}:
        return "configuration"
    if Path(path).suffix not in MEDIA:
        return "data / prose"
    if path.startswith("references/"):
        return "supplied reference"
    if path.startswith("concepts/"):
        return "generated design concept"
    if path.startswith("assets/recovered-"):
        return "byte-exact recovered upload"
    if path.startswith("assets/generated-"):
        return "documented ImageGen output"
    if path.startswith("prototype/evidence/"):
        return "review evidence"
    if path.endswith("study-generated.png"):
        return "generated study wall"
    return "registered derivative or rig proof"


def audit(args):
    args.candidate = git(args.destination, "rev-parse", "--verify", args.candidate + "^{commit}").decode().strip()
    source = tree(args.source, SOURCE_REV, APL)
    candidate = tree(args.destination, args.candidate, DEST)
    def from_source(path):
        return git(args.source, "cat-file", "blob", source[path])
    manifest = json.loads(git(args.destination, "show", IMPORT_REV + ":" + DEST + "TRANSFER_MANIFEST_20261127.json"))
    transferred = {row["path"]: row for row in manifest["files"]}
    if set(transferred) != set(source):
        raise ValueError("Transfer path set differs from the APL component")
    generated = json.loads(from_source("assets/generated-20261127/GENERATION_RECORDS_20261127.json"))
    input_paths = {row["repository_path"].removeprefix(APL): ", ".join(p.removeprefix(APL) for p in row.get("input_repository_paths", []))
                   for row in generated["records"]}
    # Sources for registered derivatives are specified by the cast builder and registration JSON.
    cast = json.loads(from_source("prototype/cast-registration.json"))
    for name, character in cast["characters"].items():
        for form in ("parts", "portrait"):
            input_paths[f"assets/continuation-20261127/cast-and-room/{name}-{form}.png"] = character["source"]
    input_paths["assets/continuation-20261127/cast-and-room/study-registered.png"] = (
        cast["room"]["source"] + ", assets/continuation-20261127/cast-and-room/study-generated.png")
    def observe(path):
        kind = category(path)
        row = {"path": path, "kind": kind, "transfer_creation_utc": transferred.get(path, {}).get("destination_creation_utc", "")}
        for label, repo, prefix, rev, files in (
                ("source", args.source, APL, SOURCE_REV, source),
                ("candidate", args.destination, DEST, args.candidate, candidate)):
            if path not in files:
                continue
            data = git(repo, "cat-file", "blob", files[path])
            row[label + "_blob"] = files[path]
            row[label + "_sha256"] = hashlib.sha256(data).hexdigest()
            if label == "source" and row[label + "_sha256"] != transferred[path]["sha256"]:
                raise ValueError(f"Source digest differs from transfer manifest for {path}")
            created, written, native_hash = native(repo / prefix / path)
            row.update({label + "_native_created_utc": created, label + "_native_written_utc": written,
                        label + "_native_sha256": native_hash})
            if kind != "data / prose":
                keys = ["first_commit", "first_author", "first_committer", "last_commit", "last_author", "last_committer"]
                row.update({label + "_" + key: value for key, value in zip(keys, history(repo, rev, prefix + path))})
            if Path(path).suffix in MEDIA:
                row[label + "_embedded_created_claim_utc"] = created_action(data)
        row["documented_inputs"] = input_paths.get(path, "")
        return row
    with ThreadPoolExecutor(max_workers=3) as pool:
        rows = list(pool.map(observe, sorted(set(source) | set(candidate))))
    args.output.mkdir(parents=True, exist_ok=False)
    fields = list(dict.fromkeys(k for row in rows for k in row))
    for name, subset in (("all-paths.csv", rows), ("code-and-config.csv", [r for r in rows if r["kind"] in ("code", "configuration")]),
                         ("art-and-evidence.csv", [r for r in rows if Path(r["path"]).suffix in MEDIA])):
        with (args.output / name).open("w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fields, lineterminator="\n")
            writer.writeheader()
            writer.writerows(subset)
    print(json.dumps({"source_commit": SOURCE_REV, "candidate_commit": git(args.destination, "rev-parse", args.candidate).decode().strip(),
                      "observed_end_utc": datetime.now(timezone.utc).isoformat(), "source_paths": len(source),
                      "candidate_paths": len(candidate), "report": str(args.output)}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True, help="Native APL checkout")
    parser.add_argument("--destination", type=Path, required=True, help="Native Hackathon checkout")
    parser.add_argument("--candidate", default=IMPORT_REV, help="Immutable candidate SHA")
    parser.add_argument("--output", type=Path, required=True, help="New output directory, preferably outside both checkouts")
    audit(parser.parse_args())
