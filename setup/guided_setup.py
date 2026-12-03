"""One-window Windows setup for Hermes and Codex. No credential handling."""
from __future__ import annotations

import asyncio
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from guided_runtime import console_python
import tkinter as tk
from tkinter import ttk, messagebox, filedialog, simpledialog
from pathlib import Path
from types import SimpleNamespace
import webbrowser

import judge
import role_plan
import enroll
import monitor

DOCKER_URL = 'https://docs.docker.com/desktop/setup/install/windows-install/'
HERMES_URL = 'https://hermes-agent.nousresearch.com/docs/getting-started/quickstart'
CODEX_URL = 'https://learn.chatgpt.com/docs/windows/windows-app#download-the-chatgpt-desktop-app'
ROLES = {
    'intake': ('Intake', 'Reads incoming items and decides which ones need a work order.'),
    'worker': ('Worker', 'Completes the order and produces the report or reply.'),
    'director': ('Director', 'Helps the Worker resolve blockers and difficult decisions.'),
    'continuity': ('Continuity', 'Checks for drift and helps recover the task after interruptions.'),
}
TIERS = {
    'Cheap': dict(intake=('cheap', 'medium'), worker=('cheap', 'medium'),
                  director=('cheap', 'medium'), continuity=('cheap', 'medium')),
    'Regular': dict(intake=('regular', 'medium'), worker=('regular', 'medium'),
                    director=('strong', 'medium'), continuity=('cheap', 'medium')),
    'Expensive': dict(intake=('strong', 'medium'), worker=('strong', 'medium'),
                      director=('strong', 'xhigh'), continuity=('cheap', 'xhigh')),
}
FAMILIES = {
    'cheap': ('deepseek-v4.1-flash', 'deepseek-v4-1-flash', 'haiku', 'luna'),
    'regular': ('sonnet', 'terra'),
    'strong': ('opus', 'sol'),
}
NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
DESK = judge.DEFAULT_DESK
SETUP_APP_ID = 'AgentDesk.GuidedSetup'
SETUP_ICON = Path(__file__).resolve().parent.parent / 'tools' / 'desk.ico'


def identify_windows_setup():
    if os.name == 'nt':
        import ctypes
        try:
            # Set this before creating any Tk windows so the setup app is not
            # grouped with other pythonw apps using the stock Tk leaf icon.
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(SETUP_APP_ID)
        except (AttributeError, OSError):
            pass  # Window branding and setup still work on their own.


def apply_setup_icon(root):
    if os.name != 'nt' or not SETUP_ICON.is_file():
        return
    try:
        # For the current window and subsequent dialogs; Tk passes the large
        # and small icon to the native wrapper used by the shell/title bar.
        root.iconbitmap(default=os.fspath(SETUP_ICON))
    except tk.TclError:
        pass  # A missing or unreadable icon must not prevent setup.


# Only fixed setup labels go into shareable help. Actual error/CLI output is deliberately
# excluded because it can contain local paths, authorization material or chat text.
HELP_STEPS = {
    'setup': 'Opening the setup wizard',
    'docker': 'Checking the existing desk’s Docker mailbox',
    'hermes-app': 'Finding the installed Hermes application and native command',
    'python-packages': 'Preparing the pinned Agent Desk Python dependencies',
    'hermes-gateway': 'Checking the native Hermes gateway',
    'hermes-signin': 'Confirming the signed-in Hermes provider and model list',
    'codex-app': 'Finding the installed Codex application and native command',
    'codex-project': 'Confirming the existing Codex sign-in and exact local project',
    'codex-models': 'Confirming the selectable models and thinking levels in Codex',
    'codex-handoff': 'Preparing the Codex workspace and portable Mailpit',
    'hermes-startup': 'Preparing the local Hermes desk',
    'viewer': 'Checking that the live Viewer belongs to this exact desk and build',
}


class Blocked(Exception):
    def __init__(self, title, detail, action=None, *, step='setup'):
        super().__init__(detail)
        self.title, self.action, self.step = title, action, step


def agent_help_prompt(harness, step, bundle):
    # No raw diagnostics, absolute paths, private account details, or arbitrary commands.
    lane = harness if harness in ('Hermes', 'Codex') else 'not chosen yet'
    revision = 'not recorded (development checkout)'
    try:
        with (bundle / 'contest-release.json').open('rb') as stream:
            edition = json.loads(stream.read(4_000_001))
        candidate = edition.get('sourceCommit') if isinstance(edition, dict) else None
        if isinstance(candidate, str) and re.fullmatch(r'[0-9a-f]{40}', candidate):
            revision = candidate
    except (OSError, ValueError):
        pass
    task = HELP_STEPS.get(step, HELP_STEPS['setup'])
    return (
        'Help me finish this Agent Desk Windows setup in the extracted Agent Desk folder.\n'
        f'Build: {revision}\nHarness: {lane}\nStopped at: {task}\n\n'
        'Read README.md in this folder first (and codex/GUIDED.md only for Codex). '
        'Diagnose and recheck this setup step using the installer in this same release. Do not substitute another installer. '
        'Help me use my already signed-in native harness. '
        'Do not read or ask for passwords, API keys, session contents or credentials. '
        'Preserve existing desks, model settings and any STOP. '
        'Pause for my sign-in, Windows elevation, vendor terms, changes to other tools, or any live/paid test. '
        'Do not share logs or start jobs. Tell me what you checked, what passed and the next owner action.\n'
    )


