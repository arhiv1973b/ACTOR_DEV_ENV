import copy
import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

import validate_batch as vb


SCHEMA_V1_3_0 = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "$id": "https://ti-ula.local/schemas/structured-legal-report-ti-ula-uj-001-v1.3.0.json",
    "title": "STRUCTURED_LEGAL_REPORT — TI-ULA-UNIVERSAL-JURISDICTION-001",
    "description": "Строгая схема проверки отчёта интерактивного применения универсальной юрисдикции в контуре CASE-MACHERET-1997-2026 / TI-ULA / A©tor.",
    "type": "object",
    "additionalProperties": False,
    "required": [
        "A©TOR_KEY",
        "specification_id",
        "case_id",
        "generated_at",
        "final_status",
        "FACTS",
        "EVIDENCE",
        "LEGAL_ELEMENTS",
        "JUS_COGENS_STATUS",
        "ERGA_OMNES_STATUS",
        "JURISDICTIONAL_BASIS",
        "COMPETENT_AUTHORITY",
        "PROCEDURAL_LIMITATIONS",
        "REQUESTED_ACTION",
        "RESTITUTION",
        "REHABILITATION",
        "UNRESOLVED_QUESTIONS",
    ],
    "properties": {
        "A©TOR_KEY": {"type": "string", "const": "# [⚖ A©tor Declaration]"},
        "specification_id": {
            "type": "string",
            "const": "TI-ULA-UNIVERSAL-JURISDICTION-001",
        },
        "case_id": {"type": "string", "const": "CASE-MACHERET-1997-2026"},
        "generated_at": {"type": "string", "format": "date-time"},
        "final_status": {
            "type": "string",
            "enum": [
                "JURISDICTION_ESTABLISHED",
                "JURISDICTION_POSSIBLE",
                "JURISDICTION_NOT_ESTABLISHED",
                "INSUFFICIENT_EVIDENCE",
            ],
        },
        "FACTS": {"$ref": "#/$defs/FactSection"},
        "EVIDENCE": {"$ref": "#/$defs/EvidenceSection"},
        "LEGAL_ELEMENTS": {"$ref": "#/$defs/LegalElementsSection"},
        "JUS_COGENS_STATUS": {"$ref": "#/$defs/JusCogensSection"},
        "ERGA_OMNES_STATUS": {"$ref": "#/$defs/ErgaOmnesSection"},
        "JURISDICTIONAL_BASIS": {"$ref": "#/$defs/JurisdictionalBasisSection"},
        "COMPETENT_AUTHORITY": {"$ref": "#/$defs/CompetentAuthoritySection"},
        "PROCEDURAL_LIMITATIONS": {"$ref": "#/$defs/ProceduralLimitationsSection"},
        "REQUESTED_ACTION": {"$ref": "#/$defs/RequestedActionSection"},
        "RESTITUTION": {"$ref": "#/$defs/RemedyMeasureSection"},
        "REHABILITATION": {"$ref": "#/$defs/RemedyMeasureSection"},
        "UNRESOLVED_QUESTIONS": {
            "type": "array",
            "minItems": 0,
            "items": {"$ref": "#/$defs/UnresolvedQuestion"},
        },
    },
    "allOf": [
        {
            "if": {
                "properties": {"final_status": {"const": "JURISDICTION_ESTABLISHED"}},
                "required": ["final_status"],
            },
            "then": {
                "properties": {
                    "JURISDICTIONAL_BASIS": {
                        "properties": {"independent_basis_established": {"const": True}}
                    },
                    "COMPETENT_AUTHORITY": {
                        "properties": {"authority_identified": {"const": True}}
                    },
                }
            },
        },
        {
            "if": {
                "properties": {
                    "final_status": {"const": "JURISDICTION_NOT_ESTABLISHED"}
                },
                "required": ["final_status"],
            },
            "then": {
                "properties": {
                    "JURISDICTIONAL_BASIS": {
                        "properties": {
                            "independent_basis_established": {"const": False}
                        }
                    }
                }
            },
        },
        {
            "if": {
                "properties": {"final_status": {"const": "INSUFFICIENT_EVIDENCE"}},
                "required": ["final_status"],
            },
            "then": {"properties": {"UNRESOLVED_QUESTIONS": {"minItems": 1}}},
        },
    ],
    "$defs": {
        "NonEmptyString": {"type": "string", "minLength": 1},
        "Sha256Hex": {"type": "string", "pattern": "^[0-9a-f]{64}$"},
        "VerificationLabel": {
            "type": "string",
            "enum": [
                "VERIFIED",
                "USER_ASSERTED",
                "NOT_VERIFIED",
                "CONTRADICTED",
                "PENDING",
            ],
        },
        "FactRecord": {
            "type": "object",
            "additionalProperties": False,
            "required": ["fact_id", "date", "description", "verification_label"],
            "properties": {
                "fact_id": {"$ref": "#/$defs/NonEmptyString"},
                "date": {
                    "type": "string",
                    "pattern": "^[0-9]{4}(-[0-9]{2}(-[0-9]{2})?)?$",
                },
                "location": {"$ref": "#/$defs/NonEmptyString"},
                "actors": {
                    "type": "array",
                    "items": {"$ref": "#/$defs/NonEmptyString"},
                },
                "description": {"$ref": "#/$defs/NonEmptyString"},
                "verification_label": {"$ref": "#/$defs/VerificationLabel"},
            },
        },
        "FactSection": {
            "type": "object",
            "additionalProperties": False,
            "required": ["summary", "records"],
            "properties": {
                "summary": {"$ref": "#/$defs/NonEmptyString"},
                "records": {
                    "type": "array",
                    "minItems": 1,
                    "items": {"$ref": "#/$defs/FactRecord"},
                },
            },
        },
        "EvidenceItem": {
            "type": "object",
            "additionalProperties": False,
            "required": [
                "evidence_id",
                "source_description",
                "verification_label",
                "chain_of_custody_preserved",
            ],
            "properties": {
                "evidence_id": {"$ref": "#/$defs/NonEmptyString"},
                "source_description": {"$ref": "#/$defs/NonEmptyString"},
                "verification_label": {"$ref": "#/$defs/VerificationLabel"},
                "chain_of_custody_preserved": {"type": "boolean"},
                "sha256_raw": {"$ref": "#/$defs/Sha256Hex"},
                "signature_alg": {"type": "string", "const": "Ed25519"},
                "notes": {"$ref": "#/$defs/NonEmptyString"},
            },
        },
        "EvidenceSection": {
            "type": "object",
            "additionalProperties": False,
            "required": ["summary", "items", "integrity_rules_enforced"],
            "properties": {
                "summary": {"$ref": "#/$defs/NonEmptyString"},
                "items": {"type": "array", "items": {"$ref": "#/$defs/EvidenceItem"}},
                "integrity_rules_enforced": {
                    "type": "array",
                    "minItems": 6,
                    "uniqueItems": True,
                    "items": {
                        "type": "string",
                        "enum": [
                            "SOURCE_IS_NOT_VERIFICATION",
                            "MANIFEST_IS_NOT_EVIDENCE",
                            "HASH_IS_NOT_AUTHENTICITY",
                            "PRESERVE_ORIGINAL_BYTES",
                            "PRESERVE_CHAIN_OF_CUSTODY",
                            "NO_INVENTED_EVIDENCE",
                        ],
                    },
                },
            },
        },
        "LegalElementsSection": {
            "type": "object",
            "additionalProperties": False,
            "required": [
                "crime_category",
                "elements_assessment",
                "no_presumption_of_guilt",
            ],
            "properties": {
                "crime_category": {
                    "type": "string",
                    "enum": [
                        "TORTURE",
                        "GENOCIDE",
                        "CRIMES_AGAINST_HUMANITY",
                        "SLAVERY",
                        "WAR_CRIMES",
                        "OTHER_OR_UNCLASSIFIED",
                    ],
                },
                "elements_assessment": {"$ref": "#/$defs/NonEmptyString"},
                "no_presumption_of_guilt": {"type": "boolean", "const": True},
            },
        },
        "JusCogensSection": {
            "type": "object",
            "additionalProperties": False,
            "required": [
                "applicable",
                "norm_identification",
                "non_derogability_effect",
            ],
            "properties": {
                "applicable": {"type": "boolean"},
                "norm_identification": {"$ref": "#/$defs/NonEmptyString"},
                "non_derogability_effect": {"$ref": "#/$defs/NonEmptyString"},
            },
        },
        "ErgaOmnesSection": {
            "type": "object",
            "additionalProperties": False,
            "required": ["applicable", "obligation_scope", "legal_consequences"],
            "properties": {
                "applicable": {"type": "boolean"},
                "obligation_scope": {"$ref": "#/$defs/NonEmptyString"},
                "legal_consequences": {"$ref": "#/$defs/NonEmptyString"},
            },
        },
        "JurisdictionalBasisSection": {
            "type": "object",
            "additionalProperties": False,
            "required": [
                "independent_basis_established",
                "treaty_basis",
                "customary_basis",
                "national_implementation_basis",
                "temporal_law_check",
            ],
            "properties": {
                "independent_basis_established": {"type": "boolean"},
                "treaty_basis": {"$ref": "#/$defs/NonEmptyString"},
                "customary_basis": {"$ref": "#/$defs/NonEmptyString"},
                "national_implementation_basis": {"$ref": "#/$defs/NonEmptyString"},
                "temporal_law_check": {"$ref": "#/$defs/NonEmptyString"},
            },
        },
        "CompetentAuthoritySection": {
            "type": "object",
            "additionalProperties": False,
            "required": [
                "authority_identified",
                "authority_details",
                "competence_notes",
            ],
            "properties": {
                "authority_identified": {"type": "boolean"},
                "authority_details": {"$ref": "#/$defs/NonEmptyString"},
                "competence_notes": {"$ref": "#/$defs/NonEmptyString"},
            },
        },
        "ProceduralLimitationsSection": {
            "type": "object",
            "additionalProperties": False,
            "required": [
                "presence_of_suspect",
                "double_jeopardy_ne_bis_in_idem",
                "immunities",
                "complementarity",
                "fair_trial_and_legality",
            ],
            "properties": {
                "presence_of_suspect": {"$ref": "#/$defs/NonEmptyString"},
                "double_jeopardy_ne_bis_in_idem": {"$ref": "#/$defs/NonEmptyString"},
                "immunities": {"$ref": "#/$defs/NonEmptyString"},
                "complementarity": {"$ref": "#/$defs/NonEmptyString"},
                "fair_trial_and_legality": {"$ref": "#/$defs/NonEmptyString"},
            },
        },
        "RequestedActionSection": {
            "type": "object",
            "additionalProperties": False,
            "required": ["action_type", "description"],
            "properties": {
                "action_type": {
                    "type": "string",
                    "enum": [
                        "EVIDENCE_VERIFICATION",
                        "CRIMINAL_COMPLAINT_OR_REPORT",
                        "JURISDICTION_INQUIRY",
                        "REMEDY_AND_REHABILITATION_REQUEST",
                        "NONE_PENDING_EVIDENCE",
                    ],
                },
                "description": {"$ref": "#/$defs/NonEmptyString"},
            },
        },
        "RemedyMeasureSection": {
            "type": "object",
            "additionalProperties": False,
            "required": ["available", "measures"],
            "properties": {
                "available": {"type": "boolean"},
                "measures": {
                    "type": "array",
                    "items": {"$ref": "#/$defs/NonEmptyString"},
                },
                "normative_references": {
                    "type": "array",
                    "uniqueItems": True,
                    "items": {"$ref": "#/$defs/NonEmptyString"},
                },
            },
        },
        "UnresolvedQuestion": {
            "type": "object",
            "additionalProperties": False,
            "required": ["question_id", "question", "required_for_resolution"],
            "properties": {
                "question_id": {"$ref": "#/$defs/NonEmptyString"},
                "question": {"$ref": "#/$defs/NonEmptyString"},
                "required_for_resolution": {"$ref": "#/$defs/NonEmptyString"},
            },
        },
    },
}


