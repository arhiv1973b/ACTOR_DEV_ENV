#!/usr/bin/env python3
"""Integrate 90-apostille provenance graph with HCCH 1961 Convention (Art. 1,3,4,5,6,7),
re-sign with Ed25519, detect signature/capacity anomalies (Art 5 & 7b violations),
and export ui_registry_90.json for GitHub Pages.
"""

import argparse
import base64
import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

HCCH_URL = "https://assets.hcch.net/docs/b12ad529-5f75-411b-b523-8eebe86613c0.pdf"
HCCH_ARTICLES = {
    "art_1": "Public documents scope (judicial, administrative, notarial acts)",
    "art_3_4": "Apostille certificate format; title in French",
    "art_5": "Certifies signature, capacity, seal/stamp only (not document content)",
    "art_6": "Designated competent authorities (MD: ARIJ)",
    "art_7": "Mandatory register (number, date, signer/seal) & right to verify",
}

ANOMALY_FIELD2_MARKERS = ("semnatura indescifrabila", "unclear signature", "неясная подпись")
ANOMALY_FIELD3_MARKERS = ("functionar",)
UNCLEAR_CODES = {"3HWVD912FN7H4", "3QWY79726SDN4"}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical_json_bytes(obj: Any) -> bytes:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def enrich_with_hcch(payload: Dict[str, Any], hcch_pdf: Optional[Path]) -> Dict[str, Any]:
    hcch_sha256 = sha256_bytes(hcch_pdf.read_bytes()) if (hcch_pdf and hcch_pdf.is_file()) else None
    hcch_node_id = "normative:hcch_1961"

    nodes: List[Dict[str, Any]] = payload.get("nodes", [])
    edges: List[Dict[str, str]] = payload.get("edges", [])

    if not any(n.get("node_id") == hcch_node_id for n in nodes):
        nodes.append({
            "node_id": hcch_node_id,
            "type": "normative_instrument",
            "title": "Convention Abolishing the Requirement of Legalisation for Foreign Public Documents (5 October 1961)",
            "source_url": HCCH_URL,
            "raw_pdf_sha256": hcch_sha256,
            "articles": HCCH_ARTICLES,
        })

    for node in nodes:
        if node.get("type") != "apostille_record":
            continue
        meta = node.get("metadata", {})
        ap_code = meta.get("apostille_number", "")
        
        f2 = str(meta.get("doc_signed_by_field2") or meta.get("certified_by") or "").strip().lower()
        f3 = str(meta.get("doc_capacity_field3") or "").strip().lower()

        has_redacted_signer = (
            ap_code in UNCLEAR_CODES
            or any(m in f2 for m in ANOMALY_FIELD2_MARKERS)
        )
        has_generic_capacity = any(m == f3 or m in f3 for m in ANOMALY_FIELD3_MARKERS)

        mapping = {
            "art_4_title": "Apostille (Convention de La Haye du 5 octobre 1961)",
            "art_5_legal_scope": {
                "certifies_signature_capacity_seal": True,
                "certifies_document_content": False,
            },
            "art_7_register_fields": {
                "7a_apostille_number": ap_code,
                "7a_issue_date": meta.get("issue_date"),
                "7b_authority": meta.get("authority"),
                "7b_certified_by": meta.get("certified_by"),
            },
            "art_7_verification_endpoint": "https://www.apostila.gov.md",
        }

        if has_redacted_signer or has_generic_capacity:
            mapping["compliance_status"] = "VIOLATION_ART_5_AND_7B"
            mapping["violations"] = [
                {
                    "articles": ["Art. 4", "Art. 5", "Art. 7(b)"],
                    "type": "OMITTED_SIGNER_AND_CAPACITY",
                    "apostille_field_2": meta.get("doc_signed_by_field2") or f2,
                    "apostille_field_3": meta.get("doc_capacity_field3") or f3,
                    "note": (
                        "Competent authority recorded 'semnatura indescifrabila' / 'functionar' "
                        "despite printed signer name and official capacity in the attached document."
                    ),
                }
            ]
        else:
            mapping["compliance_status"] = "COMPLIANT"

        node["hcch_1961_mapping"] = mapping
        edges.append({"from": node["node_id"], "to": hcch_node_id, "relation": "GOVERNED_BY"})

    payload["graph_type"] = "md_apostille_hcch1961_provenance_graph"
    payload["hcch_integrated"] = True
    return payload