def open_packaged_sim(bundle):
    # The sibling launcher checks the single local release manifest and uses its own
    # window/port. Do not reuse a live desk, attach a harness or open an ordinary tab.
    bundle = bundle.resolve(strict=True)
    script = bundle / 'tools' / 'standalone_sim.py'
    viewer = bundle / 'visualizer'
    if not script.is_file() or not (viewer / 'viewer-release.json').is_file():
        raise FileNotFoundError('This package does not include a complete Sim export.')
    return subprocess.Popen(
        [str(sys.executable), '-I', '-B', str(script), '--viewer', str(viewer), '--demo'],
        cwd=bundle, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL, creationflags=NO_WINDOW)


def refresh_path():
    """Refresh only this process after the user installs Docker/Hermes. No system writes."""
    if os.name != 'nt':
        return
    import winreg
    paths = []
    for hive, key in ((winreg.HKEY_LOCAL_MACHINE, r'SYSTEM\CurrentControlSet\Control\Session Manager\Environment'),
                      (winreg.HKEY_CURRENT_USER, 'Environment')):
        try:
            with winreg.OpenKey(hive, key) as handle:
                paths.append(os.path.expandvars(str(winreg.QueryValueEx(handle, 'Path')[0])))
        except OSError:
            pass
    paths.append(os.environ.get('PATH', ''))
    local = os.environ.get('LOCALAPPDATA')
    if local:
        paths.extend(str(folder) for folder in (Path(local) / 'hermes/bin',
                     Path(local) / 'Programs/DockerDesktop/resources/bin') if folder.is_dir())
    os.environ['PATH'] = os.pathsep.join(dict.fromkeys(
        p for value in paths for p in value.split(os.pathsep) if p))


def silent_run(argv, timeout=60):
    return subprocess.run(argv, cwd=judge.REPO, stdin=subprocess.DEVNULL, capture_output=True,
                          text=True, encoding='utf-8', errors='replace', timeout=timeout,
                          creationflags=NO_WINDOW)


def docker_desktop():
    roots = (os.environ.get('PROGRAMFILES'), os.environ.get('LOCALAPPDATA'))
    paths = ((Path(roots[0]) / 'Docker/Docker/Docker Desktop.exe') if roots[0] else None,
             (Path(roots[1]) / 'Programs/DockerDesktop/Docker Desktop.exe') if roots[1] else None)
    return next((p for p in paths if p is not None and p.is_file()), None)


def docker_action():
    desktop = docker_desktop()
    if desktop:
        return ('Open Docker Desktop', lambda: os.startfile(str(desktop)))
    return ('Get Docker Desktop', lambda: webbrowser.open(DOCKER_URL))


def open_hermes_desktop(only_if_closed=True):
    """Open the registered official desktop app, when installed; CLI-only setups use the gateway."""
    if os.name != 'nt':
        return False
    ps = Path(os.environ.get('SystemRoot', r'C:\Windows')) / 'System32/WindowsPowerShell/v1.0/powershell.exe'
    if not ps.is_file():
        return False
    command = (
        "$visible=Get-Process | Where-Object {$_.MainWindowHandle -and $_.ProcessName -match 'Hermes'}; "
        "if ($visible" + ("" if only_if_closed else " -and $false") + ") { Write-Output 'running'; exit }; "
        "$app=Get-StartApps | Where-Object { $_.AppID -eq 'com.nousresearch.hermes' -or "
        "($_.Name -eq 'Hermes' -and $_.AppID -match 'NousResearch.*Hermes') } | Select-Object -First 1; "
        "if ($app) { Start-Process explorer.exe ('shell:AppsFolder\\' + $app.AppID); Write-Output 'opened' }"
    )
    try:
        reply = silent_run([str(ps), '-NoLogo', '-NoProfile', '-NonInteractive', '-Command', command], timeout=15)
        return reply.returncode == 0 and reply.stdout.strip() in ('running', 'opened')
    except (OSError, subprocess.SubprocessError):
        return False


def hermes_help(installed):
    if not installed:
        return ('Get Hermes', lambda: webbrowser.open(HERMES_URL))
    def open_or_help():
        if not open_hermes_desktop(only_if_closed=False):
            webbrowser.open(HERMES_URL)
    return ('Open Hermes', open_or_help)


async def catalog_rpc():
    connection = await asyncio.wait_for(monitor.Gateway.open('default'), 25)
    try:
        payload, error = await connection.rpc('model.options', timeout=42, include_unconfigured=False, explicit_only=True)
        if error or not isinstance(payload, dict):
            raise RuntimeError('Hermes did not return model options')
        return payload
    finally:
        await connection.close()