@pytest.fixture
def sample_report_v130() -> dict:
    return {
        "A©TOR_KEY": "# [⚖ A©tor Declaration]",
        "specification_id": "TI-ULA-UNIVERSAL-JURISDICTION-001",
        "case_id": "CASE-MACHERET-1997-2026",
        "generated_at": "2026-12-04T17:54:00+02:00",
        "final_status": "INSUFFICIENT_EVIDENCE",
        "FACTS": {
            "summary": "Зафиксирован исходный эпизод от 1997-08-18 со статусом USER_ASSERTED и задача проверки материалов дела 1-568/98.",
            "records": [
                {
                    "fact_id": "FACT-1997-08-18-01",
                    "date": "1997-08-18",
                    "description": "Заявленный эпизод предполагаемого применения пыток.",
                    "verification_label": "USER_ASSERTED",
                },
                {
                    "fact_id": "FACT-1998-PROC-01",
                    "date": "1998",
                    "description": "Упоминание материалов дела 1-568/98 для сопоставления с судебными актами, апостилями и медицинскими данными.",
                    "verification_label": "PENDING",
                },
            ],
        },
        "EVIDENCE": {
            "summary": "Первичные архивные, судебные, апостилированные и медицинские документы подлежат проверке.",
            "items": [
                {
                    "evidence_id": "EV-CASE-1-568-98",
                    "source_description": "Первичные материалы дела 1-568/98, судебные документы и апостили.",
                    "verification_label": "PENDING",
                    "chain_of_custody_preserved": False,
                },
                {
                    "evidence_id": "EV-MED-CHRONOLOGY-1997",
                    "source_description": "Медицинские документы для хронологического сопоставления с событием 1997-08-18.",
                    "verification_label": "NOT_VERIFIED",
                    "chain_of_custody_preserved": False,
                },
            ],
            "integrity_rules_enforced": [
                "SOURCE_IS_NOT_VERIFICATION",
                "MANIFEST_IS_NOT_EVIDENCE",
                "HASH_IS_NOT_AUTHENTICITY",
                "PRESERVE_ORIGINAL_BYTES",
                "PRESERVE_CHAIN_OF_CUSTODY",
                "NO_INVENTED_EVIDENCE",
            ],
        },
        "LEGAL_ELEMENTS": {
            "crime_category": "TORTURE",
            "elements_assessment": "Предварительная оценка требует проверки фактов и правовых оснований без признания виновности.",
            "no_presumption_of_guilt": True,
        },
        "JUS_COGENS_STATUS": {
            "applicable": True,
            "norm_identification": "Запрет пыток как императивная норма (jus cogens) в рамках ВДПЧ 1948 и ст. 4 Конституции Республики Молдова.",
            "non_derogability_effect": "Отступление не допускается; само по себе не создаёт автоматическую юрисдикцию.",
        },
        "ERGA_OMNES_STATUS": {
            "applicable": True,
            "obligation_scope": "Обязательства erga omnes в допустимом правовом периметре.",
            "legal_consequences": "Не подменяют проверку самостоятельного процессуального основания.",
        },
        "JURISDICTIONAL_BASIS": {
            "independent_basis_established": False,
            "treaty_basis": "Подлежит проверке применимость договоров на 1997-08-18.",
            "customary_basis": "Подлежит проверке применимость обычного права на 1997-08-18.",
            "national_implementation_basis": "Не подтверждено в отчёте.",
            "temporal_law_check": "Проверка даты 1997-08-18 и принципа nullum crimen sine lege.",
        },
        "COMPETENT_AUTHORITY": {
            "authority_identified": False,
            "authority_details": "Компетентный орган не определён.",
            "competence_notes": "Требуется установление предусмотренной законом компетенции.",
        },
        "PROCEDURAL_LIMITATIONS": {
            "presence_of_suspect": "Требует проверки.",
            "double_jeopardy_ne_bis_in_idem": "Требует проверки, включая дело 1-568/98.",
            "immunities": "Требует оценки.",
            "complementarity": "Требует оценки.",
            "fair_trial_and_legality": "Гарантии справедливого разбирательства и законности (с учётом п. 4–7 резолюции ГА ООН 40/34).",
        },
        "REQUESTED_ACTION": {
            "action_type": "EVIDENCE_VERIFICATION",
            "description": "Собрать и проверить первичные материалы дела 1-568/98 и медицинские документы.",
        },
        "RESTITUTION": {
            "available": False,
            "measures": [
                "Меры реституции определяются после верификации материалов и правовых оснований."
            ],
            "normative_references": [
                "Резолюция ГА ООН 40/34 (Декларация основных принципов правосудия для жертв преступлений и злоупотребления властью), п. 8–11, 18–21",
                "ВДПЧ 1948",
                "ст. 4 Конституции Республики Молдова",
                "ARSIWA 2001 (ст. 34–35)",
                "ILC 2022",
            ],
        },
        "REHABILITATION": {
            "available": False,
            "measures": [
                "Меры реабилитации оцениваются после проверки медицинской хронологии и правовых оснований."
            ],
            "normative_references": [
                "Резолюция ГА ООН 40/34 (Декларация основных принципов правосудия для жертв преступлений и злоупотребления властью), п. 12–17, 18–21",
                "ВДПЧ 1948",
                "ст. 4 Конституции Республики Молдова",
                "ARSIWA 2001 (ст. 36–37)",
                "ILC 2022",
            ],
        },
        "UNRESOLVED_QUESTIONS": [
            {
                "question_id": f"UQ-0{i}",
                "question": f"Контрольный вопрос по пункту/условию {i}",
                "required_for_resolution": f"Требуется для разрешения этапа {i}",
            }
            for i in range(1, 8)
        ],
    }


