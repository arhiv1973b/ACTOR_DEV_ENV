from __future__ import annotations

import base64
import secrets
import tempfile
import uuid
from pathlib import Path
from typing import Any, Callable

from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)

from .gitops import check_commit, create_bundle, verify_bundle
from .protocol import (
    PROTOCOL_VERSION,
    ReplayGuard,
    check_timestamp,
    sign_message,
    utc_now_iso,
    validate_schema,
    verify_message,
)


class Responder:
    def __init__(
        self,
        agent_id: str,
        private_key: Ed25519PrivateKey,
        peer_public_keys: dict[str, Ed25519PublicKey],
        allowed_repos: dict[str, Path],
        max_skew_seconds: int = 30,
    ) -> None:
        self.agent_id = agent_id
        self.private_key = private_key
        self.peer_public_keys = peer_public_keys
        self.allowed_repos = allowed_repos
        self.max_skew_seconds = max_skew_seconds
        self.replay_guard = ReplayGuard(ttl_seconds=max_skew_seconds * 2)
        self.active_sessions: dict[str, str] = {}

    def _sign_reply(self, msg: dict[str, Any]) -> dict[str, Any]:
        msg["signature"] = sign_message(msg, self.private_key)
        validate_schema(msg)
        return msg

    def handle_hello(self, msg: dict[str, Any]) -> dict[str, Any]:
        validate_schema(msg)
        sender = msg["sender"]
        session_id = msg["session_id"]
        nonce = msg["nonce"]

        pub = self.peer_public_keys.get(sender)
        if pub is None or not verify_message(msg, pub):
            return self._sign_reply(
                {
                    "protocol": PROTOCOL_VERSION,
                    "type": "HELLO_ACK",
                    "session_id": session_id,
                    "sender": sender,
                    "responder": self.agent_id,
                    "timestamp_utc": utc_now_iso(),
                    "echo_nonce": nonce,
                    "status": "ACCESS_DENIED",
                    "error_detail": "Invalid or untrusted Ed25519 signature",
                }
            )

        if not check_timestamp(msg["timestamp_utc"], self.max_skew_seconds):
            return self._sign_reply(
                {
                    "protocol": PROTOCOL_VERSION,
                    "type": "HELLO_ACK",
                    "session_id": session_id,
                    "sender": sender,
                    "responder": self.agent_id,
                    "timestamp_utc": utc_now_iso(),
                    "echo_nonce": nonce,
                    "status": "ACCESS_DENIED",
                    "error_detail": "Timestamp outside allowed window",
                }
            )

        if not self.replay_guard.check_and_record(sender, nonce):
            return self._sign_reply(
                {
                    "protocol": PROTOCOL_VERSION,
                    "type": "HELLO_ACK",
                    "session_id": session_id,
                    "sender": sender,
                    "responder": self.agent_id,
                    "timestamp_utc": utc_now_iso(),
                    "echo_nonce": nonce,
                    "status": "ACCESS_DENIED",
                    "error_detail": "Nonce replay detected",
                }
            )

        self.active_sessions[session_id] = sender
        return self._sign_reply(
            {
                "protocol": PROTOCOL_VERSION,
                "type": "HELLO_ACK",
                "session_id": session_id,
                "sender": sender,
                "responder": self.agent_id,
                "timestamp_utc": utc_now_iso(),
                "echo_nonce": nonce,
                "status": "LINK_ESTABLISHED",
            }
        )

    def handle_query(self, msg: dict[str, Any]) -> dict[str, Any]:
        validate_schema(msg)
        sender = msg["sender"]
        session_id = msg["session_id"]
        request_id = msg["request_id"]
        nonce = msg["nonce"]

        def deny(detail: str) -> dict[str, Any]:
            return self._sign_reply(
                {
                    "protocol": PROTOCOL_VERSION,
                    "type": "OBJECT_REPLY",
                    "session_id": session_id,
                    "request_id": request_id,
                    "sender": sender,
                    "responder": self.agent_id,
                    "timestamp_utc": utc_now_iso(),
                    "status": "ACCESS_DENIED",
                    "error_detail": detail,
                }
            )

        pub = self.peer_public_keys.get(sender)
        if pub is None or not verify_message(msg, pub):
            return deny("Invalid Ed25519 signature")

        if self.active_sessions.get(session_id) != sender:
            return deny("Unknown or unauthorized session_id")

        if not check_timestamp(msg["timestamp_utc"], self.max_skew_seconds):
            return deny("Timestamp outside allowed window")

        if not self.replay_guard.check_and_record(sender, nonce):
            return deny("Nonce replay detected")

        target = msg["target"]
        repo_name = target["repo"]
        repo_path = self.allowed_repos.get(repo_name)
        if repo_path is None:
            return deny(f"Unauthorized repository: {repo_name}")

        commit_sha = target["commit_sha"]
        expected_parent = target.get("expected_parent")
        check_res = check_commit(repo_path, commit_sha, expected_parent=expected_parent)

        if check_res["status"] != "FOUND_VERIFIED":
            return self._sign_reply(
                {
                    "protocol": PROTOCOL_VERSION,
                    "type": "OBJECT_REPLY",
                    "session_id": session_id,
                    "request_id": request_id,
                    "sender": sender,
                    "responder": self.agent_id,
                    "timestamp_utc": utc_now_iso(),
                    "status": check_res["status"],
                    "error_detail": check_res.get("error_detail", "Verification failed"),
                }
            )

        reply: dict[str, Any] = {
            "protocol": PROTOCOL_VERSION,
            "type": "OBJECT_REPLY",
            "session_id": session_id,
            "request_id": request_id,
            "sender": sender,
            "responder": self.agent_id,
            "timestamp_utc": utc_now_iso(),
            "status": "FOUND_VERIFIED",
            "verification": check_res["verification"],
        }

        if msg["action"] == "GIT_BUNDLE_FETCH":
            with tempfile.TemporaryDirectory(prefix="a2a_bundle_out_") as tmp:
                bundle_path = Path(tmp) / f"{commit_sha}.bundle"
                bundle_bytes, digest = create_bundle(repo_path, commit_sha, bundle_path)
                reply["bundle"] = {
                    "format": "git-bundle",
                    "encoding": "base64",
                    "sha256": digest,
                    "data": base64.b64encode(bundle_bytes).decode("ascii"),
                }

        return self._sign_reply(reply)


