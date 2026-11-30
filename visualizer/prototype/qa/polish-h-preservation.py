"""Check Package H isolation against admission records and immutable release bytes."""
import argparse
from datetime import UTC, datetime
import hashlib
import json
from pathlib import Path
import re
import socket
import subprocess

BASE = "fb7ffdce9b70f725c30095f1104c3e2c07daec63"
FIRST_H = "c0a8b4c15de4ae045a6a22e9582397a16da33ec5"
FIRST_H_MANIFEST = "082a14a571021531e9a4431372e01e65e5730ff60b78fc27d387bc783487aeae"
PIXEL_H = "1ab0b9ca95767dbed7aa8f52d3c8acdf6108b1c9"
PIXEL_H_MANIFEST = "bf504b04caab421879c314b14579e882991083e0157061292d24f08f99458fe9"
CAMPAIGN = "agent-visualizer-polish-h"
STAGES = [CAMPAIGN, *(f"{CAMPAIGN}-h{i}" for i in range(1, 7))]
PREVIOUS = {
    "av20-a85f798/codex": ("a85f798ef000934022b64dcfaba782e4e99552e2", "db5599394352062ab07d655da50ea8441196189f1a50059a048c6a53b4e6957c"),
    "av20-a85f798/hermes": ("a85f798ef000934022b64dcfaba782e4e99552e2", "db5599394352062ab07d655da50ea8441196189f1a50059a048c6a53b4e6957c"),
    "package-f-ed7107d": ("ed7107de5d7f3f5db958f51934bb4f55f0b716b4", "ef83a920a80980f56bacad0c10bf066659be36af99c1936100656af9fb091ce7"),
    "package-f-f388f79": ("f388f7965dcf217788f050db7e75ed5bad653961", "a420cfdc12cebe52f5a05f104a642e75cefb5719a11c35550f387fcd626a809d"),
    "package-g-checkpoint-68e0aab": ("68e0aabf0a3d9e3c74cce26ccaa69d6778a697c2", "e5c9fc40b0256d9b5403779610722cbb4d7e126c942bfcbfd0000114dbb8e251"),
    "package-g-checkpoint-fba1743": ("fba1743572ec0474b24715e1e47d4daaf624acba", "a2f6b0039d6253d0bbac856d7deec3a77ad8b49ba1dde8dd0d61d7ac5dec8910"),
    "package-g-b12ea00": ("b12ea00f2a3fdb1818b907c01d720296ae5fb097", "34a64b200d87d9fc2e8c5011b6ba952ed4a136821990b96a768d00f6939947a3"),
}
PROTECTED_RUNTIME = ["visualizer/prototype/" + item for item in [
    "observations.js", "observation-feed.mjs", "observation-source.json",
    "receiving-arrivals.mjs", "receiving-couriers.mjs", "receiving-delivery.mjs",
    "receiving-equipment.mjs", "sandbox-control.mjs",
]] + ["tools/desk_view.py", "tools/make_viewer_bundle.py", "visualizer/release-files.txt"]


def git(repo, *args, input=None):
    return subprocess.check_output(["git", "--no-replace-objects", "-C", str(repo), *args], input=input)


def git_blobs(repo, pin, names):
    queries = "".join(f"{pin}:{name}\n" for name in names).encode("utf-8")
    response = git(repo, "cat-file", "--batch", input=queries)
    blobs = {}
    position = 0
    for name in names:
        heading_end = response.index(b"\n", position)
        heading = response[position:heading_end].split()
        assert len(heading) == 3 and heading[1] == b"blob", (name, heading)
        start = heading_end + 1
        stop = start + int(heading[2])
        assert response[stop:stop + 1] == b"\n", name
        blobs[name] = response[start:stop]
        position = stop + 1
    assert position == len(response)
    return blobs


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, indent=2) + "\n").encode("utf-8")


def block(text, label):
    value = re.search(r"```" + label + r"\s*\n(.*?)\n```", text, flags=re.S)
    if not value:
        raise ValueError("Missing native block " + label)
    return json.loads(value.group(1))


def checkout_text(data):
    return data.decode("utf-8-sig").replace("\r\n", "\n")