def model_catalog(payload):
    provider = payload.get('provider') if isinstance(payload, dict) else None
    if not isinstance(provider, str) or not role_plan.PROVIDER.fullmatch(provider):
        raise Blocked('Set up Hermes sign-in', 'Choose a provider and confirm a chat in Hermes, then try again.',
                      hermes_help(True), step='hermes-signin')
    row = next((r for r in (payload.get('providers') or []) if isinstance(r, dict)
                and r.get('slug') == provider and r.get('authenticated') is True), None)
    if row is None:
        raise Blocked('Set up Hermes sign-in', 'The selected provider is not signed in. Sign in inside Hermes and retry.',
                      hermes_help(True), step='hermes-signin')
    caps = row.get('capabilities') or {}
    models = {}
    for model in row.get('models') or []:
        if not isinstance(model, str) or not role_plan.MODEL.fullmatch(model):
            continue
        cap = caps.get(model) or {} if isinstance(caps, dict) else {}
        cap = cap if isinstance(cap, dict) else {}
        if cap.get('reasoning') is False:
            models[model] = ('none',)
        else:
            # Hermes gives capability hints, not a negotiated provider effort list.
            models[model] = tuple(e for e in enroll.REASONING_LEVELS
                                  if e != 'none' or cap.get('can_disable_reasoning') is not False)
    if not models:
        raise Blocked('No models found', 'Choose a working model in Hermes, then check again.', hermes_help(True), step='hermes-signin')
    current = payload.get('model')
    return provider, models, current if isinstance(current, str) and current in models else next(iter(models))


def preset(models, tier):
    def find(family, effort):
        for hint in FAMILIES[family]:
            for model in models:
                if re.search(r'(?<![a-z0-9])' + re.escape(hint) + r'(?![a-z0-9])', model, re.I) and effort in models[model]:
                    return model
        return None

    result = {}
    for role, (family, effort) in TIERS[tier].items():
        model = find(family, effort)
        if not model:
            return None
        result[role] = (model, effort)
    return result


def continue_plan(desk):
    """Existing desk or interrupted setup keeps its exact four routes."""
    saved = role_plan.select(desk, None, enroll.REASONING_LEVELS)
    if saved is not None:
        return saved
    bound = desk / 'role-bindings.json'
    if not bound.is_file():
        return None
    data = json.loads(bound.read_bytes())['roles']
    return {r: {k: data[r][k] for k in ('provider', 'model', 'reasoning')} for r in ROLES}


def preflight(progress, *, approve_dependencies=False):
    refresh_path()
    checks = judge.Prerequisites(SimpleNamespace(allow_other_hermes=False), run=silent_run)
    if judge.guided_mailpit.uses_compose(DESK) and not checks.docker():
        _, issue, _ = checks.first_gap()
        raise Blocked('Docker is not ready', f'{issue}\n\nInstall or open Docker Desktop. When it says the engine is running, click Check again.', docker_action(), step='docker')
    progress('Checking your Hermes installation…')
    if not checks.hermes():
        _, issue, next_step = checks.first_gap()
        raise Blocked('Hermes is not ready', f'{issue}\n\n{next_step}.', hermes_help(bool(shutil.which('hermes'))), step='hermes-app')
    try:
        old_plan = continue_plan(DESK)
    except (OSError, ValueError, TypeError, KeyError):
        raise Blocked('Cannot read the saved roles', 'No roles were replaced. Restore the saved settings or open the original desk.', step='saved-roles') from None
    if old_plan and (DESK / '.start/start-report.json').is_file() and not judge.guided_mailpit.uses_compose(DESK):
        import desk_modes
        state=desk_modes.assess(('Hermes',),desk_modes.probe_harness)[0]
        if state.status=='verified':
            return ('enrolled-hermes',state)
    if not checks.packages(install=False):
        if not approve_dependencies:
            return ('python-dependencies',str(console_python()))
        progress('Installing the pinned Python dependencies…')
        try:
            installed = silent_run([str(console_python()), '-m', 'pip', '--disable-pip-version-check',
                                    'install', '-r', str(judge.bootstrap.REQUIREMENTS)], timeout=240)
        except (OSError, subprocess.SubprocessError):
            installed = None
        if not installed or installed.returncode or not judge.bootstrap.requirements() or judge.bootstrap.missing_packages(judge.bootstrap.requirements()):
            raise Blocked('Python dependencies are not ready',
                          'Setup could not install its pinned dependencies. Check your internet connection, then click Check again.', step='python-packages')
    progress('Starting Hermes if needed…')
    open_hermes_desktop()
    if not checks.gateway():
        _, issue, _ = checks.first_gap()
        raise Blocked('Hermes did not start', f'{issue}\n\nOpen Hermes and confirm you can send a normal chat, then try again.', hermes_help(True), step='hermes-gateway')
    if old_plan:
        return ('existing', old_plan)
    progress('Getting models from your signed-in Hermes…')
    try:
        payload = asyncio.run(catalog_rpc())
    except (OSError, RuntimeError, TimeoutError):
        raise Blocked('Could not read Hermes models', 'Open Hermes, confirm a normal chat works, and click Check again.',
                      hermes_help(True), step='hermes-signin') from None
    return ('choose', model_catalog(payload))


def launch_setup(plan, progress, detail):
    # The backend persists only confirmed role selections and never changes existing routes.
    with tempfile.TemporaryDirectory(prefix='agent-desk-role-plan-') as scratch:
        args = [str(console_python()), '-B', str(judge.REPO / 'setup/judge.py'), '--no-prompt']
        if plan:
            path = Path(scratch) / 'roles.json'
            path.write_text(json.dumps({'schema': role_plan.SCHEMA, 'roles': plan}), encoding='utf-8')
            role_plan.load(path, enroll.REASONING_LEVELS)
            args += ['--role-plan', str(path)]
        with subprocess.Popen(args, cwd=judge.REPO, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, text=True, encoding='utf-8', errors='replace',
                              creationflags=NO_WINDOW) as process:
            for line in process.stdout:
                line = line.rstrip()
                detail(line)
                if line.startswith(('[start ', 'STEP ', 'READY:', 'NOT READY')):
                    progress(line.split(': ', 1)[0] if line.startswith('NOT READY') else line)
            return process.wait()


