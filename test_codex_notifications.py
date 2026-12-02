import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import setup

spec = importlib.util.spec_from_file_location('notification_switch', Path(__file__).with_name('codex-notifications.py'))
switch = importlib.util.module_from_spec(spec)
spec.loader.exec_module(switch)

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

if __name__=='__main__': unittest.main()