def native_check(repo, prior_path):
    admission_bytes = prior_path.read_bytes()
    admission = json.loads(admission_bytes)
    before = block(checkout_text(git(repo, "show", BASE + ":docs/WORK_ITEMS.md")), "tokenslang-board")
    after = block((repo / "docs/WORK_ITEMS.md").read_text(encoding="utf-8-sig"), "tokenslang-board")
    assert admission["head"] == BASE
    assert len(admission["items"]) == 45
    assert before["items"] == admission["items"]
    original_ids = {item["id"] for item in admission["items"]}
    ids = [item["id"] for item in after["items"]]
    assert len(ids) == len(set(ids)), "Duplicate work records"
    kept = [item for item in after["items"] if item["id"] in original_ids]
    assert kept == admission["items"], "Prior native records or their relative ordering changed"
    assert [key for key in ids if key in STAGES] == STAGES
    unrelated = [key for key in ids if key not in original_ids and key not in STAGES]
    builders = [item for item in kept if item["id"].startswith("agentware-contest-")]
    assert builders
    previous_task = block(checkout_text(git(repo, "show", BASE + ":WORK.md")), "tokenslang-work")
    selected_task = block((repo / "WORK.md").read_text(encoding="utf-8-sig"), "tokenslang-work")
    assert previous_task == selected_task, "Selected Builder task changed"
    previous_order = json.loads(git(repo, "show", BASE + ":eutonos.work.json"))
    current_order = json.loads((repo / "eutonos.work.json").read_bytes())
    preserved = dict(current_order)
    previous_lane_members = set(previous_order["current"] + previous_order["next"])
    for lane in ("current", "next"):
        preserved[lane] = [item for item in current_order[lane] if item in previous_lane_members]
    assert preserved == previous_order, "Prior ordering or lane membership changed"
    return {
        "baselineAdmissionSha256": sha(admission_bytes), "records": len(kept), "oldRecordsExact": True,
        "packageHItemIds": STAGES, "otherSubsequentItemIds": unrelated, "priorRecordsDigest": sha(canonical(kept)),
        "builderIds": [item["id"] for item in builders], "builderDigest": sha(canonical(builders)),
        "selectedTaskBlockDigest": sha(canonical(selected_task)), "selectedBuilderExact": True,
        "previousOrder": previous_order, "currentOrder": current_order, "priorWorkOrderExact": True,
    }


def protected_check(repo, candidate):
    ram = git(repo, "ls-tree", "-r", "--name-only", BASE, "--", "RAM").decode().splitlines()
    art = git(repo, "ls-tree", "-r", "--name-only", BASE, "--", "visualizer/assets").decode().splitlines()
    files = {}
    names = PROTECTED_RUNTIME + ram + art
    baseline_blobs, frozen_blobs = [git_blobs(repo, pin, names) for pin in (BASE, candidate)]
    for name in names:
        canonical_bytes = baseline_blobs[name]
        working = (repo / name).read_bytes()
        assert frozen_blobs[name] == canonical_bytes, name
        compare = Path(name).suffix in {".json", ".js", ".mjs", ".md", ".txt", ".py"}
        actual = working.replace(b"\r\n", b"\n") if compare else working
        expected = canonical_bytes.replace(b"\r\n", b"\n") if compare else canonical_bytes
        assert actual == expected, name
        files[name] = {"gitSha256": sha(canonical_bytes), "checkoutSha256": sha(working)}
    history = git(repo, "ls-tree", "-r", "--name-only", BASE, "--",
                  "visualizer/prototype/evidence", "visualizer/prototype/work-notes").decode().splitlines()
    history = [name for name in history if Path(name).name.startswith("polish-") or "/evidence/polish-" in name]
    changed = git(repo, "diff", "--name-only", BASE, "--", *sorted({
        "/".join(name.split("/")[:4]) if "/evidence/polish-" in name else name for name in history
    })).decode().splitlines()
    assert not changed, changed
    return {"priorRam": len(ram), "priorArt": len(art), "protectedRuntimeAndAdapters": PROTECTED_RUNTIME,
            "historicalPackagePaths": len(history), "changedHistory": changed, "files": files}


def verify_release(repo, release, pin, expected_hash):
    raw = (release / "viewer-release.json").read_bytes()
    manifest = json.loads(raw)
    assert sha(raw) == expected_hash, release
    assert manifest["sourceCommit"] == manifest["exporterSourceCommit"] == pin
    fields = {key: value for key, value in manifest.items() if key != "manifestFieldsSha256"}
    assert sha(canonical(fields)) == manifest["manifestFieldsSha256"]
    allowlist_bytes = git(repo, "show", pin + ":visualizer/release-files.txt")
    allowlist = set(allowlist_bytes.decode().splitlines())
    assert set(manifest["files"]) == allowlist and sha(allowlist_bytes) == manifest["releaseListSha256"]
    entries = list(release.rglob("*"))
    assert not any(item.is_symlink() or item.is_junction() for item in [release, *entries])
    found = {item.relative_to(release).as_posix() for item in entries if item.is_file()}
    assert found == allowlist | {"viewer-release.json"}
    directories = {parent.as_posix() for name in allowlist for parent in Path(name).parents if parent != Path(".")}
    assert {item.relative_to(release).as_posix() for item in entries if item.is_dir()} == directories
    inventory = {}
    names = sorted(allowlist)
    original = git_blobs(repo, pin, ["visualizer/" + name for name in names])
    for name in names:
        data = (release / name).read_bytes()
        meta = manifest["files"][name]
        blob = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\x00" + data).hexdigest()
        assert data == original["visualizer/" + name], (release, name)
        assert sha(data) == meta["sha256"] and len(data) == meta["bytes"] and blob == meta["gitBlob"], name
        inventory[name] = meta
    assert json.loads((release / manifest["entryOwnedConfig"]).read_bytes()) == {"enabled": False}
    return {"path": str(release), "pin": pin, "manifestSha256": sha(raw), "disabledSource": True,
            "payloads": len(inventory), "bytes": sum(item["bytes"] for item in inventory.values()),
            "payloadInventoryDigest": sha(canonical(inventory))}


