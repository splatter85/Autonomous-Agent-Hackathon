"""Optional native Hermes check. Argument is the pinned Hermes source directory, not a user's Hermes home.
Run with that checkout's Python. Uses an empty per-test profile; no gateway server, login, model call, or real email.
"""
import json, os, sys, tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

def main(hermes_source):
    repo=Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory(prefix='desk-proof-') as scratch:
        tmp=Path(scratch).resolve()
        home,desk=tmp/'home',tmp/'desk'
        home.mkdir();desk.mkdir()
        os.environ.update(HERMES_HOME=str(home),PYTHONDONTWRITEBYTECODE='1',HF_HUB_OFFLINE='1')
        sys.path[:0]=[str(repo/'setup'),str(repo/'runtime/ethos'),str(hermes_source)]
        import enroll,intake_identity as ident
        ident.select_guided_profile(desk)
        e=enroll.Enrollment(SimpleNamespace(desk=desk,dry_run=False,resume=False,role_guard=False))
        e.profile_home=Mock(return_value=home);e.run=Mock();e.note=Mock()
        e.shared_plugin()
        (home/'config.yaml').write_text("plugins:\n  enabled:\n    - "+e.guard+"\n",encoding='utf-8')
        from hermes_constants import get_hermes_home
        assert get_hermes_home().resolve()==home
        from hermes_cli import plugins
        from tools.registry import registry
        from tools.approval_context import set_current_observability_context,reset_current_observability_context
        from gateway.session_policy import _resolve_toolsets
        from hermes_cli.config import load_config
        from toolsets import resolve_toolset
        manager=plugins.get_plugin_manager()
        manager.discover_and_load()
        row=next(r for r in manager.list_plugins() if r['name']==e.guard)
        assert not row.get('error') and row.get('enabled') is True and row.get('hooks')==1 and row.get('tools')==1,row
        name='desk_files_'+e.shared
        entry=registry.get_entry(name,scope=manager.scope_key)
        assert entry is not None, name
        def row_id():return 'local-'+'7'*64
        sid=row_id();route='agent:main:local:dm:'+sid
        (desk/'roles/intake').mkdir(parents=True);(desk/'inbox').mkdir();(desk/'review-pile').mkdir()
        (desk/'role-bindings.json').write_text(json.dumps({'roles':{'intake':dict(session_id=sid,profile='default',route=route,cwd=str(desk/'roles/intake'))}}))
        (desk/'current-objectives.json').write_text(json.dumps({'schema':'ethos.current-objectives.v1','run':dict(enabled=True,owner_hold=False)}))
        (desk/'inbox/message.txt').write_text('native read OK')
        unresolved=_resolve_toolsets(dict(toolsets=[name]),load_config(), 'cli',False)
        # Native SessionPolicy returns the enabled toolset names and explicitness metadata.
        groups=unresolved[0] if isinstance(unresolved,tuple) else unresolved
        names={t for g in groups for t in resolve_toolset(g)}
        assert names=={name}, (groups,names)
        denied=json.loads(entry.handler(dict(op='read',path='inbox/message.txt')))
        assert 'error' in denied
        tokens=set_current_observability_context(session_id=sid)
        try:
            assert json.loads(entry.handler(dict(op='read',path='inbox/message.txt')))['text']=='native read OK'
            assert json.loads(entry.handler(dict(op='write',path='review-pile/native.txt',text='native write OK')))['written']
            assert (desk/'review-pile/native.txt').read_text()=='native write OK'
            assert 'error' in json.loads(entry.handler(dict(op='write',path='../outside.txt',text='not allowed')))
        finally:
            reset_current_observability_context(tokens)
        print('PASS: native Hermes plugin loader + session toolset resolve + authenticated handler read/write; unknown identity and outside write refused. No sign-in or model call.')
if __name__=='__main__':
    main(Path(sys.argv[1]).resolve())
