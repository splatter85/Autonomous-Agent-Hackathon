"""One immutable, data-only model plan per isolated Codex judge desk."""
from __future__ import annotations
import json
import os
from pathlib import Path
import re
import tempfile

ROLES = ("worker", "director", "continuity", "intake")
SCHEMA = "agent-desk.codex-models.v1"
COORD = ".agentware/judge-sample"
FILE = "guided-models.json"


def validate(choices, catalog=None):
    if not isinstance(choices, dict) or set(choices) != set(ROLES):
        raise ValueError("Select Worker, Director, Continuity and Intake before continuing.")
    result = {}
    for role in ROLES:
        spec = choices[role]
        if not isinstance(spec, dict) or set(spec) != {"provider", "model", "reasoning"} or spec["provider"] != "openai":
            raise ValueError(f"Invalid native Codex provider/model/thinking choices for {role}.")
        model, effort = spec["model"], spec["reasoning"]
        if not isinstance(model, str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._:/+-]{0,159}", model):
            raise ValueError(f"Select a valid native model ID for {role}.")
        if not isinstance(effort, str) or not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,24}", effort):
            raise ValueError(f"Select a valid thinking level for {role}.")
        if catalog is not None and effort not in catalog.get(model, ()):
            raise ValueError(f"{role}: {model} / {effort} is not available in the signed-in Codex model list. Refresh and choose a listed pair.")
        result[role] = {"model": model, "effort": effort}
    return result


def ordinary(path):
    path = Path(path).absolute()
    if path.resolve() != path:
        raise ValueError("Use a normal local folder, not a link or junction, for the Codex desk.")
    return path


def read(root):
    path = ordinary(Path(root)/COORD/FILE)
    if not path.exists():
        return None
    with path.open("rb") as f:
        data = f.read(8193)
    if len(data) > 8192:
        raise ValueError("Invalid saved Codex model plan.")
    doc = json.loads(data)
    if not isinstance(doc, dict) or set(doc) != {"schema", "roles"} or doc["schema"] != SCHEMA:
        raise ValueError("Unrecognized Codex model plan. Preserve this folder and use a fresh extraction.")
    validate(doc["roles"])
    return doc["roles"]


def save(root, choices):
    # A concurrent or earlier setup may already have chosen this desk's routes.
    validate(choices)
    path = ordinary(Path(root)/COORD/FILE)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf8", dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        try:
            json.dump({"schema": SCHEMA, "roles": choices}, f, indent=2, sort_keys=True)
            f.flush()
            os.fsync(f.fileno())
            f.close()
            try:
                if os.name == "nt":
                    os.rename(tmp, path)  # Never replace on Windows.
                else:
                    os.link(tmp, path)
            except FileExistsError:
                if read(root) != choices:
                    raise ValueError("This Codex desk already has a different model plan. Reuse its selections or extract a fresh folder; no sessions were changed.") from None
        finally:
            tmp.unlink(missing_ok=True)


def apply(root, runtime, routes):
    if Path(runtime).absolute() != Path(root).absolute()/COORD/"desk":
        return False
    plan = read(root)
    if plan is None:
        return False
    routes.update(validate(plan))
    return True