def test_sample_report_uq01_to_uq07_valid_against_schema_and_batch(
    tmp_path: Path, sample_report_v130: dict
):
    validator = Draft202012Validator(SCHEMA_V1_3_0)
    errors = list(validator.iter_errors(sample_report_v130))
    assert errors == [], (
        f"Ожидался валидный отчёт, получены ошибки: {[e.message for e in errors]}"
    )

    question_ids = [
        item["question_id"] for item in sample_report_v130["UNRESOLVED_QUESTIONS"]
    ]
    assert question_ids == [
        "UQ-01",
        "UQ-02",
        "UQ-03",
        "UQ-04",
        "UQ-05",
        "UQ-06",
        "UQ-07",
    ]

    report_path = tmp_path / "report_case_macheret_v130.json"
    schema_path = tmp_path / "schema_v130.json"
    report_path.write_bytes(
        json.dumps(sample_report_v130, ensure_ascii=False, indent=2).encode("utf-8")
    )
    schema_path.write_bytes(
        json.dumps(SCHEMA_V1_3_0, ensure_ascii=False, indent=2).encode("utf-8")
    )

    # Вместо отсутствующей функции validate_file используем валидацию через validate_batch из validate_batch.py
    report = vb.validate_batch([report_path], schema_path)
    assert report["all_valid"] is True


