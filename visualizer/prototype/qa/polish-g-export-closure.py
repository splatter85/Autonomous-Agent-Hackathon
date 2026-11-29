"""Verify a canonical G export against its immutable Git payload and static resource links."""
import argparse
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import posixpath
import re
import socket
import subprocess
from urllib.parse import urlsplit


def sha(data):
    return hashlib.sha256(data).hexdigest()


def git(repo, *args):
    return subprocess.check_output(["git", "--no-replace-objects", "-C", str(repo), *args])


class PageLinks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.resources = []
        self.inline_module = False

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == "script":
            self.inline_module = values.get("type") == "module" and "src" not in values
        if tag == "link" and values.get("rel") in ("stylesheet", "modulepreload"):
            self.resources.append(values["href"])
        elif tag in ("script", "iframe", "img", "source") and "src" in values:
            self.resources.append(values["src"])

    def handle_data(self, text):
        if self.inline_module:
            self.resources.extend(links("inline.mjs", text))

    def handle_endtag(self, tag):
        if tag == "script":
            self.inline_module = False


def links(name, text):
    if name.endswith(".html"):
        page = PageLinks()
        page.feed(text)
        return page.resources
    if name.endswith((".js", ".mjs")):
        return re.findall(r"""(?:\bfrom\s*|\bimport\s*\(\s*|\bimport\s*)['"](\.{1,2}/[^'"]+)['"]""", text)
    if name.endswith(".css"):
        return [item.strip(" \t'\"") for item in re.findall(r"url\(([^)]+)\)", text)]
    return []


def verify(repo, directory, pin):
    assert re.fullmatch("[0-9a-f]{40}", pin)
    raw = (directory / "viewer-release.json").read_bytes()
    manifest = json.loads(raw)
    assert manifest["profile"] == "agent-visualizer.static-release.v1"
    assert manifest["sourceCommit"] == manifest["exporterSourceCommit"] == pin
    without_digest = {k: v for k, v in manifest.items() if k != "manifestFieldsSha256"}
    def canonical(obj):
        return (json.dumps(obj, sort_keys=True, indent=2) + "\n").encode()
    assert raw == canonical(manifest)
    assert manifest["manifestFieldsSha256"] == sha(canonical(without_digest))
    tree = {}
    for row in git(repo, "ls-tree", "-r", "-z", pin + ":visualizer").split(b"\0"):
        if row:
            meta, name = row.split(b"\t", 1)
            tree[name.decode()] = tuple(meta.decode().split())
    list_bytes = git(repo, "cat-file", "blob", pin + ":visualizer/release-files.txt")
    expected = list_bytes.decode().splitlines()
    assert len(expected) == len(set(expected)) == len({n.casefold() for n in expected})
    assert manifest["releaseListSha256"] == sha(list_bytes)
    assert set(expected) == set(manifest["files"])
    tool_blob = tree["export_viewer.py"][2]
    tool_bytes = git(repo, "cat-file", "blob", tool_blob)
    assert manifest["exporterCheckoutForm"] == "git"
    assert manifest["exporterGitBlob"] == tool_blob and manifest["exporterSha256"] == sha(tool_bytes)
    nodes = list(directory.rglob("*"))
    assert not any(n.is_symlink() or n.is_junction() for n in [directory, *nodes])
    assert {p.relative_to(directory).as_posix() for p in nodes if p.is_file()} == set(expected) | {"viewer-release.json"}
    expected_dirs = {str(p) for name in expected for p in Path(name).parents if str(p) != "."}
    assert {str(p.relative_to(directory)) for p in nodes if p.is_dir()} == expected_dirs
    total = 0
    edges = set()
    graph = {}
    for name in expected:
        mode, kind, oid = tree[name]
        assert kind == "blob" and mode in ("100644", "100755"), name
        data = (directory / name).read_bytes()
        meta = manifest["files"][name]
        git_digest = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
        assert len(data) == meta["bytes"] and sha(data) == meta["sha256"], name
        assert git_digest == oid == meta["gitBlob"], name
        total += len(data)
        if name.endswith((".js", ".mjs", ".html", ".css")):
            for url in links(name, data.decode("utf-8-sig")):
                target = urlsplit(url)
                if not target.path or target.scheme == "data":
                    continue
                assert not target.scheme and not target.netloc, (name, url)
                resolved = posixpath.normpath(posixpath.join(posixpath.dirname(name), target.path))
                assert resolved in manifest["files"], (name, url, resolved)
                edges.add((name, resolved))
                graph.setdefault(name, set()).add(resolved)
    assert json.loads((directory / manifest["entryOwnedConfig"]).read_bytes()) == {"enabled": False}
    entries = ["prototype/index.html", "prototype/test-studio.html", "prototype/music-setup.html"]
    closure = {}
    for entry in entries:
        found, todo = set(), [entry]
        while todo:
            item = todo.pop()
            if item in found:
                continue
            found.add(item)
            todo.extend(graph.get(item, []))
        closure[entry] = sorted(found)
    for name in ["office-stories.mjs", "office-boss.mjs", "country-wardrobe.mjs", "cowboy-hats.mjs", "worker-attachments.mjs", "music-tags.mjs"]:
        assert "prototype/" + name in closure[entries[0]], name
    assert "prototype/test-studio-inspector.mjs" in closure[entries[1]]
    return dict(passed=True, host=socket.gethostname(), sourceCommit=pin, export=str(directory),
                files=len(expected), canonicalBytes=total, sha256Files=len(expected), pinnedGitBlobs=len(expected),
                sourceTemplate={"enabled": False}, manifestSha256=sha(raw), manifestFieldsSha256=manifest["manifestFieldsSha256"],
                releaseListSha256=sha(list_bytes), exporterBlob=tool_blob, staticEdges=len(edges), entryStaticClosure=closure)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("repo", type=Path)
    parser.add_argument("release", type=Path)
    parser.add_argument("pin")
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    result = verify(args.repo.resolve(), args.release.resolve(), args.pin)
    args.out.mkdir(parents=True, exist_ok=False)
    result["driverSha256"] = sha(Path(__file__).read_bytes())
    (args.out / "receipt.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({key: result[key] for key in ("passed", "files", "canonicalBytes", "staticEdges", "manifestSha256")}))
