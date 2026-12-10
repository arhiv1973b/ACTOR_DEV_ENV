from __future__ import annotations

import base64
import hashlib
import subprocess
import tempfile
import unittest
import uuid
from pathlib import Path

from fastapi.testclient import TestClient

from a2a_sync.agents import Initiator, Responder
from a2a_sync.gitops import verify_bundle
from a2a_sync.protocol import (
    PROTOCOL_VERSION,
    generate_ed25519_keypair,
    sign_message,
    utc_now_iso,
)
from gateway import create_gateway_app


def _git(repo: Path, *args: str) -> str:
    res = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=True,
    )
    return res.stdout.strip()


class TestA2ASyncCompliance(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory(prefix="a2a_compliance_")
        self.repo_path = Path(self.tmp_dir.name) / "repo"
        self.repo_path.mkdir()

        subprocess.run(["git", "init", str(self.repo_path)], check=True, capture_output=True)
        _git(self.repo_path, "config", "user.name", "Audit Tester")
        _git(self.repo_path, "config", "user.email", "audit@example.com")

        (self.repo_path / "README.md").write_text("init\n", encoding="utf-8")
        _git(self.repo_path, "add", "README.md")
        _git(self.repo_path, "commit", "-m", "Initial commit")
        self.parent_sha = _git(self.repo_path, "rev-parse", "HEAD")

        (self.repo_path / "app.py").write_text("print('ok')\n", encoding="utf-8")
        _git(self.repo_path, "add", "app.py")
        _git(self.repo_path, "commit", "-m", "Authorized commit")
        self.commit_sha = _git(self.repo_path, "rev-parse", "HEAD")
        self.initial_refs = _git(self.repo_path, "show-ref")

        self.init_priv, self.init_pub = generate_ed25519_keypair()
        self.resp_priv, self.resp_pub = generate_ed25519_keypair()

        self.responder = Responder(
            agent_id="grok-responder",
            private_key=self.resp_priv,
            peer_public_keys={"gemini-initiator": self.init_pub},
            allowed_repos={"tiula_site": self.repo_path},
        )
        self.initiator = Initiator(
            agent_id="gemini-initiator",
            private_key=self.init_priv,
            peer_public_keys={"grok-responder": self.resp_pub},
        )

        def _dispatch(msg: dict) -> dict:
            if msg["type"] == "HELLO_INIT":
                return self.responder.handle_hello(msg)
            return self.responder.handle_query(msg)

        self.client = TestClient(create_gateway_app({"grok-responder": _dispatch}))

    def tearDown(self) -> None:
        final_refs = _git(self.repo_path, "show-ref")
        self.assertEqual(self.initial_refs, final_refs)
        self.tmp_dir.cleanup()

    def _gateway_transport(self, msg: dict) -> dict:
        envelope = {
            "protocol": PROTOCOL_VERSION,
            "type": "RELAY",
            "relay_id": str(uuid.uuid4()),
            "route_to": "grok-responder",
            "timestamp_utc": utc_now_iso(),
            "payload": msg,
        }
        resp = self.client.post("/relay", json=envelope)
        self.assertEqual(resp.status_code, 200)
        return resp.json()["payload"]

    def test_01_valid_signature_link_established(self) -> None:
        session_id = self.initiator.session(self._gateway_transport, "grok-responder")
        self.assertEqual(len(session_id), 36)

    def test_02_forged_signature_access_denied(self) -> None:
        hello = self.initiator.build_hello("grok-responder")
        rogue_priv, _ = generate_ed25519_keypair()
        hello["signature"] = sign_message(hello, rogue_priv)
        ack = self._gateway_transport(hello)
        self.assertEqual(ack["status"], "ACCESS_DENIED")

    def test_03_nonce_replay_rejected(self) -> None:
        hello = self.initiator.build_hello("grok-responder")
        ack1 = self._gateway_transport(hello)
        self.assertEqual(ack1["status"], "LINK_ESTABLISHED")
        ack2 = self._gateway_transport(hello)
        self.assertEqual(ack2["status"], "ACCESS_DENIED")
        self.assertIn("replay", ack2["error_detail"].lower())

    def test_04_unknown_commit_object_not_found(self) -> None:
        sid = self.initiator.session(self._gateway_transport, "grok-responder")
        missing_sha = "d617c33742a3f7b5b4fa44a32391ddd0c801cb80"
        reply = self.initiator.query(
            self._gateway_transport, sid, "grok-responder", "tiula_site", missing_sha
        )
        self.assertEqual(reply["status"], "OBJECT_NOT_FOUND")

    def test_05_modified_commit_sha_rejected(self) -> None:
        sid = self.initiator.session(self._gateway_transport, "grok-responder")
        tampered_sha = ("0" if self.commit_sha[0] != "0" else "1") + self.commit_sha[1:]
        reply = self.initiator.query(
            self._gateway_transport, sid, "grok-responder", "tiula_site", tampered_sha
        )
        self.assertIn(reply["status"], {"OBJECT_NOT_FOUND", "HASH_MISMATCH"})

    def test_06_wrong_parent_hash_mismatch(self) -> None:
        sid = self.initiator.session(self._gateway_transport, "grok-responder")
        wrong_parent = "0" * 40
        reply = self.initiator.query(
            self._gateway_transport,
            sid,
            "grok-responder",
            "tiula_site",
            self.commit_sha,
            expected_parent=wrong_parent,
        )
        self.assertEqual(reply["status"], "HASH_MISMATCH")

    def test_07_valid_commit_and_tampered_bundle_hash_mismatch(self) -> None:
        sid = self.initiator.session(self._gateway_transport, "grok-responder")
        reply = self.initiator.query(
            self._gateway_transport,
            sid,
            "grok-responder",
            "tiula_site",
            self.commit_sha,
            expected_parent=self.parent_sha,
            action="GIT_BUNDLE_FETCH",
        )
        self.assertEqual(reply["status"], "FOUND_VERIFIED")
        self.assertIn("bundle", reply)

        raw_bundle = base64.b64decode(reply["bundle"]["data"])
        self.assertTrue(verify_bundle(raw_bundle, reply["bundle"]["sha256"]))

        tampered = b"X" + raw_bundle[1:]
        self.assertFalse(verify_bundle(tampered, reply["bundle"]["sha256"]))
        self.assertFalse(verify_bundle(tampered, hashlib.sha256(tampered).hexdigest()))

    def test_08_unauthorized_repository_access_denied(self) -> None:
        sid = self.initiator.session(self._gateway_transport, "grok-responder")
        reply = self.initiator.query(
            self._gateway_transport, sid, "grok-responder", "forbidden_repo", self.commit_sha
        )
        self.assertEqual(reply["status"], "ACCESS_DENIED")


if __name__ == "__main__":
    unittest.main()
