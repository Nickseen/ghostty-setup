import importlib.util
from pathlib import Path
import plistlib
import tempfile
import unittest
from unittest.mock import patch
import setup

spec = importlib.util.spec_from_file_location('notification_switch', Path(__file__).with_name('codex-notifications.py'))
switch = importlib.util.module_from_spec(spec)
spec.loader.exec_module(switch)

spec = importlib.util.spec_from_file_location('notification_installer', Path(__file__).with_name('install-codex-notifier.py'))
installer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(installer)

class NotificationSwitchTests(unittest.TestCase):
    def test_toggle_is_persistent_and_reversible_across_new_reads(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = switch.state_path(tmp)
            self.assertTrue(switch.enabled(path))
            self.assertFalse(switch.change(path, 'toggle'))
            self.assertFalse(switch.enabled(path))
            self.assertTrue(switch.change(path, 'toggle'))
            self.assertTrue(switch.enabled(path))
            self.assertFalse(switch.change(path, 'off'))
            self.assertTrue(switch.change(path, 'on'))

    def test_config_reinstall_keeps_muted_preference_and_personal_notify_hook(self):
        with tempfile.TemporaryDirectory() as tmp:
            home=Path(tmp)
            config=home/'.codex/config.toml'
            config.parent.mkdir()
            original='notify = ["personal-handler", "turn-ended"]\n'
            config.write_text(original)
            setup.install_configs(home)
            self.assertTrue(switch.enabled(switch.state_path(home)))
            switch.change(switch.state_path(home),'off')
            setup.install_configs(home)
            self.assertFalse(switch.enabled(switch.state_path(home)))
            self.assertEqual(config.read_text(), original)

    def test_native_app_reinstall_reuses_bundle_without_resigning(self):
        # Replacing an ad-hoc signed app can invalidate its notification permission.
        with tempfile.TemporaryDirectory() as tmp:
            def compile_or_register(command, **kwargs):
                if command[0] == 'swiftc':
                    Path(command[command.index('-o') + 1]).write_bytes(b'compiled helper')

            with patch.object(installer.subprocess, 'run', side_effect=compile_or_register) as run:
                target = installer.install(tmp)
                commands = [call.args[0] for call in run.call_args_list]
                self.assertEqual([command[0] for command in commands[:2]], ['swiftc', 'codesign'])
                self.assertEqual(commands[-1][-2:], ['-f', str(target)])
                info = plistlib.loads((target/'Contents/Info.plist').read_bytes())
                self.assertEqual(info['CFBundleIdentifier'], installer.IDENTIFIER)
                self.assertTrue(info['LSUIElement'])
                self.assertEqual(info['CFBundleExecutable'], 'codex-notify')
                binary = target/'Contents/MacOS/codex-notify'
                before = binary.stat().st_mtime_ns
                run.reset_mock()
                self.assertEqual(installer.install(tmp), target)
                run.assert_not_called()
                self.assertEqual(binary.stat().st_mtime_ns, before)

    def test_failed_native_app_build_keeps_existing_bundle(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)/'.local/share/ghostty-setup/Codex Notifications.app'
            binary = target/'Contents/MacOS/codex-notify'
            binary.parent.mkdir(parents=True)
            binary.write_bytes(b'previous working helper')
            with patch.object(installer.subprocess, 'run', side_effect=RuntimeError('compiler unavailable')):
                with self.assertRaisesRegex(RuntimeError, 'compiler unavailable'):
                    installer.install(tmp)
            self.assertEqual(binary.read_bytes(), b'previous working helper')

if __name__=='__main__': unittest.main()
