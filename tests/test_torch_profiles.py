import ast
import unittest

from seeed_jetson_develop.modules.devices.torch_install_support import (
    TORCH_PROBE_SCRIPT,
    select_profiles_for_l4t,
)


class ProfileSelectionTest(unittest.TestCase):
    def _assert_branch(self, release: str, prefix: str):
        profiles = select_profiles_for_l4t(release)
        self.assertEqual(len(profiles), 2, release)
        for profile in profiles:
            self.assertTrue(profile.id.startswith(prefix), f"{release} -> {profile.id}")

    def test_rt_release_with_minor(self):
        self._assert_branch("R36.4.3", "jp6-")

    def test_rt_release_without_minor(self):
        self._assert_branch("R36", "jp6-")

    def test_bare_release_number(self):
        self._assert_branch("36.4.3", "jp6-")

    def test_jetpack5_release(self):
        self._assert_branch("R35.4.1", "jp5-")

    def test_unknown_release_offers_every_profile(self):
        self.assertEqual(len(select_profiles_for_l4t("R34.1.1")), 4)
        self.assertEqual(len(select_profiles_for_l4t("")), 4)


class ProbeScriptCompatibilityTest(unittest.TestCase):
    def test_probe_body_parses_under_python38(self):
        """The probe runs on the device's system python (3.8 on JP5, 3.10 on JP6)."""
        body = TORCH_PROBE_SCRIPT.split("\n", 1)[1].rsplit("\nPY", 1)[0]
        ast.parse(body, feature_version=(3, 8))


if __name__ == "__main__":
    unittest.main()
