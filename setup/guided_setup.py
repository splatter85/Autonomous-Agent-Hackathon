"""One-window Windows setup for the Hermes edition. No credential handling."""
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
import tkinter as tk
from tkinter import ttk, messagebox
from pathlib import Path
from types import SimpleNamespace
import webbrowser

import judge
import role_plan
import enroll
import monitor

DOCKER_URL = 'https://docs.docker.com/desktop/setup/install/windows-install/'
HERMES_URL = 'https://hermes-agent.nousresearch.com/docs/getting-started/quickstart'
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


class Blocked(Exception):
    def __init__(self, title, detail, action=None):
        super().__init__(detail)
        self.title, self.action = title, action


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
    os.environ['PATH'] = os.pathsep.join(dict.fromkeys(
        p for value in (*paths, os.environ.get('PATH', '')) for p in value.split(os.pathsep) if p))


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
                      hermes_help(True))
    row = next((r for r in (payload.get('providers') or []) if isinstance(r, dict)
                and r.get('slug') == provider and r.get('authenticated') is True), None)
    if row is None:
        raise Blocked('Set up Hermes sign-in', 'The selected provider is not signed in. Sign in inside Hermes and retry.',
                      hermes_help(True))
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
        raise Blocked('No models found', 'Choose a working model in Hermes, then check again.', hermes_help(True))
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


def preflight(progress):
    refresh_path()
    progress('Checking Docker…')
    checks = judge.Prerequisites(SimpleNamespace(allow_other_hermes=False), run=silent_run)
    if not checks.docker():
        _, issue, _ = checks.first_gap()
        raise Blocked('Docker is not ready', f'{issue}\n\nInstall or open Docker Desktop. When it says the engine is running, click Check again.', docker_action())
    progress('Checking your Hermes installation…')
    if not checks.hermes():
        _, issue, next_step = checks.first_gap()
        raise Blocked('Hermes is not ready', f'{issue}\n\n{next_step}.', hermes_help(bool(shutil.which('hermes'))))
    old_plan = continue_plan(DESK)
    if not checks.packages(install=False):
        progress('Installing the pinned Python dependencies…')
        try:
            installed = silent_run([str(console_python()), '-m', 'pip', '--disable-pip-version-check',
                                    'install', '-r', str(judge.bootstrap.REQUIREMENTS)], timeout=240)
        except (OSError, subprocess.SubprocessError):
            installed = None
        if not installed or installed.returncode or not judge.bootstrap.requirements() or judge.bootstrap.missing_packages(judge.bootstrap.requirements()):
            raise Blocked('Python dependencies are not ready',
                          'Setup could not install its pinned dependencies. Check your internet connection, then click Check again.')
    progress('Starting Hermes if needed…')
    open_hermes_desktop()
    if not checks.gateway():
        _, issue, _ = checks.first_gap()
        raise Blocked('Hermes did not start', f'{issue}\n\nOpen Hermes and confirm you can send a normal chat, then try again.', hermes_help(True))
    if old_plan:
        return ('existing', old_plan)
    progress('Getting models from your signed-in Hermes…')
    try:
        payload = asyncio.run(catalog_rpc())
    except (OSError, RuntimeError, TimeoutError):
        raise Blocked('Could not read Hermes models', 'Open Hermes, confirm a normal chat works, and click Check again.',
                      hermes_help(True)) from None
    return ('choose', model_catalog(payload))


def console_python():
    executable = Path(sys.executable)
    return executable.with_name('python.exe') if executable.name.lower() == 'pythonw.exe' else executable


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
    def __init__(self, root):
        self.root = root
        self.events = queue.Queue()
        self.log = []
        self.busy = False
        root.title('Agent Desk Setup')
        root.geometry('700x520')
        root.minsize(620, 460)
        root.columnconfigure(0, weight=1)
        root.rowconfigure(0, weight=1)
        root.protocol('WM_DELETE_WINDOW', self.close)
        self.frame = ttk.Frame(root, padding=24)
        self.frame.grid(sticky='nsew')
        self.frame.columnconfigure(0, weight=1)
        root.after(75, self.poll)
        self.check()

    def heading(self, title, subtitle):
        for child in self.frame.winfo_children():
            child.destroy()
        ttk.Label(self.frame, text='AGENT DESK  /  HERMES', font=('Segoe UI', 10, 'bold')).grid(sticky='w')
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
        self.wait_screen('Checking this PC', 'Agent Desk uses your current Hermes sign-in. It never asks for a password or API key.')
        self.run(lambda update, _: preflight(update), self.after_check)

    def block(self, exc):
        self.heading(exc.title, str(exc))
        actions = ttk.Frame(self.frame)
        actions.grid(sticky='w')
        if exc.action:
            label, call = exc.action
            ttk.Button(actions, text=label, command=lambda: self.safe_action(call)).pack(side='left', padx=(0, 10))
        ttk.Button(actions, text='Check again', command=self.check).pack(side='left', padx=(0, 10))
        ttk.Button(actions, text='Show details', command=self.details).pack(side='left')

    def safe_action(self, call):
        try:
            call()
        except OSError:
            messagebox.showerror('Could not open', 'Open the app from the Windows Start menu and retry.')

    def after_check(self, result):
        kind, data = result
        if kind == 'existing':
            self.heading('Open your existing desk', 'This desk already has Hermes routes. Setup will keep them and will not start new work.')
            ttk.Button(self.frame, text='Open Agent Desk', command=lambda: self.install(data)).grid(sticky='w')
        else:
            self.choose(*data)

    def choose(self, provider, models, default):
        self.heading('Choose models for Hermes', f'Signed in through {provider}. Use a preset or adjust each role. Actual thinking behavior depends on the provider.')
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
                           f' Start with your existing Hermes model ({default}).')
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
        self.wait_screen('Setting up Agent Desk', 'Creating or reconnecting your Hermes sessions, local test mailbox, and Viewer. New desks stay stopped until you start work.')
        self.run(lambda update, detail: launch_setup(plan, update, detail), self.after_install)

    def after_install(self, code):
        if code == 0 and any(line.startswith('READY:') for line in self.log):
            self.heading('Agent Desk is ready', 'The Viewer is open. For a new desk, use Start Work in the Viewer when you’re ready.')
            ttk.Button(self.frame, text='Close setup', command=self.close).grid(sticky='w')
        else:
            problem = next((s for s in reversed(self.log) if s.startswith('NOT READY')), '')
            guidance = next((s for s in reversed(self.log) if s.startswith('NEXT STEP:')), '')
            self.block(Blocked('Setup did not finish', '\n\n'.join(x for x in (problem, guidance) if x)
                               or 'Another instance may be running. Open Show details before retrying.'))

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
            self.root.destroy()


if __name__ == '__main__':
    root = tk.Tk()
    Wizard(root)
    root.mainloop()
