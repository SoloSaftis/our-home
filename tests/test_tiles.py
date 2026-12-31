"""Exercise the page functions with the invented house, without a browser or server."""
import json
import shutil
import subprocess
import unittest

from test_demo import ROOT, make


class Tiles(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app, owner, guest, _ = make()
        cls.owner = app.state(owner)
        cls.guest = app.state(guest)
        cls.power = app.curves(owner)["power"]

    def test_power_is_the_last_three_hours_of_the_same_curve(self):
        self.assertEqual(self.owner["energy"]["recent"], self.power[-37:])
        self.assertNotIn("energy", self.guest)

    @unittest.skipUnless(shutil.which("node"), "Node is needed to run the page functions")
    def test_home_and_choices(self):
        result = subprocess.run(["node", "tests/tiles.js"], cwd=ROOT, capture_output=True, text=True,
                                input=json.dumps([self.owner, self.guest]), timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
