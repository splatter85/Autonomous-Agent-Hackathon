"""PS-02 prerequisite matrix from an exact guided ZIP on a prepared Windows host.

Usage: python -B tests/test_ps02_clean_process.py PATH-TO-ZIP FULL-COMMIT

The archive is verified first. Real Windows batch entry points run in a limited
environment; synthetic adapter boundaries run in a fresh Python process. Never
launches a real harness, Desktop, Docker daemon, mail transport, or work.
"""
from __future__ import annotations

import json
from pathlib import Path
import os
import subprocess
import sys
import tempfile
from zipfile import ZipFile


SCRIPT = r'''
import faulthandler
import json
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace as Row
from unittest.mock import AsyncMock, Mock, patch
faulthandler.dump_traceback_later(12)
sys.path.insert(0, str(Path.cwd()/'setup'))
import guided_setup as g
import guided_codex as c

root=Path.cwd()
assert g.judge.REPO.resolve()==root and c.PROJECT.resolve()==root/'codex'
assert not list(root.glob('**/.agentware'))
results=[]

def hermes_case(label, *, docker=None, image=True, version=None, gateway=0, live=None,
                expected=None, app_present=False, dependencies=True, saved=False, authenticated=True):
    calls=[]
    probes=[]
    catalog=dict(provider='fixture', model='fixture/model', providers=[
        dict(slug='fixture', authenticated=authenticated, models=['fixture/model'],
             capabilities={'fixture/model':dict(reasoning=False)})])
    plan={r:dict(provider='fixture', model='fixture/model', reasoning='none') for r in g.ROLES}

    def where(name):
        return {'docker':'fixture-docker.exe' if docker is not None else None,
                'hermes':'fixture-hermes.exe' if version is not None else None}.get(name)

    def run(args,**options):
        cmd=tuple(args)
        calls.append(cmd)
        if cmd[0]=='docker' and cmd[1]=='info':
            return Row(returncode=docker, stdout='29.10.1' if docker==0 else '', stderr='engine is stopped' if docker else '')
        if cmd[0]=='docker' and cmd[1:3]==('image','inspect'):
            return Row(returncode=0 if image else 1, stdout='',stderr='')
        if cmd==('fixture-hermes.exe','--version'):
            return Row(returncode=0,stdout=f'Hermes Agent v{version}',stderr='')
        if cmd==('fixture-hermes.exe','-p','default','gateway','ensure','--json'):
            return Row(returncode=gateway,stdout='',stderr='')
        if cmd[1:4]==('-m','pip','--disable-pip-version-check'):
            return Row(returncode=12,stdout='',stderr='fixture offline')
        raise AssertionError(f'Unexpected process request: {cmd!r}')

    base=g.judge.Prerequisites
    def probe(name):
        probes.append(name)
        return live
    def prerequisites(args, *, run):
        return base(args,run=run,which=where,gateway_probe=probe)

    def packages(*, install):
        assert not install
        if not dependencies:
            raise g.judge.bootstrap.SetupError('Python packages','fixture offline','Check network')
        return 'fixture packages'

    def fixture_async(coro):
        try:
            coro.send(None)
        except StopIteration as done:
            return done.value
        finally:
            coro.close()
        raise AssertionError('The synthetic catalog attempted a real async operation.')

    legacy = label.startswith('legacy Compose')
    blocked=None
    with (patch.object(g,'DESK',root/'synthetic-hermes-desk'),
          patch.object(g.judge.guided_mailpit,'uses_compose',return_value=legacy),
          patch.object(g,'refresh_path'),
          patch.object(g,'silent_run',side_effect=run),
          patch.object(g.judge,'Prerequisites',side_effect=prerequisites),
          patch.object(g.judge.bootstrap,'check_packages',side_effect=packages),
          patch.object(g,'continue_plan',return_value=plan if saved else None),
          patch.object(g,'open_hermes_desktop',return_value=app_present) as launch,
          patch.object(g,'docker_desktop',return_value=Path('fixture-docker.exe') if app_present else None),
          patch.object(g.shutil,'which',side_effect=where),
          patch.object(g.asyncio,'run',side_effect=fixture_async),
          patch.object(g,'catalog_rpc',AsyncMock(return_value=catalog)) as read_models):
        try:
            state,data=g.preflight(lambda s: None)
        except g.Blocked as error:
            blocked=error
            state=None
        if expected is not None:
            assert blocked is not None and blocked.title==expected[0],(label, blocked)
            title,text=expected
            for fragment in text:
                assert fragment in str(blocked) or (blocked.action and fragment==blocked.action[0]),(label, fragment, blocked)
        elif saved:
            assert state=='existing' and data==plan and not read_models.await_count
        else:
            assert state=='choose' and data==('fixture',{'fixture/model':('none',)},'fixture/model')
        if not launch.call_count:
            assert not read_models.await_count and probes==[]
        elif gateway:
            assert probes==[] and not read_models.await_count
        else:
            assert probes==['default']
    if not legacy:
        assert not any(call[0] == 'docker' for call in calls), calls
    results.append(label)

hermes_case('legacy Compose missing Docker', expected=('Docker is not ready',('not on PATH','Get Docker Desktop')))
hermes_case('legacy Compose installed Docker stopped',docker=1,app_present=True,
            expected=('Docker is not ready',('engine is stopped','Open Docker Desktop')))
hermes_case('fresh Hermes absent without Docker',
            expected=('Hermes is not ready',('hermes command is not on PATH','Get Hermes')))
hermes_case('Hermes too old',docker=0,version='0.23.3',
            expected=('Hermes is not ready',('0.23.3','--allow-other-hermes')))
hermes_case('pinned Python dependency install fails',docker=0,version='0.23.4',dependencies=False,
            expected=('Python dependencies are not ready',('could not install','Check again')))
hermes_case('supported Hermes installed, gateway fails',docker=0,version='0.23.4',gateway=1,
            expected=('Hermes did not start',('did not finish','Open Hermes')))
hermes_case('newer Hermes accepted, actual gateway missing',docker=0,version='0.23.5',live='fixture websocket unreachable',
            expected=('Hermes did not start',('fixture websocket unreachable',)))
hermes_case('newer Hermes accepted, no Mailpit image yet, actual gateway answers',docker=0,version='0.23.5',image=False)
hermes_case('Hermes provider not signed in',docker=0,version='0.23.5',authenticated=False,
            expected=('Set up Hermes sign-in',('not signed in',)))
hermes_case('repeat keeps selected model plan',docker=0,version='0.23.5',saved=True)

exe=root/'fixture native appx'/'app/resources/codex.exe'
exe.parent.mkdir(parents=True); exe.touch()
with (patch.object(c.native,'appx_executables',return_value=[str(exe)]),
      patch.object(c.native.os,'get_exec_path',return_value=[]),
      patch.object(c.native,'_managed_standalone',return_value=iter(())),
      patch.dict(c.native.os.environ, {'CODEX_INSTALL_DIR':''}),
      patch.object(c.native.subprocess,'run',return_value=Row(stdout='codex-cli 0.171.0-alpha.13.2')) as process):
    assert c.native.find_cli()==(str(exe),'0.171.0-alpha.13.2')
    assert process.call_args.args[0]==[str(exe),'--version']
results.append('registered native Codex CLI off PATH')

project={'id':'fixture-project','roots':[{'path':str(c.PROJECT)}]}
choices={role:dict(provider='openai',model='fixture-model',reasoning='medium') for role in c.guided_routes.ROLES}
class OfflineMailpit(Exception):
    pass
net=Mock(side_effect=OfflineMailpit('fixture portable Mailpit unavailable offline'))
def request(method, args, timeout):
    if method=='account/read':
        assert args=={'refreshToken':False}
        return {'account':{'type':'chatgpt'}}
    if method=='model/list':
        return {'data':[{'model':'fixture-model','supportedReasoningEfforts':[{'reasoningEffort':'medium'}]}]}
    if method=='project/list':
        return {'data':projects}
    if method=='project/read':
        assert args=={'projectId':project['id']}
        return {'project':project}
    raise AssertionError('Unexpected native activity: '+method)

server=Mock()
server.request.side_effect=request
projects=[]
with (patch.object(c.native,'find_cli',return_value=(str(exe),'0.171.0-alpha.13.2')),
      patch.object(c,'AppServer',return_value=server),
      patch.object(c,'_sibling',return_value=Row(ensure_mailpit=net, MailpitError=OfflineMailpit)) as module):
    found=c.discover()
    assert not found['project_id'] and found['signed_in']
    assert 'exact folder' in ' '.join(found['issues']).lower()
    assert not net.called and not list(root.glob('**/.agentware'))
    projects.append(project)
    assert c.discover()['project_id']==project['id']
    outcome=c.prepare(choices)
    assert not outcome['ready'] and not outcome['enrolled'] and not outcome['started'],outcome
    assert 'fixture portable Mailpit unavailable offline' in str(outcome),outcome
    assert c.guided_routes.read(c.PROJECT) is None
    assert module.call_args.args[1]==root/'setup/guided_mailpit.py'
results += ['Codex exact project missing then confirmed (read-only RPC)',
            'Codex offline portable Mailpit fails closed; no role plan or enrollment']

print(json.dumps(results))
'''


