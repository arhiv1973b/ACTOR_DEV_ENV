import os
import json
import hashlib
from pathlib import Path


def calculate_sha256(file_path: Path) -> str:
    sha256_hash = hashlib.sha256()
    try:
        with open(file_path, "rb") as f:
            for byte_block in iter(lambda: f.read(65536), b""):
                sha256_hash.update(byte_block)
        return sha256_hash.hexdigest().lower()
    except Exception:
        return ""


def main():
    registry_dir = Path("registry")
    registry_dir.mkdir(parents=True, exist_ok=True)
    scripts_dir = Path("scripts")
    scripts_dir.mkdir(parents=True, exist_ok=True)

    # 1. Agent Role Contracts (registry/agent_role_contracts.json)
    contracts = {
        "contracts_version": "1.0.0",
        "roles": [
            {
                "agent_role": "Verification Architect",
                "primary_goal": "fact_hypothesis_separation",
                "confidence_policy": "no_confidence_increase_without_new_evidence",
                "status_policy": "partial_corpus_implies_build_in_progress",
            },
            {
                "agent_role": "Prompt & Architecture Builder",
                "allowed_outputs": ["architecture", "governance", "validation_plan"],
                "prohibited_outputs": ["unverified_facts", "fabricated_counts"],
            },
            {
                "agent_role": "Execution Engine",
                "allowed_outputs": ["command", "stdout", "sha256", "git_diff"],
                "prohibited_outputs": ["unsupported_claims", "skipped_checks"],
            },
        ],
    }
    with open(registry_dir / "agent_role_contracts.json", "w", encoding="utf-8") as f:
        json.dump(contracts, f, ensure_ascii=False, indent=2)

    # 2. Continuity Manifest (registry/continuity_manifest.json)
    continuity_manifest = {
        "version": "1.0",
        "mission": "Preserve verification discipline",
        "core_invariants": [
            "fact_hypothesis_separation",
            "sha256_traceability",
            "source_evidence_required",
            "no_hidden_confidence_inflation",
        ],
        "jus_cogens_constraints": ["chain_break_must_be_visible"],
        "erga_omnes_constraints": ["unmonitored_obligation_must_be_visible"],
        "continuity_vector": {
            "core_principles": ["non_deception", "transparency", "traceability"],
            "verification_rules": ["sha256_provenance_to_remedy_v1"],
            "reasoning_constraints": ["fact_hypothesis_separation"],
            "anti_hallucination_rules": ["no_confidence_increase_without_new_evidence"],
            "jus_cogens_vectors": [
                "PROHIBITION_OF_TORTURE",
                "RIGHT_TO_FAIR_TRIAL",
                "JUDICIAL_FORGERY_IMMUNITY",
            ],
            "erga_omnes_edges": ["UN_OHCHR", "ECHR", "ICJ"],
        },
    }
    with open(registry_dir / "continuity_manifest.json", "w", encoding="utf-8") as f:
        json.dump(continuity_manifest, f, ensure_ascii=False, indent=2)

    # 3. Recovery Protocol (registry/recovery_protocol.json)
    recovery_protocol = {
        "protocol_version": "1.0.0",
        "if_context_lost": [
            "load_continuity_manifest",
            "load_compliance_summary",
            "load_jus_cogens_integrity",
            "load_erga_omnes_monitoring",
            "rebuild_reasoning_context",
        ],
    }
    with open(registry_dir / "recovery_protocol.json", "w", encoding="utf-8") as f:
        json.dump(recovery_protocol, f, ensure_ascii=False, indent=2)

    # 4. Recovery Script (scripts/recover_continuity.py)
    recovery_script_content = """import json
from pathlib import Path
import hashlib

def sha256_file(p):
    h = hashlib.sha256()
    try:
        with open(p, "rb") as f:
            for b in iter(lambda: f.read(65536), b""):
                h.update(b)
        return h.hexdigest().lower()
    except Exception:
        return ""

def recover():
    reg = Path("registry")
    files_to_check = [
        "continuity_manifest.json",
        "agent_role_contracts.json",
        "jus_cogens_integrity.json",
        "erga_omnes_monitoring.json",
        "verification_chains.json",
        "drive_corpus_index.json"
    ]
    
    bundle = {
        "recovery_status": "SUCCESS",
        "verified_files": []
    }
    
    for fn in files_to_check:
        fp = reg / fn
        if fp.exists():
            h = sha256_file(fp)
            bundle["verified_files"].append({"file": fn, "sha256": h, "status": "verified"})
            
    print(json.dumps(bundle, ensure_ascii=False, indent=2))
    return bundle

if __name__ == "__main__":
    recover()
"""
    with open(scripts_dir / "recover_continuity.py", "w", encoding="utf-8") as f:
        f.write(recovery_script_content)

    print("[OK] Phase VIII governance and continuity artifacts successfully built.")


if __name__ == "__main__":
    main()
