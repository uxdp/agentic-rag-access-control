"""A stand-in for the company login (Entra ID, Okta, Keycloak). For the demo only:
it signs a token for anyone who asks."""

import time
from pathlib import Path

import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

ISSUER = "https://login.example.com"
AUDIENCE = "access-rag"
PEOPLE = {"sam": [], "nora": ["hr"], "paul": ["management"], "lea": ["legal"], "tom": ["sales"]}


class DemoLogin:
    def __init__(self, folder: Path) -> None:
        folder.mkdir(parents=True, exist_ok=True)
        file = folder / "demo-key.pem"
        if not file.exists():
            key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
            pem, pkcs8 = serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8
            file.touch(mode=0o600)  # Before writing: nobody else can read it, even briefly.
            file.write_bytes(key.private_bytes(pem, pkcs8, serialization.NoEncryption()))
        self.key = serialization.load_pem_private_key(file.read_bytes(), password=None)

    def find_key(self, token: str):
        return self.key.public_key()

    def jwks(self) -> dict:
        """The public key, in the format real providers publish."""
        public = jwt.algorithms.RSAAlgorithm.to_jwk(self.key.public_key(), as_dict=True)
        return {"keys": [{**public, "kid": "demo", "use": "sig"}]}

    def token(self, name: str, **changes) -> str:
        """Valid for one hour. Tests use `changes` to build bad tokens."""
        claims = {
            "sub": name,
            "roles": PEOPLE.get(name, []),
            "iss": ISSUER,
            "aud": AUDIENCE,
            "exp": int(time.time()) + 3600,
        }
        return jwt.encode({**claims, **changes}, self.key, "RS256", headers={"kid": "demo"})
