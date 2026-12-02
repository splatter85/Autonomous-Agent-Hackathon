"""Recovery UX contracts, without starting Tk, a harness, or a user app."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'setup'))
import guided_runtime as runtime
import guided_setup as setup


class GuidedRecoveryTests(unittest.TestCase):
    def test_help_only_contains_allowlisted_context(self):
        with TemporaryDirectory(prefix='Agent Desk private fixture ') as d:
            bundle = Path(d)
            manifest = bundle / 'contest-release.json'
            manifest.write_text(json.dumps({'sourceCommit': 'abcde' * 8,
                                            'stderr': 'private-customer-email'}))
            prompt = setup.agent_help_prompt('Codex', 'codex-project', bundle)
            self.assertIn('abcde' * 8, prompt)
            self.assertIn('exact local project', prompt)
            self.assertIn('signed-in native harness', prompt)
            self.assertIn('installer in this same release', prompt)
            self.assertIn('Preserve existing desks, model settings and any STOP', prompt)
            self.assertIn('sign-in, Windows elevation, vendor terms', prompt)
            self.assertNotIn(d, prompt)
            self.assertNotIn('private-customer-email', prompt)
            manifest.write_text(json.dumps({'sourceCommit': 'invalid build; unknown text'}))
            prompt = setup.agent_help_prompt('not-safe-lane', 'not-safe-stage', bundle)
            for absent in ('invalid build', 'not-safe-lane', 'not-safe-stage'):
                self.assertNotIn(absent, prompt)
            self.assertIn('Opening the setup wizard', prompt)

    def test_sim_uses_current_bundle_and_no_live_arguments(self):
        with TemporaryDirectory(prefix='Agent Desk fixture ') as d:
            bundle = Path(d).resolve()
            with patch.object(setup.subprocess, 'Popen') as spawn:
                with self.assertRaises(FileNotFoundError):
                    setup.open_packaged_sim(bundle)
                spawn.assert_not_called()
                (bundle / 'tools').mkdir()
                (bundle / 'visualizer').mkdir()
                runner = bundle / 'tools/standalone_sim.py'
                runner.touch()
                (bundle / 'visualizer/viewer-release.json').touch()
                setup.open_packaged_sim(bundle)
                args, options = spawn.call_args
                self.assertEqual(args[0], [sys.executable, '-I', '-B', str(runner),
                                           '--viewer', str(bundle / 'visualizer'), '--demo'])
                self.assertEqual(options['cwd'], bundle)
                self.assertEqual(options['stdin'], subprocess.DEVNULL)
                self.assertNotIn('shell', options)

    def test_codex_boolean_ready_cannot_attach_enrollment(self):
        window = Mock()
        setup.Wizard.after_codex(window, {'ready': True, 'stage': 'prerequisite',
                                         'prompt_path': 'not-a-local-prompt'})
        window.heading.assert_not_called()
        self.assertEqual(window.block.call_args.args[0].step, 'codex-handoff')
        window.reset_mock()
        setup.Wizard.after_codex(window, {'ready': True, 'stage': 'ready_to_hand_off'})
        window.heading.assert_not_called()
        self.assertEqual(window.block.call_args.args[0].step, 'codex-handoff')

    def test_python_probe_does_not_accept_missing_or_broken_tcl(self):
        import tkinter
        with TemporaryDirectory(prefix='Agent Desk fixture ') as d:
            exe = str(Path(d) / 'python.exe')
            with patch.object(runtime.sys, 'executable', exe), patch.object(tkinter, 'Tcl') as factory:
                self.assertEqual(runtime.main(), 1)
                factory.assert_not_called()
                Path(d, 'pythonw.exe').touch()
                factory.side_effect = tkinter.TclError('broken runtime')
                self.assertEqual(runtime.main(), 1)
                factory.assert_called_once()
                factory.side_effect = None
                factory.return_value.eval.return_value = '9.0.4'
                with patch.object(tkinter, 'Tk', side_effect=tkinter.TclError('Tk missing')):
                    self.assertEqual(runtime.main(), 1)
                with patch.object(tkinter, 'Tk') as hidden:
                    hidden.return_value.tk.call.return_value = '9.0.4'
                    self.assertEqual(runtime.main(), 0)
                    hidden.return_value.withdraw.assert_called_once()
                    hidden.return_value.destroy.assert_called_once()


if __name__ == '__main__':
    unittest.main()
