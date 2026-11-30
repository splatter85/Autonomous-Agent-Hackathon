"""Isolated SIM app shell tests. No user app, ordinary browser or sign-in is opened."""
from contextlib import contextmanager, nullcontext
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import json
import os
import sys
from unittest import TestCase
from unittest.mock import Mock, patch

import sim_windows as win
import standalone_sim as sim


class OwnedWindowsTests(TestCase):
    def owned_app(self, mode="sim", *, can_attach=True, brand=True):
        api = Mock()
        api.area.return_value = (0, 0, 1280, 672)
        api.job.return_value = 14
        api.find.return_value = 902
        api.assign.return_value = can_attach
        api.brand.return_value = brand
        proc = Mock(pid=802)
        proc.poll.return_value = None
        child = Mock(return_value=proc)
        app = win.OwnedApp("msedge.exe", "http://127.0.0.1:6000"+win.PAGES[mode], mode, sim.ICON_PATH,
                           "Known Page Title", "owned launch command", api, popen=child)
        self.addCleanup(app.close)
        return app, api, proc, child

    def test_mode_specific_exact_app_urls_profiles_and_window_size(self):
        first, api, proc, a = self.owned_app("sim")
        second, _, _, b = self.owned_app("studio")
        self.assertNotEqual(first.profile.name, second.profile.name)
        for mode, app, spawn in (("sim", first, a), ("studio", second, b)):
            argv = spawn.call_args.args[0]
            self.assertIn("--app=http://127.0.0.1:6000"+win.PAGES[mode], argv)
            self.assertIn("--user-data-dir="+app.profile.name, argv)
            self.assertIn("--edge-skip-compat-layer-relaunch", argv)
            self.assertFalse(any(arg.startswith("--remote-debugging") for arg in argv))
            self.assertIn("--no-first-run", argv)
            self.assertIn("--disable-sync", argv)
            self.assertIn("--disable-background-mode", argv)
            self.assertIn("--window-size=1220,612", argv)
            self.assertIn("--window-position=30,30", argv)
            self.assertFalse(spawn.call_args.kwargs["shell"])
            self.assertTrue(app.tick())
        self.assertNotEqual(win.APP_IDS["sim"], win.APP_IDS["studio"])
        api.brand.assert_called_once_with(902, 802, "Known Page Title", "sim", sim.ICON_PATH, "owned launch command")
        api.assign.assert_called_once_with(14, proc)

    def test_closing_verified_only_owned_window_ends_serve_and_reaps_private_profile(self):
        app, api, proc, _ = self.owned_app()
        api.matches.return_value = False
        self.assertTrue(app.tick())
        self.assertFalse(app.tick())
        api.matches.assert_called_once_with(902, proc.pid, "Known Page Title")
        owned_path = Path(app.profile.name)
        app.close(); app.close()
        api.close_job.assert_called_once_with(14)
        proc.wait.assert_called_once_with(timeout=3)
        self.assertFalse(owned_path.exists())

    def test_never_mutates_unknown_exact_window(self):
        app, api, _, _ = self.owned_app()
        api.find.return_value = None
        app.clock = lambda: app.deadline + 1
        with self.assertRaisesRegex(win.AppShellError, "did not appear"):
            app.tick()
        api.brand.assert_not_called()
        app.close()
        api.properties.assert_not_called()

    def test_exact_sim_launch_marker_is_only_for_sim(self):
        url = "http://127.0.0.1:1234/prototype/index.html?sim=1"
        self.assertIn("--app="+url,win.window_args("msedge.exe", url, Path.cwd(), "sim"))
        for suffix in ("?sim=2","?sim=1&untrusted=x","?sim=1#junk","?sim=%31"):
            with self.assertRaises(win.AppShellError):
                win.window_args("msedge.exe","http://127.0.0.1:1234/prototype/index.html"+suffix,Path.cwd(),"sim")
        with self.assertRaises(win.AppShellError):
            win.window_args("msedge.exe","http://127.0.0.1:1234/prototype/test-studio.html?sim=1",Path.cwd(),"studio")

    def test_owned_edge_zero_exit_is_not_app_readiness(self):
        app, api, proc, _ = self.owned_app()
        proc.poll.return_value = 0
        with self.assertRaisesRegex(win.AppShellError,r"exited \(code 0\).*private"):
            app.tick()
        api.brand.assert_not_called()

    def test_edge_that_exits_before_assignment_reports_engine_exit(self):
        api, proc = Mock(), Mock()
        proc.poll.return_value = 0
        api.area.return_value = None
        api.job.return_value = 42
        with self.assertRaisesRegex(win.AppShellError, r"exited [(]code 0[)]"):
            win.OwnedApp("msedge.exe", "http://127.0.0.1:6000"+win.PAGES["sim"], "sim",
                         sim.ICON_PATH, "Exact SIM", "owned launch command", api, popen=Mock(return_value=proc))
        api.assign.assert_not_called()
        api.close_job.assert_called_once_with(42)

    def test_no_standard_browser_fallback_and_no_unauthorized_url(self):
        with self.assertRaisesRegex(win.AppShellError,"Microsoft Edge was not found"):
            win.launch_app("http://127.0.0.1:2/prototype/index.html", "sim", sim.ICON_PATH,
                           "Title", rerun="",edge_finder=lambda:None)
        for url in ("https://127.0.0.1:2/prototype/index.html", "http://localhost:2/prototype/index.html",
                    "http://127.0.0.1:2/prototype/test-studio.html", "http://127.0.0.1:2/prototype/index.html?abc"):
            with self.assertRaises(win.AppShellError):
                win.window_args("msedge.exe", url, Path.cwd(), "sim")


class SimServerTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "prototype").mkdir()
        for page in ("index.html", "test-studio.html"):
            (self.root / "prototype" / page).write_text("<title>Exact App Title</title>")
        names = {f"prototype/{page}":{} for page in ("index.html", "test-studio.html")}
        (self.root / "viewer-release.json").write_text(json.dumps({"files": names}))

    def test_favicon_uses_shipped_briefcase_and_does_not_enable_hidden_routes(self):
        handler = object.__new__(sim.StaticOnly)
        handler.server = SimpleNamespace(server_port=1234)
        handler.headers = {"Host":"127.0.0.1:1234"}
        handler.send_response, handler.send_header, handler.end_headers, handler.send_error = [Mock() for _ in range(4)]
        handler.icon = sim.ICON_PATH.read_bytes()
        handler.path = "/favicon.ico"
        resp = handler.send_head()
        self.assertEqual(resp.read(), sim.ICON_PATH.read_bytes())
        handler.send_header.assert_any_call("Content-Type","image/x-icon")
        for path in ("/favicon.ico?unapproved", "/sandbox/state", "/desk/work/123"):
            handler.path = path
            self.assertIsNone(handler.send_head())
            handler.send_error.assert_called_with(404)
        handler.path = "/favicon.ico"
        handler.headers = {"Host":"example.org:1234"}
        self.assertIsNone(handler.send_head())
        handler.send_error.assert_called_with(400)

    def test_windows_switches_to_matching_shell_modes_and_has_no_fallback(self):
        for args in ([], ["--demo"], ["--no-open"]):
            app = Mock()
            server = SimpleNamespace(server_port=1234)
            with (patch.object(sim, "ThreadingHTTPServer", return_value=nullcontext(server)),
                  patch.object(sim.os, "name", "nt"), patch.object(sys, "argv",["sim","--viewer",str(self.root),*args]),
                  patch.object(sim.webbrowser,"open") as browser,
                  patch.object(win,"launch_app",return_value=app) as launch, patch.object(sim,"serve") as serve):
                sim.main()
                browser.assert_not_called()
                if "--no-open" in args:
                    launch.assert_not_called()
                    self.assertIsNone(serve.call_args.kwargs["app"])
                else:
                    mode = "sim" if "--demo" in args else "studio"
                    self.assertEqual(launch.call_args.args[:2], ("http://127.0.0.1:1234"+win.PAGES[mode]+("?sim=1" if mode=="sim" else ""),mode))
                    self.assertIs(serve.call_args.kwargs["app"],app)
                    app.close.assert_called_once()

    def test_pythonw_error_notice_follows_owned_cleanup_and_never_opens_browser(self):
        events = []

        @contextmanager
        def bind(*args):
            try:
                yield SimpleNamespace(server_port=1234)
            finally:
                events.append("listener closed")

        app = Mock()
        app.close.side_effect = lambda: events.append("app closed")
        with (patch.object(sim, "ThreadingHTTPServer", side_effect=bind),
              patch.object(sim.os,"name","nt"), patch.object(sys,"stderr",None),
              patch.object(sys,"argv",["sim","--viewer",str(self.root),"--demo"]),
              patch.object(sim,"native_error",side_effect=lambda text: events.append(text)),
              patch.object(win,"launch_app",return_value=app),
              patch.object(sim,"serve",side_effect=win.early_exit(0)),
              patch.object(sim.webbrowser,"open") as browser):
            with self.assertRaises(SystemExit) as err:
                sim.main()
            self.assertEqual(err.exception.code,2)
            self.assertEqual(events[:2],["app closed","listener closed"])
            self.assertIn("exited (code 0)",events[2])
            browser.assert_not_called()

    def test_no_open_probe_never_pops_a_ui_diagnostic(self):
        with (patch.object(sim.os,"name","nt"),patch.object(sys,"stderr",None),
              patch.object(sys,"argv",["sim","--no-open"]),
              patch.object(sim,"native_error") as notice):
            with self.assertRaises(SystemExit):
                sim.LauncherParser().exit(2,"Probe failed")
            notice.assert_not_called()

    def test_serve_ends_on_app_close_even_if_loopback_keeps_responding(self):
        ready_file = self.root / "ready.json"
        server = Mock()
        app = Mock(ready=True)
        app.tick.side_effect = [True, True, False]
        sim.serve(server, "http://127.0.0.1:1234/prototype/index.html", ready=ready_file, app=app, clock=lambda:10)
        self.assertEqual(server.handle_request.call_count,2)
        self.assertEqual(json.loads(ready_file.read_text())["pid"],os.getpid())
