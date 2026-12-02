"""No harness, user accounts, subprocesses, networking or real desks are used."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "setup"))
import desk_modes as m


class ThreeModeRoutes(unittest.TestCase):
    def test_first_screen_and_offline_buttons_never_probe_a_harness(self):
        import tkinter as tk
        from tkinter import ttk
        try:
            window=tk.Tk(); window.withdraw()
        except tk.TclError:
            self.skipTest("Tk unavailable")
        try:
            with (patch.object(m,"probe_harness",side_effect=AssertionError("no harness discovery")) as probe,
                  patch.object(m,"load_choices",side_effect=AssertionError("no enrollment reads")) as load,
                  patch.object(m,"offline_args",side_effect=lambda root,mode:["offline",mode]) as offline,
                  patch.object(m.subprocess,"Popen") as run):
                frame=m.build(window)
                buttons={str(w["text"]): w for w in frame.winfo_children() if isinstance(w,ttk.Button)}
                self.assertEqual(len(buttons),4)
                self.assertIn("Real Desk",buttons); self.assertIn("Manage desks",buttons)
                for label in ("Sim","Studio"):
                    next(w for name,w in buttons.items() if name.startswith(label+" ·")).invoke()
                    self.assertEqual(offline.call_args.args,(m.ROOT,label))
                    self.assertEqual(run.call_args.args[0],["offline",label])
                probe.assert_not_called(); load.assert_not_called()
        finally: window.destroy()

    def test_saved_choices_are_this_users_and_this_exact_package_only(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); a=root/"one"; b=root/"two"
            m.save_choices(root/"appdata", a, ("Codex",))
            self.assertEqual(m.load_choices(root/"appdata", a), ("Codex",))
            self.assertEqual(m.load_choices(root/"appdata", b), ())
            self.assertEqual(m.load_choices(root/"other-account", a), ())
            m.save_choices(root/"appdata", a, ("Hermes","Codex"))
            self.assertEqual(m.load_choices(root/"appdata", a), ("Hermes","Codex"))
            m.save_choices(root/"appdata", a, ())
            self.assertEqual(m.load_choices(root/"appdata", a), ())
            with self.assertRaises(ValueError): m.save_choices(root/"appdata", a, ("Unknown",))

    def test_bad_receipt_does_not_enable_any_desk(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); m.save_choices(root, root, ("Codex",))
            f=next(root.rglob("*.json")); f.write_text('{"harnesses":["Codex"]}')
            with self.assertRaises(ValueError): m.load_choices(root,root)

    def test_real_checks_zero_one_or_both_and_disabled_is_never_probed(self):
        for enabled in ((), ("Codex",), ("Hermes",), ("Hermes","Codex")):
            with self.subTest(enabled=enabled):
                probe=Mock(side_effect=lambda h: m.State(h, "verified", h))
                self.assertEqual([s.harness for s in m.assess(enabled,probe)], list(enabled))
                self.assertEqual([c.args[0] for c in probe.call_args_list], list(enabled))

    def test_disappearing_changed_or_swapped_enrollment_cannot_open(self):
        known=m.State("Codex","verified","native-p")
        for fresh in (m.State("Codex","repair",""),m.State("Codex","verified","different"),m.State("Hermes","verified","native-p")):
            opened=Mock()
            with self.assertRaises(ValueError): m.checked_open(known, ("Codex",), lambda h:fresh,opened)
            opened.assert_not_called()
        with self.assertRaises(ValueError): m.checked_open(known,(),lambda h:known,Mock())
        opened=Mock(return_value="opened"); self.assertEqual(m.checked_open(known,("Codex",),lambda h:known,opened),"opened")
        opened.assert_called_once_with(known)

    def test_error_in_one_doesnt_enable_it_or_hide_the_other(self):
        def probe(h):
            if h=="Codex": raise ValueError("private detail")
            return m.State(h,"verified","check")
        states=m.assess(("Hermes","Codex"),probe)
        self.assertEqual([x.status for x in states],["verified","repair"]); self.assertNotIn("private",str(states))

    def test_both_offline_routes_choose_disconnected_launcher_only(self):
        with tempfile.TemporaryDirectory() as d:
            base=Path(d); (base/"tools").mkdir(); (base/"tools/standalone_sim.py").touch()
            (base/"visualizer").mkdir(); (base/"visualizer/viewer-release.json").touch()
            for title in ("Sim","Studio"):
                cmd=m.offline_args(base,title)
                self.assertIn((base/"tools/standalone_sim.py").resolve(),[Path(x) for x in cmd])
                self.assertEqual("--demo" in cmd, title=="Sim"); self.assertNotIn("--desk",cmd)
            with self.assertRaises(ValueError): m.offline_args(base,"Real")
