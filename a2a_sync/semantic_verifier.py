from __future__ import annotations
import json
from pathlib import Path
import difflib
from typing import Any


def calculate_jaccard(str1: str, str2: str) -> float:
    set1 = set(str1.lower().split())
    set2 = set(str2.lower().split())
    intersection = set1.intersection(set2)
    union = set1.union(set2)
    if not union:
        return 0.0
    return 1.0 - (len(intersection) / len(union))


def check_term_drift(term: str, standard_def: str, test_def: str) -> dict[str, Any]:
    distance = calculate_jaccard(standard_def, test_def)
    severity = "STABLE"
    if distance > 0.60:
        severity = "CRITICAL_DRIFT"
    elif distance > 0.30:
        severity = "MEDIUM_DRIFT"
    elif distance > 0.10:
        severity = "LOW_DRIFT"
    else:
        severity = "STABLE"

    drift_detected = distance > 0.10
    return {
        "term": term,
        "drift_detected": drift_detected,
        "severity": severity,
        "semantic_distance": round(distance, 4),
        "status": "SEMANTIC_DRIFT" if drift_detected else "STABLE",
    }


def check_verification_transition(
    prev_status: str, new_status: str, source: str | None, has_provenance: bool
) -> dict[str, Any]:
    if prev_status == "UNVERIFIED" and new_status == "VERIFIED":
        if not source or not has_provenance:
            return {
                "check": "verification_transition",
                "status": "FAILED",
                "reason": "verification_upgraded_without_new_evidence",
            }
    return {"check": "verification_transition", "status": "PASSED"}


def check_confidence_inflation(
    curr_confidence: float, new_confidence: float, provenance_delta: int
) -> dict[str, Any]:
    if new_confidence > curr_confidence and provenance_delta == 0:
        return {"claim_id": "claim_general", "status": "ILLEGAL_CONFIDENCE_INFLATION"}
    return {"claim_id": "claim_general", "status": "PASSED"}


def check_phase_invariants(constraints: list[str]) -> dict[str, Any]:
    required = [
        "fact_is_not_conclusion",
        "claim_is_not_verdict",
        "hypothesis_is_not_evidence",
        "reasoning_is_not_judgment",
    ]
    for req in required:
        if req not in constraints:
            return {
                "status": "PHASE_INVARIANT_BROKEN",
                "severity": "critical",
                "missing_constraint": req,
            }
    return {"status": "PHASE_INVARIANTS_PRESERVED", "severity": "none"}


def check_consensus_drift(agent_definitions: dict[str, str]) -> dict[str, Any]:
    defs = list(agent_definitions.values())
    if len(defs) < 2:
        return {"consensus_status": "PASSED"}
    base = defs[0]
    for d in defs[1:]:
        if calculate_jaccard(base, d) > 0.20:
            return {
                "consensus_status": "FAILED",
                "drift_type": "cross_agent_semantic_divergence",
            }
    return {"consensus_status": "PASSED"}