def test_insufficient_evidence_rejects_empty_unresolved_questions(
    tmp_path: Path, sample_report_v130: dict
):
    invalid_report = copy.deepcopy(sample_report_v130)
    invalid_report["final_status"] = "INSUFFICIENT_EVIDENCE"
    invalid_report["UNRESOLVED_QUESTIONS"] = []

    validator = Draft202012Validator(SCHEMA_V1_3_0)
    assert not validator.is_valid(invalid_report)

    report_path = tmp_path / "invalid_empty_uq.json"
    schema_path = tmp_path / "schema_v130.json"
    report_path.write_bytes(
        json.dumps(invalid_report, ensure_ascii=False, indent=2).encode("utf-8")
    )
    schema_path.write_bytes(
        json.dumps(SCHEMA_V1_3_0, ensure_ascii=False, indent=2).encode("utf-8")
    )

    report = vb.validate_batch([report_path], schema_path)
    assert report["all_valid"] is False


def test_jurisdiction_established_requires_consistent_flags(sample_report_v130: dict):
    contradictory_report = copy.deepcopy(sample_report_v130)
    contradictory_report["final_status"] = "JURISDICTION_ESTABLISHED"
    contradictory_report["JURISDICTIONAL_BASIS"]["independent_basis_established"] = (
        False
    )
    contradictory_report["COMPETENT_AUTHORITY"]["authority_identified"] = True

    validator = Draft202012Validator(SCHEMA_V1_3_0)
    assert not validator.is_valid(contradictory_report)