class Initiator:
    def __init__(
        self,
        agent_id: str,
        private_key: Ed25519PrivateKey,
        peer_public_keys: dict[str, Ed25519PublicKey],
    ) -> None:
        self.agent_id = agent_id
        self.private_key = private_key
        self.peer_public_keys = peer_public_keys

    def build_hello(self, responder_id: str, session_id: str | None = None, nonce: str | None = None) -> dict[str, Any]:
        msg = {
            "protocol": PROTOCOL_VERSION,
            "type": "HELLO_INIT",
            "session_id": session_id or str(uuid.uuid4()),
            "sender": self.agent_id,
            "responder": responder_id,
            "timestamp_utc": utc_now_iso(),
            "nonce": nonce or secrets.token_hex(16),
            "capabilities": ["git-object-lookup", "bundle-transfer"],
        }
        msg["signature"] = sign_message(msg, self.private_key)
        validate_schema(msg)
        return msg

    def session(
        self,
        transport: Callable[[dict[str, Any]], dict[str, Any]],
        responder_id: str,
    ) -> str:
        hello = self.build_hello(responder_id)
        ack = transport(hello)
        validate_schema(ack)

        pub = self.peer_public_keys.get(responder_id)
        if pub is None or not verify_message(ack, pub):
            raise PermissionError("HELLO_ACK signature verification failed")
        if ack["session_id"] != hello["session_id"] or ack["echo_nonce"] != hello["nonce"]:
            raise PermissionError("HELLO_ACK session/nonce mismatch")
        if ack["status"] != "LINK_ESTABLISHED":
            raise PermissionError(ack.get("error_detail", "Handshake rejected"))
        return hello["session_id"]

    def query(
        self,
        transport: Callable[[dict[str, Any]], dict[str, Any]],
        session_id: str,
        responder_id: str,
        repo: str,
        commit_sha: str,
        expected_parent: str | None = None,
        action: str = "GIT_OBJECT_CHECK",
    ) -> dict[str, Any]:
        target: dict[str, Any] = {"repo": repo, "commit_sha": commit_sha}
        if expected_parent is not None:
            target["expected_parent"] = expected_parent

        req = {
            "protocol": PROTOCOL_VERSION,
            "type": "OBJECT_QUERY",
            "session_id": session_id,
            "request_id": str(uuid.uuid4()),
            "sender": self.agent_id,
            "responder": responder_id,
            "timestamp_utc": utc_now_iso(),
            "nonce": secrets.token_hex(16),
            "action": action,
            "target": target,
        }
        req["signature"] = sign_message(req, self.private_key)
        validate_schema(req)

        reply = transport(req)
        validate_schema(reply)

        pub = self.peer_public_keys.get(responder_id)
        if pub is None or not verify_message(reply, pub):
            raise PermissionError("OBJECT_REPLY signature verification failed")
        if reply["session_id"] != session_id or reply["request_id"] != req["request_id"]:
            raise PermissionError("OBJECT_REPLY session/request mismatch")

        if "bundle" in reply:
            raw_bytes = base64.b64decode(reply["bundle"]["data"], validate=True)
            if not verify_bundle(raw_bytes, reply["bundle"]["sha256"]):
                return {**reply, "status": "HASH_MISMATCH", "error_detail": "Bundle SHA-256 or git verify failed"}

        return reply


async def run_responder(ws_url: str, responder: Responder) -> None:
    import json
    import websockets

    async with websockets.connect(ws_url) as ws:
        async for raw in ws:
            msg = json.loads(raw)
            msg_type = msg.get("type")
            if msg_type == "HELLO_INIT":
                out = responder.handle_hello(msg)
            elif msg_type == "OBJECT_QUERY":
                out = responder.handle_query(msg)
            else:
                continue
            await ws.send(json.dumps(out))
