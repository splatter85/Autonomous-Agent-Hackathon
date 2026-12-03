"""Exercise the generated plugin from a temp Hermes home; no account, provider or real mail."""
import asyncio
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

REPO=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(REPO/'setup'),str(REPO/'runtime/ethos')]
import enroll, guided_setup as gui, intake_identity as ident, judge, start

class Fixture(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.tmp=Path(tmp.name).resolve(); self.desk=self.tmp/'desk'; self.desk.mkdir()
        (self.desk/'roles/intake').mkdir(parents=True)
        for n in ('inbox','work-orders','review-pile'): (self.desk/n).mkdir()
        ident.select_guided_profile(self.desk)
        self.sid='local-'+'7'*64; self.route='agent:main:local:dm:'+self.sid
        self.args=SimpleNamespace(desk=self.desk,dry_run=False,resume=False,role_guard=False,reuse_existing=False)
        self.e=enroll.Enrollment(self.args); self.e.profile_home=Mock(return_value=self.tmp/'profile')
        self.e.run=Mock(); self.e.note=Mock()
        self.write(self.desk/'role-bindings.json',{'roles':{'intake':dict(profile='default',session_id=self.sid,route=self.route,cwd=str(self.desk/'roles/intake'))}})
        self.write(self.desk/'current-objectives.json',{'schema':'ethos.current-objectives.v1','run':dict(enabled=True,owner_hold=False)})
        (self.desk/'inbox/data.txt').write_text('captured mail')
    def write(self,p,data): p.write_text(json.dumps(data))
    def plugin(self):
        self.e.shared_plugin()
        s=self.tmp/'profile/plugins'/self.e.guard/'__init__.py'
        key='fixture_'+self.e.shared
        spec=importlib.util.spec_from_file_location(key,s,submodule_search_locations=[str(s.parent)])
        module=importlib.util.module_from_spec(spec);sys.modules[key]=module
        spec.loader.exec_module(module)
        ctx=Mock();module.register(ctx)
        self.assertEqual(ctx.register_tool.call_count,1); self.assertEqual(ctx.register_hook.call_count,1)
        tool=ctx.register_tool.call_args.kwargs; self.assertEqual(tool['name'],tool['toolset']);self.assertEqual(tool['name'],'desk_files_'+self.e.shared)
        return tool['handler'].__self__,ctx.register_hook.call_args.args[1]
    def test_broker_really_reads_and_writes_only_this_desk(self):
        b,h=self.plugin()
        self.assertEqual(json.loads(b.execute({'op':'read','path':'inbox/data.txt'},self.sid,self.route))['text'],'captured mail')
        self.assertEqual(json.loads(b.execute({'op':'list','path':'inbox'},self.sid))['entries'],['data.txt'])
        note={'op':'write','path':'review-pile/handoff.txt','text':'review required'}
        self.assertTrue(json.loads(b.execute(note,self.sid,self.route))['written'])
        self.assertEqual((self.desk/'review-pile/handoff.txt').read_text(),'review required')
        for path in ('../outside.txt','inbox/data.txt','current-objectives.json','roles/intake/AGENTS.md'):
            with self.subTest(path=path),self.assertRaises(ValueError): b.execute(dict(note,path=path),self.sid)
        for sid,route in [('',''),('local-'+'1'*64,self.route),(self.sid,'agent:other')]:
            with self.assertRaises(ValueError):b.execute(note,sid,route)
        self.assertIsNone(h(tool_name='terminal',session_id='ordinary',conversation_id='ordinary'))
        self.assertIsNone(h(tool_name=b.name,session_id=self.sid,conversation_id=self.sid))
        for tool,ss,cc in [('terminal',self.sid,self.sid),('patch',self.sid,self.sid),('send_email',self.sid,self.sid),(b.name,'child',self.sid),(b.name,'','')]:
            self.assertIsNotNone(h(tool_name=tool,session_id=ss,conversation_id=cc))
        self.write(self.desk/'current-objectives.json',{'schema':'ethos.current-objectives.v1','run':dict(enabled=False,owner_hold=True)})
        with self.assertRaises(ValueError):b.execute(note,self.sid)
    def test_existing_generation_and_regular_chats_unchanged(self):
        b,h=self.plugin();name=self.e.guard
        self.e.run.reset_mock();self.e.shared_plugin(verify_only=True);self.e.run.assert_not_called()
        other=self.tmp/'other';other.mkdir();ident.select_guided_profile(other)
        self.assertNotEqual(ident.guard_name(other),name)
        self.assertNotEqual(enroll.Enrollment(SimpleNamespace(**(vars(self.args)|{'desk':other}))).titles['intake'],self.e.titles['intake'])
        (self.desk/ident.SHARED).write_text('{}')
        self.assertIsNone(h(tool_name='read_file',session_id='ordinary',conversation_id='ordinary'))
        self.assertIsNotNone(h(tool_name=b.name,session_id=self.sid,conversation_id=self.sid))
        with self.assertRaises(ValueError):b.execute({'op':'list','path':'inbox'},self.sid)
    def test_guard_identity_and_live_counts_required(self):
        self.plugin();path=self.tmp/'profile/plugins'/self.e.guard/'desk_files.py'
        path.write_text('changed')
        with self.assertRaises(enroll.EnrollError): self.e.shared_plugin(verify_only=True)
        row=dict(name=self.e.guard,enabled=True,tools=1,hooks=1,commands=0,error='')
        self.assertTrue(start.live_shared_guard({'plugins':[row]},None,self.e.guard))
        for update in [dict(enabled=False),dict(tools=4),dict(hooks=0),dict(error='load failed'),dict(commands=1)]:
            self.assertFalse(start.live_shared_guard({'plugins':[row|update]},None,self.e.guard))
    def test_no_profile_approval_or_context_mutations(self):
        self.e.intake_profile(); self.e.gateways()
        args=[c.args[0] for c in self.e.run.call_args_list]
        self.assertEqual(len(args),1);self.assertIn('gateway',args[0]);self.assertIn('default',args[0]);self.assertNotIn('set',args[0])
        page=Mock();klass=judge.judge_start_class(page);j=object.__new__(klass);j.desk=self.desk;j.note=Mock()
        j.load_state=Mock(side_effect=AssertionError('would run isolated profile prompt'))
        with self.assertRaises(StopIteration): j.intake_key({'intake':{'profile':'default'}}).send(None)
    def test_legacy_partial_setup_is_not_migrated(self):
        d=self.tmp/'old';(d/'.start').mkdir(parents=True);(d/'.start/progress.json').write_text('{}')
        ident.select_guided_profile(d)
        self.assertIsNone(ident.shared_key(d));self.assertNotEqual(ident.intake_profile(d),'default')
    def test_healthy_saved_desk_reopens_without_setup_or_new_messages(self):
        (self.desk/'.start/start-report.json').write_text('{}')
        import desk_modes
        probe=desk_modes.State('Hermes','verified',identity='qualified-same-desk')
        with patch.object(gui,'DESK',self.desk),patch.object(gui,'refresh_path'),patch.object(gui,'continue_plan',return_value={'saved':True}),patch.object(gui.judge,'Prerequisites') as checks,patch.object(gui.judge.guided_mailpit,'uses_compose',return_value=False),patch.object(desk_modes,'probe_harness',return_value=probe),patch.object(gui,'open_hermes_desktop',side_effect=AssertionError()):
            self.assertEqual(gui.preflight(Mock()),('enrolled-hermes',probe));checks.return_value.packages.assert_not_called()

if __name__=='__main__':unittest.main()
