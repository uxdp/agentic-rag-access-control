"""A valid token gives the right roles. Everything else is refused."""

import base64
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

import jwt
import pytest

from access_rag.demo_login import AUDIENCE, ISSUER, DemoLogin
from access_rag.search import User
from access_rag.sso import Sso, online_keys


@pytest.fixture(scope="module")
def login(tmp_path_factory):
    return DemoLogin(tmp_path_factory.mktemp("login"))


@pytest.fixture(scope="module")
def sso(login):
    return Sso(login.find_key, ISSUER, AUDIENCE)


def test_roles_come_from_the_token(login, sso):
    assert sso.user(login.token("nora")) == User("nora", ("hr",))
    assert sso.user(login.token("sam")) == User("sam", ())


@pytest.mark.parametrize(
    "changes",
    [
        {"exp": int(time.time()) - 10},
        {"aud": "another-app"},
        {"iss": "https://evil.example.com"},
        {"roles": "hr"},
    ],
    ids=["expired", "other app", "other login", "roles not a list"],
)
def test_bad_tokens_are_refused(login, sso, changes):
    with pytest.raises(jwt.PyJWTError):
        sso.user(login.token("nora", **changes))


def test_token_signed_by_someone_else_is_refused(sso, tmp_path):
    with pytest.raises(jwt.PyJWTError):
        sso.user(DemoLogin(tmp_path).token("nora"))


def test_adding_a_role_by_hand_breaks_the_signature(login, sso):
    header, body, signature = login.token("sam").split(".")
    claims = json.loads(base64.urlsafe_b64decode(body + "=="))
    claims["roles"] = ["hr"]
    forged = base64.urlsafe_b64encode(json.dumps(claims).encode()).decode().rstrip("=")
    with pytest.raises(jwt.PyJWTError):
        sso.user(f"{header}.{forged}.{signature}")


def test_token_without_signature_is_refused(sso):
    claims = {"sub": "sam", "roles": ["hr"], "iss": ISSUER, "aud": AUDIENCE}
    token = jwt.encode(
        {**claims, "exp": int(time.time()) + 60}, None, "none", headers={"kid": "demo"}
    )
    with pytest.raises(jwt.PyJWTError):
        sso.user(token)


def test_keys_are_read_from_the_login_provider(login):
    class Provider(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(json.dumps(login.jwks()).encode())

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Provider)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        url = f"http://127.0.0.1:{server.server_port}/keys"
        assert Sso(online_keys(url), ISSUER, AUDIENCE).user(login.token("nora")).roles == ("hr",)
    finally:
        server.shutdown()