def listener_check(releases, expect_h, candidate):
    roots = {58021: "package-f-ed7107d", 58022: "package-f-f388f79", 58023: "package-g-b12ea00"}
    if expect_h:
        roots[58024] = f"package-h-{candidate[:7]}"
    stats = subprocess.check_output(["netstat", "-ano", "-p", "tcp"], text=True)
    rows = re.findall(r"TCP\s+(\S+):(5802[1-4])\s+\S+\s+LISTENING\s+(\d+)", stats)
    assert {int(port) for _, port, _ in rows} == set(roots), rows
    found = []
    for address, port, pid in rows:
        port = int(port)
        assert address == "127.0.0.1", (address, port)
        script = f'(Get-CimInstance Win32_Process -Filter "ProcessId={int(pid)}").CommandLine'
        command = subprocess.check_output(["powershell.exe", "-NoProfile", "-Command", script], text=True).strip()
        expected = releases / roots[port]
        assert str(expected).casefold() in command.casefold() and "--directory" in command, (port, expected)
        found.append({"port": port, "pid": int(pid), "address": address, "servingRoot": str(expected)})
    return {"listeners": sorted(found, key=lambda row: row["port"]), "hPortInUse": expect_h}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--release-root", type=Path, required=True)
    parser.add_argument("--admission", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--expect-h-preview", action="store_true")
    parser.add_argument("--candidate", default=FIRST_H)
    parser.add_argument("--eye-review", type=Path, help="Optional independent eye render receipt to re-pin")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[3]
    assert not args.out.exists(), "Choose a new readback receipt"
    releases = args.release_root.resolve()
    candidate = args.candidate
    assert re.fullmatch("[0-9a-f]{40}", candidate)
    assert git(root, "rev-parse", candidate + "^{commit}").decode().strip() == candidate
    preserved_releases = dict(PREVIOUS)
    if candidate != FIRST_H:
        preserved_releases["package-h-c0a8b4c"] = (FIRST_H, FIRST_H_MANIFEST)
    if candidate not in (FIRST_H, PIXEL_H):
        preserved_releases["package-h-1ab0b9c"] = (PIXEL_H, PIXEL_H_MANIFEST)
    eye = None
    if args.eye_review:
        review = args.eye_review.read_bytes()
        recorded = json.loads(review)["candidateRuntimePayloads"]
        actual = {name: sha(blob) for name, blob in git_blobs(root, candidate, list(recorded)).items()}
        assert actual == recorded, "Frozen Pixel payload differs from independently reviewed bytes"
        eye = {"reviewSha256": sha(review), "matchingFrozenFiles": actual}
    report = {
        "passed": True, "host": socket.gethostname(), "observedUtc": datetime.now(UTC).isoformat(),
        "baseline": BASE, "candidate": candidate, "worktreeHead": git(root, "rev-parse", "HEAD").decode().strip(),
        "branch": git(root, "branch", "--show-current").decode().strip(), "driverSha256": sha(Path(__file__).read_bytes()),
        "native": native_check(root, args.admission), "protected": protected_check(root, candidate),
        "standalones": [verify_release(root, releases / name, *values) for name, values in preserved_releases.items()],
        "pixelEyeReview": eye, **listener_check(releases, args.expect_h_preview, candidate),
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_bytes(canonical(report))
    print(json.dumps({"passed": True, "native": report["native"]["records"], "ram": report["protected"]["priorRam"],
                      "art": report["protected"]["priorArt"], "releases": len(report["standalones"]),
                      "payloads": sum(row["payloads"] for row in report["standalones"]), "hPortInUse": report["hPortInUse"]}))


if __name__ == "__main__":
    main()