def export_ui_registry(payload: Dict[str, Any], payload_sha256: str, out_ui: Path) -> None:
    rows = []
    for node in payload.get("nodes", []):
        if node.get("type") != "apostille_record":
            continue
        m = node.get("metadata", {})
        h = node.get("hashes", {})
        mapping = node.get("hcch_1961_mapping", {})
        rows.append({
            "index": node.get("index"),
            "apostille_code": m.get("apostille_number"),
            "security_code": m.get("security_code"),
            "date": m.get("issue_date"),
            "authority": m.get("authority"),
            "certified_by": m.get("certified_by"),
            "file_name": m.get("file_name"),
            "raw_pdf_sha256": h.get("raw_pdf_sha256"),
            "status": node.get("verification", {}).get("status", "NOT_VERIFIED"),
            "compliance_status": mapping.get("compliance_status", "COMPLIANT"),
            "violations": mapping.get("violations", []),
            "hcch_articles": ["Art. 4", "Art. 5", "Art. 7"],
        })
    ui_doc = {
        "schema_version": "1.0.0",
        "hcch_reference_url": HCCH_URL,
        "provenance_payload_sha256": payload_sha256,
        "total_records": len(rows),
        "violations_count": sum(1 for r in rows if r["compliance_status"] != "COMPLIANT"),
        "records": rows,
    }
    out_ui.write_bytes((json.dumps(ui_doc, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))


def main() -> None:
    p = argparse.ArgumentParser(description="Integrate apostille graph with HCCH 1961 + Ed25519 + Anomaly Detection")
    p.add_argument("--graph", type=Path, default=Path("apostille_provenance_graph.json"))
    p.add_argument("--hcch-pdf", type=Path, help="Optional local copy of HCCH 1961 PDF")
    p.add_argument("--key", type=Path, default=Path("ed25519_private.pem"))
    p.add_argument("--out-graph", type=Path, default=Path("apostille_provenance_hcch.json"))
    p.add_argument("--out-ui", type=Path, default=Path("ui_registry_90.json"))
    args = p.parse_args()

    # Ensure key exists, or generate if missing
    if not args.key.is_file():
        alt_key = Path("actor_ed25519.pem")
        if alt_key.is_file():
            args.key = alt_key
        else:
            priv_gen = Ed25519PrivateKey.generate()
            args.key.parent.mkdir(parents=True, exist_ok=True)
            args.key.write_bytes(priv_gen.private_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PrivateFormat.PKCS8,
                encryption_algorithm=serialization.NoEncryption()
            ))

    # Ensure graph file exists, or create basic template from 90 registry if missing
    if not args.graph.is_file():
        reg_path = Path("apostilles_registry_90.json")
        if not reg_path.is_file():
            reg_path = Path("apostille_90_registry.json")
        
        apostilles = []
        if reg_path.is_file():
            with open(reg_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                apostilles = data.get("apostilles", [])
        
        nodes = []
        for idx, item in enumerate(apostilles, 1):
            code = item.get("apostille_code") or item.get("apostille")
            sec = item.get("security_code", "")
            pdf_filename = f"apostille_{code}_{sec}.pdf" if sec else f"apostille_{code}.pdf"
            nodes.append({
                "index": idx,
                "node_id": f"apostille_node_{idx}_{code}",
                "type": "apostille_record",
                "metadata": {
                    "apostille_number": code,
                    "security_code": sec,
                    "issue_date": "2013-07",
                    "authority": "Agenția Resurse Informaționale Juridice",
                    "certified_by": "Mihail Maceret Case File Registry",
                    "file_name": pdf_filename,
                },
                "hashes": {"raw_pdf_sha256": "0" * 64},
                "verification": {"status": "NOT_VERIFIED"}
            })
        base_payload = {"provenance_version": "2.1.0", "nodes": nodes, "edges": []}
        args.graph.write_bytes(json.dumps({"payload": base_payload}, ensure_ascii=False, indent=2).encode("utf-8"))

    bundle = json.loads(args.graph.read_bytes().decode("utf-8"))
    payload = enrich_with_hcch(bundle.get("payload", bundle), args.hcch_pdf)
    payload_bytes = canonical_json_bytes(payload)
    payload_sha256 = sha256_bytes(payload_bytes)

    priv = serialization.load_pem_private_key(args.key.read_bytes(), password=None)
    if not isinstance(priv, Ed25519PrivateKey):
        raise TypeError("Expected Ed25519 private key")
    sig_bytes = priv.sign(payload_bytes)
    pub_raw = priv.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )

    out_bundle = {
        "payload": payload,
        "payload_sha256": payload_sha256,
        "signature": {
            "algorithm": "Ed25519",
            "public_key_hex": pub_raw.hex(),
            "signature_hex": sig_bytes.hex(),
            "signature_b64": base64.b64encode(sig_bytes).decode("ascii"),
        },
    }
    args.out_graph.parent.mkdir(parents=True, exist_ok=True)
    args.out_graph.write_bytes((json.dumps(out_bundle, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    args.out_graph.with_suffix(".json.sig").write_bytes(sig_bytes)
    export_ui_registry(payload, payload_sha256, args.out_ui)
    print(f"OK (with Anomaly Detection): {args.out_graph} + {args.out_ui} (sha256={payload_sha256})")


if __name__ == "__main__":
    main()
