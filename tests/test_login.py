"""Login flow: Wolf's redirect to new terms of use is detected.

No real network traffic, the requests session is mocked.
Run: python -m unittest discover -s tests
"""

import io
import os
import unittest
from contextlib import redirect_stdout
from unittest import mock

from wolf_smartset.cli import logger as logger_cli
from wolf_smartset.client import TermsOfUseError, WolfLogger, WolfLoginError

BASE = "https://www.wolf-smartset.com"
TERMS = "/idsrv/Account/AcceptTermsOfUse?ReturnUrl=%2Fidsrv%2Fconnect%2Fauthorize%2Fcallback&Id=abc"
CALLBACK = "/idsrv/connect/authorize/callback?client_id=smartset.web"


def fake_response(status, location=None, url=BASE, text=""):
    response = mock.Mock()
    response.status_code = status
    response.headers = {"Location": location} if location else {}
    response.url = url
    response.text = text
    return response


class LoginFlowTest(unittest.TestCase):
    def setUp(self):
        self.wolf = WolfLogger(username="u", password="p", require_system=False)
        self.wolf.csrf_token = "csrf"
        self.wolf.state = "s1"
        self.wolf.session = mock.Mock()

    def test_post_redirects_to_terms(self):
        self.wolf.session.post.return_value = fake_response(302, TERMS)
        with self.assertRaises(TermsOfUseError) as ctx:
            self.wolf._perform_login(CALLBACK)
        self.assertIn("Nutzungsbedingungen", str(ctx.exception))
        self.assertIsInstance(ctx.exception, WolfLoginError)

    def test_terms_page_after_redirect(self):
        # Callback answers 200 with the terms page instead of redirecting
        self.wolf.session.get.return_value = fake_response(200, url=BASE + TERMS)
        with self.assertRaises(TermsOfUseError):
            self.wolf._follow_redirects(CALLBACK)

    def test_callback_redirects_to_terms(self):
        self.wolf.session.get.return_value = fake_response(302, TERMS)
        with self.assertRaises(TermsOfUseError):
            self.wolf._follow_redirects(CALLBACK)

    def test_terms_never_posted(self):
        # The client must not accept terms by itself
        self.wolf.session.post.return_value = fake_response(302, TERMS)
        with self.assertRaises(TermsOfUseError):
            self.wolf._perform_login(CALLBACK)
        self.wolf.session.get.assert_not_called()
        for call in self.wolf.session.post.call_args_list:
            self.assertNotIn("accepttermsofuse", str(call).lower())

    def test_normal_flow_still_works(self):
        self.wolf.session.post.return_value = fake_response(302, CALLBACK)
        self.assertEqual(self.wolf._perform_login(CALLBACK), CALLBACK)
        final = f"{BASE}/signin-callback.html?code=xyz&state=s1"
        self.wolf.session.get.return_value = fake_response(302, final)
        self.assertEqual(self.wolf._follow_redirects(CALLBACK), "xyz")

    def test_other_200_is_still_generic_error(self):
        self.wolf.session.get.return_value = fake_response(200, url=BASE + "/foo")
        with self.assertRaises(WolfLoginError) as ctx:
            self.wolf._follow_redirects(CALLBACK)
        self.assertNotIsInstance(ctx.exception, TermsOfUseError)


class LoggerCliTest(unittest.TestCase):
    @mock.patch.dict(
        os.environ,
        {"WOLF_USERNAME": "u", "WOLF_PASSWORD": "p", "WOLF_SYSTEM_ID": "1", "WOLF_GATEWAY_ID": "2"},
        clear=True,
    )
    def test_cli_prints_terms_hint(self):
        with mock.patch.object(WolfLogger, "login", side_effect=TermsOfUseError()), \
                mock.patch.object(logger_cli.database, "init_database"):
            out = io.StringIO()
            with redirect_stdout(out), self.assertRaises(SystemExit) as ctx:
                logger_cli.main()
        self.assertEqual(ctx.exception.code, 1)
        self.assertIn("NUTZUNGSBEDINGUNGEN", out.getvalue())
        self.assertIn("wolf-smartset.com", out.getvalue())


if __name__ == "__main__":
    unittest.main()