def verify(artifact: Path, commit: str):
    repo = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(repo / 'tools'))
    import build_guided_release
    return build_guided_release.verify(artifact, commit)


def run(artifact: Path, commit: str):
    if os.name != 'nt':
        raise SystemExit('Run this matrix on Windows; a Linux subprocess cannot qualify the .cmd branches.')
    receipt = verify(artifact, commit)
    with tempfile.TemporaryDirectory(prefix='Agent Desk PS02 ') as scratch:
        home = Path(scratch) / 'blank simulated home'
        app = Path(scratch) / 'Extracted Agent Desk With Spaces'
        home.mkdir()
        with ZipFile(artifact) as archive:
            archive.extractall(app)
        system = Path(os.environ['SystemRoot'])
        env = {'SYSTEMROOT':str(system), 'WINDIR':str(system), 'COMSPEC':str(system / 'System32/cmd.exe'),
               'PATH':os.pathsep.join([str(system / 'System32'), str(system)]), 'PATHEXT':'.EXE;.COM;.CMD;.BAT',
               'TEMP':str(home), 'TMP':str(home), 'USERPROFILE':str(home), 'HOME':str(home),
               'APPDATA':str(home/'Roaming'), 'LOCALAPPDATA':str(home/'Local'), 'PYTHONUTF8':'1',
               'PROGRAMFILES':str(home/'Programs'), 'PROGRAMFILES(X86)':str(home/'Programs86')}
        checks=[]
        for batch, option, fragments in (
            ('Setup.cmd','--dry-run',('SETUP FAILED at step','no 64-bit Python','python.org')),
            ('Start Agent Desk (Hermes).cmd','--no-prompt',('NOT READY at','no 64-bit Python','python.org')),
        ):
            # Explicit flags avoid invoking the missing-Python GUI popup on the real desktop.
            p=subprocess.run([env['COMSPEC'],'/d','/c','call',batch,option], cwd=app, env=env,
                             stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=20)
            assert p.returncode==1 and all(fragment in p.stdout for fragment in fragments),(batch,p.returncode,p.stdout,p.stderr)
            checks.append(batch+' in missing-Python cli mode')
        gui_probe = [env['COMSPEC'], '/d', '/c', 'call',
                     'Start Agent Desk (Hermes).cmd', '--check-guided-runtime']
        missing = subprocess.run(gui_probe, cwd=app, env=env, stdin=subprocess.DEVNULL,
                                 capture_output=True, text=True, timeout=20)
        assert missing.returncode == 1 and 'GUI runtime missing' in missing.stdout, missing
        checks.append('guided bootstrap identifies missing Python/Tk without launching a window')
        # Add only the matrix interpreter to PATH; keep the temporary fake home.
        # No binary is moved and no wizard is opened.
        gui_env = dict(env, PATH=str(Path(sys.executable).parent) + os.pathsep + env['PATH'])
        present = subprocess.run(gui_probe, cwd=app, env=gui_env, stdin=subprocess.DEVNULL,
                                 capture_output=True, text=True, timeout=20)
        assert present.returncode == 0 and 'GUI runtime ready' in present.stdout, present
        checks.append('guided bootstrap detects usable Python/Tk and pythonw together')
        fixture=Path(scratch)/'synthetic_boundaries.py'
        fixture.write_text(SCRIPT,encoding='utf8')
        try:
            process=subprocess.run([sys.executable,'-B','-I','-u',str(fixture)], stdin=subprocess.DEVNULL,
                                   cwd=app,env=env,capture_output=True,text=True,timeout=20)
        except subprocess.TimeoutExpired as exc:
            detail=exc.stderr or ''
            if isinstance(detail,bytes):
                detail=detail.decode('utf8','replace')
            raise SystemExit('Synthetic child timed out: '+detail) from None
        if process.returncode:
            raise SystemExit(process.stderr or process.stdout)
        checks.extend(json.loads(process.stdout))
    return {**receipt,'verifiedPrerequisiteCases':checks,
            'scope':'real extracted ZIP and Windows command routing; synthetic harness/process/RPC boundaries',
            'cleanWindowsUserOrVm':False,'nativeWorkOr20MinuteSoak':False}


if __name__=='__main__':
    if len(sys.argv)!=3:
        sys.exit(__doc__)
    print(json.dumps(run(Path(sys.argv[1]),sys.argv[2]),indent=2))
