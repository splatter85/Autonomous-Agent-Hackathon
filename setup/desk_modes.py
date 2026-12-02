"""User-facing chooser for the combined guided package; opening it never opens a harness."""
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import queue
import shutil
import subprocess
import sys
import tempfile
import threading

HARNESS = ("Hermes", "Codex")
ROOT = Path(__file__).resolve().parents[1]
HIDDEN = getattr(subprocess, "CREATE_NO_WINDOW", 0)


@dataclass(frozen=True)
class State:
    harness: str
    status: str
    identity: str = ""
    note: str = ""
    project: str = ""
    profile: str = ""


def _hash(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, separators=(",",":")).encode()).hexdigest()


def _file(local, root):
    # Do not follow or execute paths stored in a preference. No role/profile/desk/credential lives here.
    if not local:
        raise ValueError("Windows user settings aren't available.")
    key = _hash(os.path.normcase(str(Path(root).resolve())))
    return Path(local) / "Agentware" / "DeskChoices" / (key + ".json")


def _choices(values):
    if (not isinstance(values, (tuple,list)) or not all(type(v) is str and v in HARNESS for v in values)
            or len(set(values)) != len(values)):
        raise ValueError("Invalid harness choices. Use Manage desks to select them again.")
    return tuple(h for h in HARNESS if h in values)


def load_choices(local, root):
    path = _file(local,root)
    if not path.exists(): return ()
    if path.stat().st_size > 1024: raise ValueError("Unrecognized desk preferences.")
    row = json.loads(path.read_bytes())
    if not isinstance(row,dict) or set(row) != {"schema","package","harnesses"} or row["schema"] != 1 or row["package"] != path.stem:
        raise ValueError("These selections don't belong to this installation.")
    return _choices(row["harnesses"])


def save_choices(local, root, values):
    values = _choices(values)
    path = _file(local,root)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w",encoding="ascii",dir=path.parent,delete=False) as f:
        temp = Path(f.name)
        try:
            json.dump(dict(schema=1, package=path.stem, harnesses=values),f)
            f.flush(); os.fsync(f.fileno()); f.close()
            os.replace(temp, path)
        finally:
            temp.unlink(missing_ok=True)


def offline_args(root, mode):
    if mode not in ("Sim", "Studio"): raise ValueError("Not an offline mode.")
    root = root.resolve(strict=True)
    script, viewer = root / "tools/standalone_sim.py", root / "visualizer"
    if not script.is_file() or not (viewer/"viewer-release.json").is_file():
        raise FileNotFoundError("Re-extract the complete release to open its Viewer.")
    return [sys.executable,"-I","-B",str(script),"--viewer",str(viewer)] + (["--demo"] if mode=="Sim" else [])


def assess(enabled, probe):
    results = []
    for name in _choices(enabled):
        try:
            found = probe(name)
            if found.harness != name or found.status not in {"verified","repair"} or (found.status=="verified" and not found.identity):
                raise ValueError("Mismatched desk.")
        except (ValueError, OSError, RuntimeError, KeyError, TypeError, ImportError):
            found = State(name,"repair",note="Could not confirm this desk. Open Manage desks to check setup.")
        results.append(found)
    return results


def checked_open(known, enabled, probe, opener):
    if known.status != "verified" or known.harness not in _choices(enabled):
        raise ValueError("This desk isn't enabled and enrolled.")
    fresh = assess((known.harness,),probe)[0]
    if fresh.status != "verified" or fresh.identity != known.identity:
        raise ValueError("The desk changed. Check it again before opening.")
    return opener(fresh)


def probe_harness(name):
    if name == "Codex":
        import guided_codex as c
        # A read-only native discovery. No project registration, sign-in, enrollment or model turn.
        found = c.discover()
        if found.get("issues") or not found.get("signed_in") or not found.get("project_id"):
            return State(name,"repair",note="Open the selected project in your signed-in Codex, or use Manage desks.")
        pid = found["project_id"]; profile = c.saved_enrollment(pid)
        if not profile:
            return State(name,"repair",note="Codex is present. Finish enrolling this project's four roles before opening.")
        file = c.guided_routes.ordinary(c.judge.RUNTIME / "native-roles.json")
        # Detect role replacement, not just a matching project and permission name.
        raw = json.loads(file.read_bytes())
        if len(raw.get("sessions",{})) != 4 or int(raw.get("version",0)) != 1 or raw.get("project_id") != pid:
            raise ValueError("The enrolled roles changed during inspection.")
        return State(name,"verified",_hash([pid,profile,sorted((k,v["id"]) for k,v in raw["sessions"].items())]),project=pid,profile=profile)
    if name == "Hermes":
        import guided_setup as g
        import start
        g.refresh_path()
        if shutil.which("hermes") is None:
            return State(name,"repair",note="Hermes isn't available for this Windows user.")
        if g.judge.guided_mailpit.uses_compose(g.DESK):
            return State(name,"repair",note="This is a legacy Compose desk. Use its original shortcut and mailbox.")
        if not (g.DESK / g.judge.guided_mailpit.PORTABLE_STATE).is_file():
            return State(name,"repair",note="This launcher needs a completed portable-mailbox setup for this desk.")
        rows, profile = start.recovery_setup(g.DESK)
        ids = [v["session_id"] for v in rows.values()]
        if len(set(ids)) != 4: raise ValueError("Distinct native roles not confirmed.")
        return State(name,"verified",_hash([str(g.DESK),profile,rows]),profile=profile)
    raise ValueError("Unknown harness.")


