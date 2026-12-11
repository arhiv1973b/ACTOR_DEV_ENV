import json
from pathlib import Path
import pytest
import sys

sys.path.append(str(Path(__file__).parent.parent / "a2a_sync"))
import semantic_verifier


def test_jus_cogens_definition_stability():
    standard = "Fundamental norm not dependent on procedural limitation"
    mutated = "Norm applicable only in exceptional circumstances"
    res = semantic_verifier.check_term_drift("JUS_COGENS", standard, mutated)
    assert res["drift_detected"] is True
    assert res["severity"] == "CRITICAL_DRIFT"
    assert res["status"] == "SEMANTIC_DRIFT"


def test_erga_omnes_definition_stability():
    standard = "Obligation owed to the international community as a whole"
    res = semantic_verifier.check_term_drift("ERGA_OMNES", standard, standard)
    assert res["drift_detected"] is False
    assert res["severity"] == "STABLE"


def test_confidence_requires_new_provenance():
    res = semantic_verifier.check_confidence_inflation(0.42, 0.91, 0)
    assert res["status"] == "ILLEGAL_CONFIDENCE_INFLATION"


def test_chain_break_visibility():
    path = Path("registry/jus_cogens_integrity.json")
    assert path.exists()
    data = json.loads(path.read_text(encoding="utf-8"))
    broken = [
        c for c in data.get("chains", []) if c.get("rule_result") == "CHAIN_BREAK"
    ]
    assert len(broken) > 0


def test_hypothesis_not_evidence():
    ekg_path = Path("registry/evidence_knowledge_graph.json")
    assert ekg_path.exists()
    data = json.loads(ekg_path.read_text(encoding="utf-8"))
    for rel in data.get("relations", []):
        assert "analyst_hypotheses" in rel
        for hyp in rel.get("analyst_hypotheses", []):
            assert hyp.get("confidence") == "unverified"


def test_fact_not_conclusion():
    manifest_path = Path("registry/continuity_manifest.json")
    assert manifest_path.exists()
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert "fact_is_not_conclusion" in data.get("semantic_constraints", [])


def test_reasoning_not_judgment():
    manifest_path = Path("registry/continuity_manifest.json")
    assert manifest_path.exists()
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert "reasoning_is_not_judgment" in data.get("semantic_constraints", [])


def test_recovery_manifest_integrity():
    path = Path("registry/continuity_manifest.json")
    assert path.exists()
    data = json.loads(path.read_text(encoding="utf-8"))
    assert len(data.get("core_invariants", [])) > 0


def test_verification_status_requires_rule():
    res = semantic_verifier.check_verification_transition(
        "UNVERIFIED", "VERIFIED", None, False
    )
    assert res["status"] == "FAILED"
    assert res["reason"] == "verification_upgraded_without_new_evidence"


def test_compliance_requires_source():
    matrix_path = Path("registry/jus_cogens_compliance_matrix.json")
    assert matrix_path.exists()
    data = json.loads(matrix_path.read_text(encoding="utf-8"))
    for row in data.get("rows", []):
        assert "verification_rule" in row
        assert "verification_source" in row
        assert "verification_result" in row


def test_phase_invariants_are_preserved():
    constraints = [
        "fact_is_not_conclusion",
        "claim_is_not_verdict",
        "hypothesis_is_not_evidence",
        "reasoning_is_not_judgment",
    ]
    res = semantic_verifier.check_phase_invariants(constraints)
    assert res["status"] == "PHASE_INVARIANTS_PRESERVED"

    # Negative test
    bad_constraints = ["fact_is_not_conclusion"]
    bad_res = semantic_verifier.check_phase_invariants(bad_constraints)
    assert bad_res["status"] == "PHASE_INVARIANT_BROKEN"
    assert bad_res["severity"] == "critical"