class Wizard:
    def __init__(self, root, hermes_only=False):
        self.root = root
        self.codex_viewer = None
        self.hermes_only = hermes_only
        self.harness = 'Hermes'
        self.pending_harnesses = []
        self.results = []
        self.codex_launch_requested = False
        self.approve_dependencies = False
        self.events = queue.Queue()
        self.log = []
        self.busy = False
        root.title('Agent Desk')
        root.geometry('700x520')
        root.minsize(620, 460)
        root.columnconfigure(0, weight=1)
        root.rowconfigure(0, weight=1)
        root.protocol('WM_DELETE_WINDOW', self.close)
        self.frame = ttk.Frame(root, padding=24)
        self.frame.grid(sticky='nsew')
        self.frame.columnconfigure(0, weight=1)
        root.after(75, self.poll)
        if hermes_only:
            self.check()
        else:
            self.select_harnesses()

    def select_harnesses(self):
        self.harness = ''
        self.heading('Set up Agent Desk', 'Choose where your desk will run. You can set up one or both using your existing sign-in.')
        import desk_modes
        try:
            previous = desk_modes.load_choices(os.environ.get('LOCALAPPDATA'), judge.REPO)
        except (OSError, ValueError):
            previous = ()
        selections = {name: tk.BooleanVar(value=(name in previous)) for name in ('Hermes', 'Codex')}
        for name, description in (
            ('Hermes', 'Uses Hermes and a dedicated local mailbox.'),
            ('Codex', 'Uses the Codex app and a dedicated local mailbox.'),
        ):
            ttk.Checkbutton(self.frame, text=name, variable=selections[name], command=lambda: update()).grid(sticky='w', pady=(6, 0))
            ttk.Label(self.frame, text=description).grid(sticky='w', padx=20, pady=(0, 10))
        def update():
            proceed.configure(state='normal' if any(v.get() for v in selections.values()) else 'disabled')
        def begin():
            selected = [name for name, chosen in selections.items() if chosen.get()]
            if not selected:
                return
            try:
                desk_modes.save_choices(os.environ.get('LOCALAPPDATA'), judge.REPO, tuple(selected))
            except (OSError, ValueError):
                messagebox.showerror('Desk choices not saved', 'Windows could not save these choices. Setup did not start; check access to your local application data.')
                return
            self.results = []
            self.pending_harnesses = selected
            self.next_harness()
        proceed = ttk.Button(self.frame, text='Continue', command=begin)
        proceed.grid(sticky='w', pady=15)
        update()
        def offline_only():
            try:
                desk_modes.save_choices(os.environ.get('LOCALAPPDATA'), judge.REPO, ())
            except (OSError, ValueError):
                messagebox.showerror('Desk choices not saved', 'Could not change the launcher selection.')
                return
            self.heading('Offline modes only', 'No real desk is selected for this launcher. Existing desks, their work, and Stop settings were not changed.')
            ttk.Button(self.frame, text='Open Agent Desk', command=lambda: self.safe_action(self.open_mode_chooser)).grid(sticky='w')
        ttk.Button(self.frame, text='Save offline-only preference', command=offline_only).grid(sticky='w')
        ttk.Button(self.frame, text='Open Agent Desk · Sim or Studio without setup',
                   command=lambda: self.safe_action(self.open_mode_chooser)).grid(sticky='w')
        self.optional_setup_actions('setup')

    def open_mode_chooser(self):
        subprocess.Popen([str(sys.executable), '-B', str(judge.REPO/'setup/desk_modes.py')],
                         cwd=judge.REPO, stdin=subprocess.DEVNULL, creationflags=NO_WINDOW)

    def next_harness(self):
        if not self.pending_harnesses:
            self.harness = ''
            self.heading('Setup summary', '\n\n'.join(f'{h}: {result}' for h, result in self.results))
            ttk.Button(self.frame, text='Open Agent Desk', command=lambda: self.safe_action(self.open_mode_chooser)).grid(sticky='w')
            ttk.Button(self.frame, text='Close setup', command=self.close).grid(sticky='w')
            return
        self.harness = self.pending_harnesses.pop(0)
        self.log = []
        self.check()

    def finish_harness(self, result):
        self.results.append((self.harness, result))
        self.next_harness()

    def heading(self, title, subtitle):
        for child in self.frame.winfo_children():
            child.destroy()
        ttk.Label(self.frame, text='AGENT DESK' + (f'  /  {self.harness.upper()}' if self.harness else ''), font=('Segoe UI', 10, 'bold')).grid(sticky='w')
        ttk.Label(self.frame, text=title, font=('Segoe UI', 23, 'bold')).grid(sticky='w', pady=(10, 4))
        ttk.Label(self.frame, text=subtitle, wraplength=560, justify='left').grid(sticky='w', pady=(0, 16))

    def run(self, work, done):
        self.busy = True
        def emit(kind, value):
            self.events.put((kind, value))
        def thread():
            try:
                value = work(lambda line: emit('progress', line), lambda line: emit('detail', line))
                emit('done', (done, value))
            except Blocked as exc:
                emit('blocked', exc)
            except Exception as exc:
                emit('detail', f'{type(exc).__name__}: {str(exc)[:300]}')
                emit('blocked', Blocked('Setup stopped', 'Agent Desk hit an unexpected error. Open Show details before retrying.'))
        threading.Thread(target=thread, daemon=True).start()

    def poll(self):
        try:
            while True:
                kind, value = self.events.get_nowait()
                if kind == 'progress':
                    self.status.set(value)
                elif kind == 'detail':
                    self.log.append(value)
                    self.log = self.log[-300:]
                else:
                    self.busy = False
                    if kind == 'blocked':
                        self.block(value)
                    else:
                        callback, result = value
                        callback(result)
        except queue.Empty:
            pass
        self.root.after(75, self.poll)

    def wait_screen(self, title, subtitle):
        self.heading(title, subtitle)
        self.status = tk.StringVar(value='Starting…')
        ttk.Label(self.frame, textvariable=self.status, wraplength=555).grid(sticky='w', pady=(15, 8))
        bar = ttk.Progressbar(self.frame, mode='indeterminate', length=445)
        bar.grid(sticky='w')
        bar.start(12)
        ttk.Button(self.frame, text='Show details', command=self.details).grid(sticky='w', pady=20)

    def check(self):
        self.wait_screen(f'Checking {self.harness}', 'Agent Desk uses your current sign-in. It never asks for a password or API key.')
        self.run(lambda update, _: self.preflight_selected(update), self.after_check)

    def preflight_selected(self, update):
        if self.harness != 'Codex':
            return preflight(update,approve_dependencies=getattr(self,'approve_dependencies',False))
        import guided_codex
        refresh_path()
        update('Locating Codex and checking the existing sign-in.')
        found = guided_codex.discover()
        if not found.get('executable'):
            raise Blocked('Codex was not found', 'Install or update Codex, then click Check again.',
                          ('Get Codex', lambda: webbrowser.open(CODEX_URL)), step='codex-app')
        if not found.get('signed_in') or not found.get('project_id'):
            if not self.codex_launch_requested:
                self.codex_launch_requested = True
                try:
                    guided_codex.open_project_folder()
                except (OSError, RuntimeError, ValueError):
                    pass  # explicit Open Codex project remains available for follow-up
            raise Blocked('Open the Agent Desk project in Codex',
                          '\n'.join(found.get('issues') or ['Sign in to Codex and open the Agent Desk project.']),
                          ('Open Codex project', guided_codex.open_project_folder), step='codex-project')
        models = {model: tuple(efforts) for model, efforts in (found.get('models') or {}).items() if efforts}
        if not models:
            raise Blocked('No Codex models found', 'Sign in to Codex and check whether a normal chat works.',
                          ('Open Codex project', guided_codex.open_project_folder), step='codex-models')
        saved = found.get('saved_choices')
        if saved:
            try:
                profile = guided_codex.saved_enrollment(found["project_id"])
            except (OSError, TypeError, ValueError) as exc:
                raise Blocked("Check the saved enrollment", str(exc), step="codex-project") from None
            if profile:
                return ("enrolled-codex", (found["project_id"], profile))
            return ('existing', saved)
        preferred = next((m for m in models if 'luna' in m.lower() and 'medium' in models[m]), next(iter(models)))
        return ('choose', ('openai', models, preferred))

    def block(self, exc):
        self.heading(exc.title, str(exc))
        actions = ttk.Frame(self.frame)
        actions.grid(sticky='w')
        if exc.action:
            label, call = exc.action
            ttk.Button(actions, text=label, command=lambda: self.safe_action(call)).pack(side='left', padx=(0, 10))
        ttk.Button(actions, text='Check again', command=self.check).pack(side='left', padx=(0, 10))
        ttk.Button(actions, text='Show details', command=self.details).pack(side='left')
        self.optional_setup_actions(exc.step)
        if not self.hermes_only:
            ttk.Button(self.frame,text='Choose another harness',command=self.select_harnesses).grid(sticky='w',pady=4)
        if self.results or self.pending_harnesses:
            ttk.Button(self.frame, text=f'Skip {self.harness} for now',
                       command=lambda: self.finish_harness('Skipped; setup did not finish.')).grid(sticky='w', pady=12)

    def optional_setup_actions(self, step):
        row = ttk.Frame(self.frame)
        row.grid(sticky='w', pady=(10, 0))
        ttk.Button(row, text='Ask my agent', command=lambda: self.agent_help(step)).pack(side='left', padx=(0, 10))
        bundled = judge.REPO / 'visualizer' / 'viewer-release.json'
        if bundled.is_file():
            ttk.Button(row, text='Open offline Sim',
                       command=lambda: self.safe_action(lambda: open_packaged_sim(judge.REPO))).pack(side='left')

    def agent_help(self, step):
        prompt = agent_help_prompt(self.harness, step, judge.REPO)
        popup = tk.Toplevel(self.root)
        popup.title('Ask my agent')
        popup.transient(self.root)
        ttk.Label(popup, text='Choose Copy prompt or save it for later. Nothing is sent automatically.',
                  padding=(12, 10)).pack(anchor='w')
        body = tk.Text(popup, width=72, height=13, wrap='word')
        body.pack(fill='both', expand=True, padx=12)
        body.insert('end', prompt)
        body.configure(state='disabled')
        row = ttk.Frame(popup, padding=12)
        row.pack(fill='x')
        def copy():
            self.root.clipboard_clear()
            self.root.clipboard_append(prompt)
            copied.configure(text='Copied. Paste into your agent when ready.')
        def save():
            path = filedialog.asksaveasfilename(parent=popup, title='Save Agent Desk help',
                                                initialfile='Agent Desk setup help.txt',
                                                defaultextension='.txt',
                                                filetypes=[('Text documents', '*.txt')])
            if not path:
                return
            try:
                Path(path).write_text(prompt, encoding='utf-8')
            except OSError:
                messagebox.showerror('Could not save help', 'Choose a writable folder or copy the prompt.', parent=popup)
            else:
                copied.configure(text='Saved. Share the file only if you choose.')
        ttk.Button(row, text='Copy prompt', command=copy).pack(side='left', padx=(0, 10))
        ttk.Button(row, text='Save help file', command=save).pack(side='left')
        copied = ttk.Label(row, text='')
        copied.pack(side='left', padx=10)

    def safe_action(self, call):
        try:
            call()
        except (OSError, RuntimeError, ValueError):
            messagebox.showerror('Could not open', 'Open the app from the Windows Start menu and retry.')

    def after_check(self, result):
        kind, data = result
        if kind == 'python-dependencies':
            pins=', '.join(f'{n} {v}' for n,v in judge.bootstrap.requirements().items())
            self.heading('Add two Python libraries for Hermes?',
                         f'The real Hermes desk needs {pins}. Install them from PyPI into {data}? Other apps using this Python may see those versions. This is not needed for offline Sim or Studio.')
            def consent():
                self.approve_dependencies=True
                self.check()
            ttk.Button(self.frame,text='Install libraries and continue',command=consent).grid(sticky='w')
            ttk.Button(self.frame,text='Not now',command=self.select_harnesses).grid(sticky='w')
            self.optional_setup_actions('python-packages')
        elif kind == 'enrolled-hermes':
            import desk_modes
            self.heading('Your Hermes desk is already set up','Reopen the same four roles. Prior work, model choices and the Stop switch stay as they are.')
            def reopen():
                self.wait_screen('Reopening your Hermes desk','Checking the same roles and mailbox; not enrolling again.')
                self.run(lambda update,detail: desk_modes.checked_open(data,('Hermes',),desk_modes.probe_harness,desk_modes.open_real),self.finish_harness)
            ttk.Button(self.frame,text='Reopen existing desk',command=reopen).grid(sticky='w')
            ttk.Button(self.frame,text='Keep desk as it is',command=lambda:self.finish_harness('Already enrolled; unchanged.')).grid(sticky='w')
        elif kind == 'enrolled-codex':
            self.codex_existing(*data)
        elif kind == 'existing':
            self.heading('Resume setup with saved choices', f'Keep this desk and its {self.harness} roles and models. Setup will not send a sample or replay a job.')
            ttk.Button(self.frame, text='Continue with saved settings', command=lambda: self.install(data)).grid(sticky='w')
        else:
            self.choose(*data)

    def choose(self, provider, models, default):
        self.heading(f'Choose models for {self.harness}', f'Signed in through {provider}. Use a preset or adjust each role. Actual thinking behavior depends on the provider.')
        picker = ttk.Frame(self.frame)
        picker.grid(sticky='ew')
        choice = tk.StringVar(value='Custom')
        tiers = {name: preset(models, name) for name in TIERS}
        available = [name for name, plan in tiers.items() if plan]
        ttk.Label(picker, text='Preset').grid(row=0, column=0, sticky='w')
        menu = ttk.Combobox(picker, state='readonly', textvariable=choice, values=['Custom', *available], width=18)
        menu.grid(row=0, column=1, sticky='w', pady=(0, 10))
        ttk.Label(picker, text='Model').grid(row=1, column=1, sticky='w')
        ttk.Label(picker, text='Requested thinking').grid(row=1, column=2, sticky='w', padx=8)
        widgets = {}
        def sync(role, effort=None):
            model, thinking, field = widgets[role]
            options = models[model.get()]
            field.configure(values=options)
            if effort in options:
                thinking.set(effort)
            elif thinking.get() not in options:
                thinking.set('medium' if 'medium' in options else options[0])

        for row, (role, (label, desc)) in enumerate(ROLES.items(), 2):
            role_label = ttk.Frame(picker)
            role_label.grid(row=row, column=0, sticky='w', padx=(0, 8), pady=4)
            ttk.Label(role_label, text=label).pack(side='left')
            recommended = (tiers['Regular'] or {}).get(role)
            note = desc + (f' Recommended: {recommended[0]} / {recommended[1]}.' if recommended else
                           f' Start with the recommended model ({default}).')
            hint = ttk.Button(role_label, text='ⓘ', width=3, command=lambda n=label, m=note: messagebox.showinfo(n, m))
            hint.pack(side='left', padx=(4, 0))
            self.add_hint(hint, note)
            model, thinking = tk.StringVar(value=default), tk.StringVar()
            model_box = ttk.Combobox(picker, state='readonly', textvariable=model, values=tuple(models), width=33)
            model_box.grid(row=row, column=1, pady=4)
            effort_box = ttk.Combobox(picker, state='readonly', textvariable=thinking, width=15)
            effort_box.grid(row=row, column=2, padx=8, pady=4)
            widgets[role] = (model, thinking, effort_box)
            sync(role)
            model_box.bind('<<ComboboxSelected>>', lambda _, role=role: (choice.set('Custom'), sync(role)))
            effort_box.bind('<<ComboboxSelected>>', lambda _: choice.set('Custom'))
        def apply(_=None):
            for role, (model, effort) in (tiers.get(choice.get()) or {}).items():
                widgets[role][0].set(model)
                sync(role, effort)
        menu.bind('<<ComboboxSelected>>', apply)
        if 'Regular' in available:
            choice.set('Regular')
            apply()
        unavailable = ', '.join(name for name in TIERS if name not in available)
        if unavailable:
            ttk.Label(self.frame, text=f'Not offered by this signed-in route: {unavailable}. You can still choose manually.',
                      wraplength=545).grid(sticky='w', pady=(10, 0))
        def submit():
            plan = {r: dict(provider=provider, model=m.get(), reasoning=e.get()) for r,(m,e,_) in widgets.items()}
            self.install(plan)
        ttk.Button(self.frame, text='Set up Agent Desk', command=submit).grid(sticky='w', pady=15)

    def add_hint(self, button, note):
        popup = None
        def show(_):
            nonlocal popup
            if popup is None:
                popup = tk.Toplevel(button)
                popup.overrideredirect(True)
                popup.geometry(f'+{button.winfo_rootx() + 24}+{button.winfo_rooty() + 24}')
                ttk.Label(popup, text=note, wraplength=340, padding=8, relief='solid').pack()
        def hide(_):
            nonlocal popup
            if popup is not None:
                popup.destroy()
                popup = None
        button.bind('<Enter>', show)
        button.bind('<Leave>', hide)

    def install(self, plan):
        self.log = []
        self.wait_screen(f'Setting up Agent Desk for {self.harness}',
                         'New desks stay stopped until you start work. Setup will not send any sample jobs.')
        if self.harness == 'Codex':
            self.run(lambda update, detail: self.prepare_codex(plan, update, detail), self.after_codex)
        else:
            self.run(lambda update, detail: launch_setup(plan, update, detail), self.after_install)

    def prepare_codex(self, plan, update, detail):
        import guided_codex
        update('Preparing the Codex workspace and verifying portable Mailpit.')
        result = guided_codex.prepare(plan, progress=update)
        for line in result.get('issues') or []:
            detail(line)
        return result

    def codex_existing(self, project_id, profile, status=None):
        import guided_codex
        self.heading('Existing Codex desk', status or
                     f'Reopen the mailbox and collector. A stopped monitor resumes in standby '
                     f'with the saved permission profile {profile}. An active monitor keeps its current controls.')
        def reopen():
            self.wait_screen('Reopening the Codex desk', 'Verifying the saved project, roles and local mailbox.')
            def restore(update, detail):
                try:
                    return guided_codex.reopen(project_id, profile)
                except (OSError, ValueError, RuntimeError) as exc:
                    raise Blocked('Check the Codex desk', str(exc), step='codex-project') from None
            self.run(restore, lambda result: self.codex_existing(project_id, profile, result))
        ttk.Button(self.frame, text='Reopen with saved permissions', command=reopen).grid(sticky='w')
        self.codex_viewer_button(self.frame)
        ttk.Button(self.frame, text='Continue' if self.pending_harnesses else 'Finish',
                   command=lambda: self.finish_harness(status or 'Existing enrolled Codex desk.')).grid(sticky='w')

    def codex_viewer_button(self, frame):
        ttk.Button(frame, text='Open verified sample Viewer', command=self.open_codex_viewer).grid(sticky='w')

    def open_codex_viewer(self):
        if self.busy:
            return
        if self.codex_viewer is not None and self.codex_viewer.poll() is None:
            self.show_codex_viewer(self.codex_viewer_url)
            return
        binding = filedialog.askopenfilename(parent=self.root, title='Select the independently verified Codex binding',
                                             filetypes=[('JSON binding', '*.json')])
        if not binding:
            return
        pins = []
        for label in ('binding', 'release manifest'):
            value = simpledialog.askstring('Verify the Codex Viewer', f'Enter the independent SHA-256 for the {label}.',
                                           parent=self.root)
            if value is None:
                return
            if not re.fullmatch('[0-9a-fA-F]{64}', value.strip()):
                messagebox.showerror('Invalid SHA-256', 'Use the 64 hexadecimal characters from the verification receipt.')
                return
            pins.append(value.strip().lower())
        args = [str(console_python()), '-B', str(judge.REPO / 'tools/guided_codex_view.py'),
                '--binding', binding, '--binding-sha256', pins[0], '--release-sha256', pins[1]]
        def serve(update, detail):
            process = subprocess.Popen([*args, '--port', '0'], cwd=judge.REPO, stdin=subprocess.DEVNULL,
                                       stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=NO_WINDOW,
                                       encoding='utf-8', errors='replace')
            ready = queue.Queue()
            threading.Thread(target=lambda: ready.put(process.stdout.readline()), daemon=True).start()
            try:
                try:
                    line = ready.get(timeout=30).strip()
                except queue.Empty:
                    line = ''
                match = re.fullmatch(r'Read-only stock Codex Viewer: (http://127[.]0[.]0[.]1:[0-9]+/prototype/)', line)
                if not match or process.poll() is not None:
                    raise Blocked('Could not open Codex Viewer',
                                  'Verify the binding, release digest and signed sample for this desk.', step='viewer')
                self.codex_viewer = process
                self.codex_viewer_url = match.group(1)
                return self.codex_viewer_url
            finally:
                if self.codex_viewer is not process:
                    if process.poll() is None:
                        process.terminate()
                    process.wait(timeout=5)
                process.stdout.close()
        self.run(serve, self.show_codex_viewer)

    def show_codex_viewer(self, url):
        if not webbrowser.open(url):
            self.root.clipboard_clear()
            self.root.clipboard_append(url)
            messagebox.showinfo('Codex Viewer', f'Open {url} in your browser. The address was copied.')

    def after_codex(self, result):
        if result.get('stage') != 'ready_to_hand_off' or not result.get('prompt_path'):
            self.block(Blocked('Codex setup did not finish', '\n'.join(result.get('issues') or
                               [result.get('message') or 'Read the details below and retry.']), step='codex-handoff'))
            return
        path = Path(result['prompt_path'])
        self.heading('Codex prepared. Enrollment required.',
                     'The workspace, models, and Mailpit passed preflight. The desk is not running yet. Continue the native enrollment in the exact Codex project using its setup prompt.')
        actions = ttk.Frame(self.frame)
        actions.grid(sticky='w')
        def copy_prompt():
            prompt = path.read_text(encoding='utf-8')
            self.root.clipboard_clear()
            self.root.clipboard_append(prompt)
            copied.configure(text='Copied. Paste it into the Agent Desk Codex project.')
        ttk.Button(actions, text='Copy setup prompt', command=lambda: self.safe_action(copy_prompt)).pack(side='left', padx=(0, 10))
        from guided_codex import open_project_folder
        ttk.Button(actions, text='Open Codex project', command=lambda: self.safe_action(open_project_folder)).pack(side='left')
        self.codex_viewer_button(self.frame)
        copied = ttk.Label(self.frame, text='')
        copied.grid(sticky='w', pady=8)
        ttk.Button(self.frame, text='Continue' if self.pending_harnesses else 'Finish',
                   command=lambda: self.finish_harness('Prepared only; native enrollment and Viewer binding not verified.')).grid(sticky='w')

    def after_install(self, code):
        if code == 0 and any(line.startswith('READY:') for line in self.log):
            self.heading('Hermes desk is ready', 'Look for the Viewer window. If it did not appear, use the Launch Desk shortcut. Use Start Work when you are ready to run jobs.')
            ttk.Button(self.frame, text='Continue' if self.pending_harnesses else 'Finish',
                       command=lambda: self.finish_harness('Desk ready; Viewer launch requested.')).grid(sticky='w')
        else:
            problem = next((line for line in reversed(self.log) if line.startswith('NOT READY')), '')
            guidance = next((line for line in reversed(self.log) if line.startswith('NEXT STEP:')), '')
            issue = problem.lower()
            mismatch = 'viewer' in issue and any(reason in issue for reason in (
                'different', 'unrecorded', 'listener does not belong', 'this exact desk',
                'already has a viewer process', 'already serves a viewer', 'is in use by another program',
            ))
            action = ('Open updated Viewer (read-only)', self.open_preview) if mismatch else None
            body = ('Setup did not replace or stop the other listener. This option shows the new Viewer on a separate local port '
                    'without replacing your old window or changing live work. It cannot start jobs.' if mismatch else
                    '\n\n'.join(x for x in (problem, guidance) if x)
                    or 'Another instance may be running. Open Show details before retrying.')
            self.block(Blocked('Viewer build differs' if mismatch else 'Setup did not finish', body, action, step='viewer' if mismatch else 'hermes-startup'))

    def open_preview(self):
        old = getattr(self, 'preview_process', None)
        if old is not None and old.poll() is None:
            messagebox.showinfo('Preview is open', 'Look for the separate Agent Desk Viewer window.')
            return
        self.preview_process = subprocess.Popen(
            [str(console_python()), '-B', str(judge.REPO / 'tools/desk_view.py'),
             '--serve', '--open-preview', '--port', '0', '--root', str(DESK)],
            cwd=judge.REPO, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=NO_WINDOW)

    def details(self):
        popup = tk.Toplevel(self.root)
        popup.title('Setup details')
        text = tk.Text(popup, width=85, height=23, wrap='word')
        text.pack(fill='both', expand=True, padx=10, pady=10)
        text.insert('end', '\n'.join(self.log) or 'No setup details yet.')
        text.configure(state='disabled')

    def close(self):
        if self.busy:
            messagebox.showinfo('Setup is running', 'Wait for the current check or setup to finish before closing.')
        else:
            if self.codex_viewer is not None and self.codex_viewer.poll() is None:
                self.codex_viewer.terminate()
                self.codex_viewer.wait(timeout=5)
            self.root.destroy()


if __name__ == '__main__':
    identify_windows_setup()
    root = tk.Tk()
    apply_setup_icon(root)
    Wizard(root, hermes_only=os.environ.get('AGENT_DESK_SETUP_MODE') != 'choose')
    root.mainloop()