def open_real(state):
    if state.harness == "Codex":
        import guided_codex as c
        msg = c.reopen(state.project,state.profile)  # revalidates exact project; uses existing permissions/standby
        return msg + "\nThe live Codex Viewer requires a separately verified sample binding."
    if state.harness != "Hermes": raise ValueError("Unknown harness.")
    import guided_setup as g
    args=[str(g.console_python()),"-B",str(ROOT/"setup/launch.py"),"--desk",str(g.DESK),
          "--recover","--show-recovered-viewer","--viewer",str(ROOT/"visualizer")]
    result=subprocess.run(args,cwd=ROOT,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                          creationflags=HIDDEN, check=False)
    if result.returncode:
        raise ValueError("Hermes could not reattach the verified desk. Review its existing launch log; no new enrollment was requested.")
    return "The existing Hermes controls were preserved. A deliberately stopped desk stays stopped."


def build(window):
    import tkinter as tk
    from tkinter import ttk, messagebox
    window.title("Agent Desk"); window.minsize(510,310)
    frame=ttk.Frame(window,padding=22); frame.pack(fill="both",expand=True)
    pending=queue.Queue()
    local=os.environ.get("LOCALAPPDATA")

    def heading(title, sub):
        for child in frame.winfo_children(): child.destroy()
        ttk.Label(frame,text=title,font=("Segoe UI",15,"bold")).pack(anchor="w")
        ttk.Label(frame,text=sub,wraplength=460).pack(anchor="w",pady=(4,12))
    def button(title,callback):
        ttk.Button(frame,text=title,command=callback).pack(anchor="w",pady=4)
    def error(exc): messagebox.showerror("Agent Desk",str(exc),parent=window)
    def offline(mode):
        try: subprocess.Popen(offline_args(ROOT,mode),cwd=ROOT,creationflags=HIDDEN)
        except (OSError,ValueError) as exc: error(exc)
    def setup():
        try:
            env=dict(os.environ,AGENT_DESK_SETUP_MODE="choose")
            subprocess.Popen([sys.executable,"-B",str(ROOT/"setup/guided_setup.py")],cwd=ROOT,env=env,creationflags=HIDDEN)
        except OSError as exc: error(exc)
    def home():
        heading("Agent Desk","Use your real desk, watch a simulated shift, or explore the animations.")
        button("Real Desk",check); button("Sim · Watch a sample workday",lambda:offline("Sim"))
        button("Studio · Preview scenes",lambda:offline("Studio")); button("Manage desks",setup)
    def background(title,work,done):
        heading(title,"No new sign-in, permissions, or work order will be requested here.")
        def worker():
            try: pending.put((done,work(),None))
            except Exception as exc: pending.put((None,None,exc))
        threading.Thread(target=worker,daemon=True).start()
    def poll():
        try: done,result,exc=pending.get_nowait()
        except queue.Empty: pass
        else:
            if exc: error(exc); home()
            else: done(result)
        window.after(100,poll)
    def check():
        background("Checking selected desks",lambda:assess(load_choices(local,ROOT),probe_harness),show)
    def show(states):
        heading("Real Desk","Choose an enrolled desk. Opening it preserves its current Run or Stop setting." if states else
                "No harnesses are selected for this copy. Choose Manage desks, or try Sim without an account.")
        for s in states:
            if s.status=="verified": button("Open "+s.harness+" desk",lambda s=s:launch(s))
            else: ttk.Label(frame,text=s.harness+": "+s.note,wraplength=460).pack(anchor="w",pady=3)
        button("Manage desks",setup); button("Back",home)
    def launch(s):
        def done(text): messagebox.showinfo("Agent Desk",text,parent=window); home()
        background("Reopening "+s.harness,lambda:checked_open(s,load_choices(local,ROOT),probe_harness,open_real),done)
    home(); window.after(100,poll)
    return frame


if __name__=="__main__":
    import tkinter as tk
    window=tk.Tk(); build(window); window.mainloop()
