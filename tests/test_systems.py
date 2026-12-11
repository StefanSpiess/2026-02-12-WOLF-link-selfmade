"""wolf-systems works without system and gateway ID.

Run: python -m unittest discover -s tests
"""

import io
import os
import unittest
from contextlib import redirect_stdout
from unittest import mock

from wolf_smartset.cli import systems
from wolf_smartset.client import WolfLogger


class SystemsTest(unittest.TestCase):
    @mock.patch.dict(os.environ, {"WOLF_USERNAME": "u", "WOLF_PASSWORD": "p"}, clear=True)
    def test_client_without_ids(self):
        with self.assertRaises(ValueError):
            WolfLogger()
        WolfLogger(require_system=False)  # no error

    @mock.patch.dict(os.environ, {"WOLF_USERNAME": "u", "WOLF_PASSWORD": "p"}, clear=True)
    def test_prints_ids(self):
        fake = [{"Id": 123456, "GatewayId": 654321, "Name": "Wärmepumpe"}]
        with mock.patch.object(WolfLogger, "init_portal"), \
                mock.patch.object(WolfLogger, "get_system_list", return_value=fake):
            out = io.StringIO()
            with redirect_stdout(out):
                systems.main()
        self.assertIn("123456", out.getvalue())
        self.assertIn("654321", out.getvalue())


if __name__ == "__main__":
    unittest.main()
