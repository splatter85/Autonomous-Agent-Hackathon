"""Model-free qualification of the post-submission Codex handoff. No Desktop, sign-in, or download."""
from __future__ import annotations
import copy
import json
from contextlib import ExitStack
import os
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import MagicMock, Mock, patch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/"setup"))
import guided_codex as c
from ethos import guided_routes as routes
from ethos.native import FULL_ACCESS_PROFILE, NativeRoles, SubmissionHeld
from ethos.roles import ROUTES


def choices():
    return {r: {"provider": "openai", "model": "gpt-cheap" if r in ("intake","continuity") else "gpt-strong",
                "reasoning": "xhigh" if r == "director" else "medium"} for r in routes.ROLES}


def model(mid, *efforts):
    return {"model": mid, "supportedReasoningEfforts": [{"reasoningEffort": e} for e in efforts]}


class CodexWizardTests(unittest.TestCase):
    def setUp(self):
        self.st = ExitStack()
        self.addCleanup(self.st.close)
        self.dir = Path(self.st.enter_context(tempfile.TemporaryDirectory())).resolve()
        root = self.dir/"extracted"/"codex"
        root.mkdir(parents=True)
        self.root = root
        self.home = root / routes.COORD
        for x, y, z in ((c, "PROJECT", root), (c.judge, "ROOT", root), (c.judge, "JUDGE_HOME", self.home),
                         (c.judge, "RUNTIME", self.home/"desk")):
            self.st.enter_context(patch.object(x, y, z))
        self.st.enter_context(patch.object(c.native, "find_cli", return_value=("C:/test/codex.exe", "1.33")))
        self.server = MagicMock()
        self.st.enter_context(patch.object(c, "AppServer", return_value=self.server))
        self.project = {"id": "native-p1", "roots": [{"path": str(root)}]}
        self.methods = {"account/read": {"account":{"type":"chatgpt", "email":"do_not_return"}},
                        "model/list": {"data":[model("gpt-cheap","medium"),model("gpt-strong","medium","xhigh")]},
                        "project/list":{"data":[self.project]}, "project/read":{"project":self.project}}
        self.server.request.side_effect=lambda method, params, **_: self.methods[method]
        self.mail = types.SimpleNamespace(ensure_mailpit=Mock(), MailpitError=ValueError)
        self.st.enter_context(patch.object(c, "_sibling", return_value=self.mail))

    def test_discover_readonly_and_private(self):
        result = c.discover()
        self.assertFalse(result["issues"])
        self.assertEqual(result["project_id"],"native-p1")
        self.assertEqual(result["models"]["gpt-strong"], ["medium","xhigh"])
        self.assertNotIn("do_not_return",str(result))
        self.assertFalse(self.home.exists())
        self.assertEqual([x.args[0] for x in self.server.request.call_args_list], list(self.methods))
        self.server.close.assert_called_once()

    def test_other_project_or_ambiguous_registration_is_not_accepted(self):
        for rr in ([{"id":"other","roots":[{"path":str(self.root.parent)}]}], [self.project,self.project]):
            self.methods["project/list"] = {"data":rr}
            found = c.discover()
            self.assertIsNone(found["project_id"])
            self.assertIn(str(self.root), found["issues"][0])
        self.methods["project/list"]={"data":[self.project]}
        self.methods["project/read"]={"project":{"id":"other","roots":self.project["roots"]}}
        self.assertIsNone(c.discover()["project_id"])

    def test_no_sign_in_no_model_fallback_no_start(self):
        self.methods["account/read"] = {"account": {"type":"apiKey"}}
        res = c.prepare(choices())
        self.assertFalse(res["ready"])
        self.assertFalse(res["enrolled"])
        self.assertIn("sign in",res["message"])
        self.assertNotIn("READY TO HAND OFF",Path(res["prompt_path"]).read_text())
        self.assertIsNone(routes.read(self.root))
        self.mail.ensure_mailpit.assert_not_called()

    def test_changed_or_unsupported_route_blocks_before_install(self):
        val=choices(); val["intake"]["reasoning"]="ultra"
        self.assertIn("not available",c.prepare(val)["message"])
        self.assertFalse(self.home.exists())
        val=choices(); val["worker"]["provider"]="not_codex"
        self.assertFalse(c.prepare(val)["ready"])
        self.mail.ensure_mailpit.assert_not_called()

    def test_handoff_and_native_enrollment_read_the_same_plan(self):
        val=choices()
        with patch.dict(ROUTES, clear=False):
            res=c.prepare(val)
            self.assertTrue(res["ready"],res)
            self.assertFalse(res["enrolled"] or res["started"])
            self.assertFalse((self.home/"desk/native-roles.json").exists())
            for role, row in val.items():
                self.assertIn(f"{role}: {row['model']}, {row['reasoning']}", res["prompt"])
            self.assertEqual(routes.read(self.root), val)
            self.assertTrue(c.prepare(val)["ready"])
            obj=NativeRoles(self.root, self.home/"desk","unused","native-p1",None)
            self.assertTrue(obj.guided)
            self.assertEqual(ROUTES,routes.validate(val))
            self.assertEqual(obj._config("director")["model_reasoning_effort"],"xhigh")
            self.assertFalse(obj._config("intake")["features"]["shell_tool"])
            obj.server.close()
            next_val=copy.deepcopy(val);next_val["worker"]=val["intake"]
            self.assertFalse(c.prepare(next_val)["ready"])
            self.assertEqual(routes.read(self.root),val)

    def test_existing_work_no_changes(self):
        activity=self.home/"desk/native-roles.json";activity.parent.mkdir(parents=True);activity.write_text("{}")
        got=c.prepare(choices())
        self.assertEqual(got["stage"],"existing_desk")
        self.assertIsNone(got["prompt_path"])
        self.assertFalse((self.home/routes.FILE).exists())
        self.mail.ensure_mailpit.assert_not_called()
        self.server.start.assert_not_called()

    def test_mailpit_fails_closed_and_prompt_not_ready(self):
        self.mail.ensure_mailpit.side_effect=ValueError("No verified archive.")
        got=c.prepare(choices())
        self.assertFalse(got["ready"])
        self.assertIn("No verified archive",got["message"])
        self.assertIsNone(routes.read(self.root))

    def mock_native_full_routes(self, permission, *, omitted_intake=False, intake_environment=(), allowed=True):
        from ethos import native
        runtime = self.home / "desk"
        obj = NativeRoles(self.root, runtime, "unused", "native-p1", None, permissions=permission)
        self.st.enter_context(patch.object(native.subprocess, "run", return_value=types.SimpleNamespace(stdout="codex-cli 1.0")))
        obj._configured_mcp_names = Mock(return_value={"must-not-start-for-intake"})
        obj.refresh = Mock(return_value={"status":"idle", "active_turn":None, "environment_selection":"none"})
        obj.server = MagicMock()
        threads = iter(routes.ROLES)
        binding = {}

        def rpc(method, params, **_):
            if method == "permissionProfile/list":
                return {"data":[{"id":FULL_ACCESS_PROFILE, "allowed":allowed}]}
            if method == "model/list":
                return {"data":[model(row["model"], row["effort"]) for row in ROUTES.values()]}
            if method in {"thread/start", "thread/resume"}:
                role = next(threads) if method == "thread/start" else params["threadId"].removeprefix("native-")
                info = {"id":"native-"+role, "projectId":"native-p1", "cwd":str(self.root)}
                if not omitted_intake or role != "intake":
                    info["environments"] = []
                binding[role] = {**info, "environments":list(intake_environment) if role == "intake" else []}
                sandbox = ("dangerFullAccess" if params.get("permissions") == FULL_ACCESS_PROFILE else
                           "workspaceWrite" if params.get("permissions") == ":workspace" else "readOnly")
                response = {"thread":info, "cwd":str(self.root), "model":ROUTES[role]["model"], "modelProvider":"openai",
                            "reasoningEffort":ROUTES[role]["effort"], "sandbox":{"type":sandbox},
                            "approvalPolicy":"on-request", "approvalsReviewer":"user"}
                if "permissions" in params:
                    response["activePermissionProfile"] = {"id":params["permissions"]}
                return response
            if method == "thread/read":
                return {"thread":binding[params["threadId"].removeprefix("native-")]}
            if method == "thread/name/set":
                return {}
            return self.methods[method]
        obj.server.request.side_effect = rpc
        return obj

    def test_full_applies_to_three_native_roles_and_keeps_intake_scoped(self):
        from ethos.roles import enrollment
        obj = self.mock_native_full_routes(FULL_ACCESS_PROFILE, omitted_intake=True)
        sessions = obj.start()
        start = [call.args[1] for call in obj.server.request.call_args_list if call.args[0] == "thread/start"]
        worker, director, continuity, intake = start
        for params in (worker, director, continuity):
            self.assertEqual(params["permissions"],FULL_ACCESS_PROFILE)
            self.assertNotIn("environments",params)
            self.assertNotIn("features",params["config"])
        self.assertNotIn("take on authorized repair work",continuity["developerInstructions"])
        self.assertIn("Do not act as the Director",continuity["developerInstructions"])
        self.assertNotIn("ethos_write",[tool["name"] for tool in continuity["dynamicTools"]])
        note = enrollment(self.root, self.home/"desk", "continuity",
                          {r:v["id"] for r,v in sessions.items()}, sessions["continuity"])
        self.assertIn("normal native tools only to inspect", note)
        self.assertNotIn("Use only offered scoped functions", note)
        self.assertNotIn("permissions",intake)
        self.assertEqual((intake["sandbox"],intake["environments"]),("read-only",[]))
        self.assertEqual(intake["config"]["mcp_servers"],{"must-not-start-for-intake":{"enabled":False}})
        self.assertTrue(all(v is False for v in intake["config"]["features"].values()))
        self.assertIn("ethos_write",[tool["name"] for tool in intake["dynamicTools"]])
        for role in ("worker","director","continuity"):
            self.assertEqual(sessions[role]["access"]["sandbox"],"dangerFullAccess")
        self.assertEqual(sessions["intake"]["access"]["environment_selection"],"none")
        self.assertEqual(obj.data["permission_selection"]["native_roles"],["worker","director","continuity"])
        names = [call.args[0] for call in obj.server.request.call_args_list]
        self.assertLess(names.index("permissionProfile/list"),names.index("thread/start"))
        self.assertIn("thread/read", names)
        self.assertNotIn("turn/start", names)

    def test_full_mode_turns_keep_normal_continuity_and_pin_intake_environment(self):
        obj = self.mock_native_full_routes(FULL_ACCESS_PROFILE)
        obj.start()
        obj.server.request.side_effect = None
        obj.server.request.return_value = {"turn":{"id":"local-turn","status":"inProgress"}}
        obj.refresh.side_effect = lambda role: dict(obj.views[role])
        initial = {"status":"idle", "approval_open":False, "queue_supported":True, "queue_id":None,
                   "active_turn":None, "environment_selection":"none"}
        obj.views["continuity"].update(initial)
        obj.views["intake"].update({**initial, "environment_selection":None})
        obj.submit("continuity","Observe progress","demo-c",sender="monitor")
        match = [x.args[1] for x in obj.server.request.call_args_list if x.args[0] == "turn/start"]
        self.assertEqual(len(match),1)
        self.assertNotIn("environments",match[0])
        with self.assertRaisesRegex(SubmissionHeld,"isolation is unverified"):
            obj.submit("intake","Review the local fixture","demo-i",sender="monitor")
        obj.views["intake"]["environment_selection"] = "none"
        obj.submit("intake","Review the local fixture","demo-i",sender="monitor")
        match = [x.args[1] for x in obj.server.request.call_args_list if x.args[0] == "turn/start"]
        self.assertEqual(len(match),2)
        self.assertEqual(match[-1]["environments"],[])

    def test_full_refuses_invalid_permission_profile_before_any_native_thread(self):
        obj = self.mock_native_full_routes(FULL_ACCESS_PROFILE, allowed=False)
        with self.assertRaisesRegex(RuntimeError,"did not confirm"):
            obj.start()
        self.assertNotIn("thread/start",[x.args[0] for x in obj.server.request.call_args_list])
        self.assertFalse(obj.path.exists())

    def test_full_intake_rejects_selected_or_unknown_environment(self):
        obj = self.mock_native_full_routes(FULL_ACCESS_PROFILE, omitted_intake=True,
                                          intake_environment=({"environmentId":"unexpected"},))
        with self.assertRaisesRegex(RuntimeError,"Intake did not confirm no"):
            obj.start()
        self.assertNotIn("intake",obj.sessions)
        self.assertEqual(obj.data["creating"],"intake")
        self.assertNotIn("turn/start",[x.args[0] for x in obj.server.request.call_args_list])
        obj.views["intake"]["environment_selection"] = None
        self.assertIn("unverified", obj.submission_hold("intake"))

    def test_standard_workspace_does_not_depend_on_optional_permission_list(self):
        obj = self.mock_native_full_routes(":workspace")
        sessions = obj.start()
        self.assertNotIn("permissionProfile/list",[x.args[0] for x in obj.server.request.call_args_list])
        self.assertEqual(sessions["continuity"]["access"]["sandbox"],"readOnly")
        self.assertEqual(sessions["intake"]["access"]["sandbox"],"readOnly")

    def test_saved_legacy_or_scoped_desk_is_never_promoted_by_full(self):
        obj = self.mock_native_full_routes(":workspace")
        obj.start()
        before = obj.path.read_bytes()
        def reopen(permission):
            return NativeRoles(self.root, self.home/"desk", "unused", "native-p1", None, permissions=permission)
        with self.assertRaisesRegex(ValueError,"permission selection differs"):
            reopen(FULL_ACCESS_PROFILE)
        self.assertEqual(before,obj.path.read_bytes())
        legacy = json.loads(before)
        legacy.pop("permission_selection")
        obj.path.write_text(json.dumps(legacy))
        before = obj.path.read_bytes()
        with self.assertRaisesRegex(ValueError,"older desk"):
            reopen(FULL_ACCESS_PROFILE)
        self.assertFalse(reopen(":workspace")._uses_native_tools("continuity"))
        self.assertEqual(before,obj.path.read_bytes())

    def test_full_resume_checks_saved_shape_and_preserves_identity(self):
        obj = self.mock_native_full_routes(FULL_ACCESS_PROFILE)
        first = {r:v["id"] for r,v in obj.start().items()}
        obj2 = self.mock_native_full_routes(FULL_ACCESS_PROFILE)
        self.assertEqual({r:v["id"] for r,v in obj2.start(existing_only=True).items()},first)
        calls = [call.args[0] for call in obj2.server.request.call_args_list]
        self.assertEqual(calls.count("thread/resume"),4)
        self.assertNotIn("thread/start",calls)
        saved = json.loads(obj2.path.read_bytes())
        saved["sessions"]["continuity"]["access"]["sandbox"] = "readOnly"
        obj2.path.write_text(json.dumps(saved))
        before = obj2.path.read_bytes()
        with self.assertRaisesRegex(ValueError,"Saved permission readback differs for continuity"):
            NativeRoles(self.root, self.home/"desk", "unused", "native-p1", None, permissions=FULL_ACCESS_PROFILE)
        self.assertEqual(before,obj2.path.read_bytes())

    def test_mailpit_receipt_refuses_stale_process_and_foreign_ports_before_connecting(self):
        from tools import guided_native
        desk=self.home/"desk"; desk.mkdir(parents=True)
        with patch.object(guided_native,"process_started",return_value=55):
            c.judge.note_mailpit(4242,28025,21125)
            with patch.object(guided_native,"owns_loopback_ports",return_value=True) as owns:
                self.assertEqual(c.judge.verify_mailpit_receipt(28025,21125)["pid"],4242)
                owns.assert_called_with(4242,(28025,21125))
                with self.assertRaisesRegex(ValueError,'Dedicated Mailpit'):
                    c.judge.verify_mailpit_receipt(28026,21125)
            with (patch.object(guided_native,"owns_loopback_ports",return_value=False),
                  patch.object(c.judge.http.client,"HTTPConnection") as connect):
                with self.assertRaisesRegex(ValueError,'Dedicated Mailpit'):
                    c.judge.check_mailpit(28025,21125)
                connect.assert_not_called()
        with (patch.object(guided_native,"process_started",return_value=71),
              patch.object(guided_native,"owns_loopback_ports",return_value=True)):
            with self.assertRaisesRegex(ValueError,'Dedicated Mailpit'):
                c.judge.verify_mailpit_receipt(28025,21125)

    def test_mailpit_receipt_does_not_accept_copied_desk(self):
        from tools import guided_native
        (self.home/"desk").mkdir(parents=True)
        with (patch.object(guided_native,"process_started",return_value=55),
              patch.object(guided_native,"owns_loopback_ports",return_value=True)):
            c.judge.note_mailpit(4242,28025,21125)
            other=self.dir/"copy"/"codex"
            new_home=other/routes.COORD
            (new_home/"desk").mkdir(parents=True)
            name=c.judge.MAIL_PIT_RECORD_FILE
            (new_home/name).write_bytes((self.home/name).read_bytes())
            with (patch.object(c.judge,"ROOT",other), patch.object(c.judge,"JUDGE_HOME",new_home),
                  patch.object(c.judge,"RUNTIME",new_home/"desk")):
                with self.assertRaisesRegex(ValueError,'Dedicated Mailpit'):
                    c.judge.verify_mailpit_receipt(28025,21125)

    def test_native_start_holds_before_session_if_mailpit_check_fails(self):
        with (patch.object(c.judge,"check_mailpit",side_effect=ValueError("wrong listener")),
              patch.object(c.judge,"setup") as setup,
              patch.object(c.judge,"Desk") as desk,
              patch.object(c.judge.sys,"stderr")):
            self.assertEqual(c.judge.main(["--start","--project","native-p1","--permissions",":sample"]),2)
            setup.assert_not_called()
            desk.assert_not_called()

    def test_pagination_cycles(self):
        server=Mock();server.request.return_value={"data":[],"nextCursor":"repeats"}
        with self.assertRaisesRegex(ValueError,"incomplete"):
            list(c._rows(server, "model/list", {}))

    def test_gui_open_is_supported_cli_command_not_project_creation_or_login(self):
        with (patch.object(c.native, "appx_executables",return_value=["installed"]),
              patch.object(c.subprocess, "run",return_value=types.SimpleNamespace(returncode=0, stdout="codex app [PATH]")),
              patch.object(c.subprocess, "Popen") as pop):
            self.assertIn("retry",c.open_project_folder())
            self.assertEqual(pop.call_args.args[0],["C:/test/codex.exe","app",str(self.root)])
            self.assertFalse(self.home.exists())

    def test_enrollment_checks_same_sign_in_and_exact_project_again(self):
        device = types.SimpleNamespace(repo=self.root, project_id="native-p1", server=self.server,
                                       _same_path=NativeRoles._same_path)
        NativeRoles._check_guided_host(device, self.project)
        self.methods["account/read"]={"account":{"type":"apiKey"}}
        with self.assertRaisesRegex(RuntimeError, "ChatGPT"):
            NativeRoles._check_guided_host(device,self.project)
        with self.assertRaisesRegex(RuntimeError, "single-folder"):
            NativeRoles._check_guided_host(device,{"id":"native-p1","roots":[{"path":str(self.root)},{"path":str(self.dir)}]})
        self.assertNotIn("thread/start",[x.args[0] for x in self.server.request.call_args_list])

    def test_native_registration_idempotent_and_no_sessions(self):
        self.methods["project/list"] = {"data":[]}
        def rpc(method, params, **unused):
            if method == "project/create":
                self.assertEqual(params["roots"], [{"path":str(self.root)}])
                self.assertEqual(len(params["idempotencyKey"]),36)
                self.methods["project/list"] = {"data":[self.project]}
                return {"project":self.project}
            return self.methods[method]
        self.server.request.side_effect = rpc
        self.assertEqual(c.register_project_folder(), "native-p1")
        self.assertEqual(c.register_project_folder(), "native-p1")
        calls=[h.args[0] for h in self.server.request.call_args_list]
        self.assertEqual(calls.count("project/create"),1)
        self.assertEqual(set(calls),{"account/read","project/read","project/list","project/create"})
        self.assertFalse(self.home.exists())

    def test_native_registration_lost_ack_only_reads(self):
        self.methods["project/list"]={"data":[]}
        def rpc(method, params, **unused):
            if method=="project/create":
                self.methods["project/list"]={"data":[self.project]}
                raise RuntimeError("unknown delivery")
            return self.methods[method]
        self.server.request.side_effect=rpc
        self.assertEqual(c.register_project_folder(),"native-p1")
        self.assertEqual(sum(x.args[0] == "project/create" for x in self.server.request.call_args_list),1)

    def test_native_registration_will_not_hijack_shared_project(self):
        self.methods["project/list"]={"data":[{"id":"shared","roots":[{"path":str(self.root)},{"path":str(self.dir)}]}]}
        with self.assertRaisesRegex(ValueError, "shared"):
            c.register_project_folder()
        self.assertIsNone(c.discover()["project_id"])
        self.assertNotIn("project/create", [x.args[0] for x in self.server.request.call_args_list])

    def test_missing_native_or_wrong_version_offers_next_step(self):
        with patch.dict(os.environ, {"AGENTWARE_CODEX_EXE":"not-valid-codex.exe"}):
            # Original function from the vendored file without the per-test find_cli mock.
            raw = __import__("importlib").util.spec_from_file_location("test_codex_native", ROOT/"codex/tools/guided_native.py")
            mod=__import__("importlib").util.module_from_spec(raw); raw.loader.exec_module(mod)
            with self.assertRaisesRegex(ValueError,"Correct or unset"):
                mod.find_cli()


if __name__ == "__main__":
    unittest.main()
