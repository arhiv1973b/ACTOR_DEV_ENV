import hashlib
import json
from pathlib import Path
import pytest

import validate_batch as vb


SCHEMA_DRAFT_2020_12 = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "type": "object",
    "additionalProperties": False,
    "required": ["title", "status", "legal_scope", "blocks"],
    "properties": {
        "title": {
            "type": "string",
            "const": "ПРИНЦИП ИМПЕРАТИВНОСТИ И ОБЯЗАТЕЛЬСТВ ERGA OMNES",
        },
        "status": {
            "type": "string",
            "enum": ["canonical_draft", "verified_draft", "final"],
        },
        "legal_scope": {
            "type": "object",
            "additionalProperties": False,
            "required": [
                "vienna_convention_1969",
                "arsiwa_2001",
                "ilc_conclusions_2022",
            ],
            "properties": {
                "vienna_convention_1969": {"type": "string", "minLength": 1},
                "arsiwa_2001": {"type": "string", "minLength": 1},
                "ilc_conclusions_2022": {"type": "string", "minLength": 1},
            },
        },
        "blocks": {
            "type": "array",
            "minItems": 4,
            "maxItems": 4,
            "items": {"$ref": "#/$defs/Block"},
        },
    },
    "$defs": {
        "NormList": {
            "type": "array",
            "minItems": 1,
            "uniqueItems": True,
            "items": {"type": "string", "minLength": 1},
        },
        "RemediationItem": {
            "type": "object",
            "additionalProperties": False,
            "required": ["number", "label", "norms"],
            "properties": {
                "number": {"type": "integer", "minimum": 1, "maximum": 7},
                "label": {"type": "string", "minLength": 1},
                "norms": {"$ref": "#/$defs/NormList"},
            },
        },
        "Block": {
            "type": "object",
            "additionalProperties": False,
            "required": ["id", "text", "norms"],
            "properties": {
                "id": {
                    "type": "string",
                    "enum": [
                        "non_legalization_of_violation",
                        "assessment_criteria",
                        "remedies_and_reparation",
                        "erga_omnes_obligations",
                    ],
                },
                "text": {"type": "string", "minLength": 1},
                "items": {
                    "type": "array",
                    "minItems": 7,
                    "maxItems": 7,
                    "items": {"$ref": "#/$defs/RemediationItem"},
                },
                "norms": {"$ref": "#/$defs/NormList"},
            },
            "allOf": [
                {
                    "if": {
                        "properties": {"id": {"const": "remedies_and_reparation"}},
                        "required": ["id"],
                    },
                    "then": {"required": ["items"]},
                },
                {
                    "if": {
                        "properties": {
                            "id": {"not": {"const": "remedies_and_reparation"}}
                        },
                        "required": ["id"],
                    },
                    "then": {"properties": {"items": False}},
                },
            ],
        },
    },
}


def make_valid_payload(title_suffix: str = "") -> dict:
    base_text = "Текст нормы" + (f" ({title_suffix})" if title_suffix else "")
    return {
        "title": "ПРИНЦИП ИМПЕРАТИВНОСТИ И ОБЯЗАТЕЛЬСТВ ERGA OMNES",
        "status": "canonical_draft",
        "legal_scope": {
            "vienna_convention_1969": "ВКПМД 1969 (ст. 53)",
            "arsiwa_2001": "ARSIWA 2001 (ст. 30–48)",
            "ilc_conclusions_2022": "ILC 2022 (Закл. 2, 3, 17, 19)",
        },
        "blocks": [
            {
                "id": "non_legalization_of_violation",
                "text": base_text + " 1",
                "norms": ["ВКПМД 1969: ст. 53"],
            },
            {
                "id": "assessment_criteria",
                "text": base_text + " 2",
                "norms": ["ARSIWA 2001: ст. 31"],
            },
            {
                "id": "remedies_and_reparation",
                "text": base_text + " 3",
                "items": [
                    {
                        "number": i,
                        "label": f"Пункт {i}",
                        "norms": ["ARSIWA 2001: ст. 30"],
                    }
                    for i in range(1, 8)
                ],
                "norms": ["ILC 2022: Заключение 19"],
            },
            {
                "id": "erga_omnes_obligations",
                "text": base_text + " 4",
                "norms": ["ILC 2022: Заключение 17"],
            },
        ],
    }


def test_canonical_and_fix_canonical_without_mutating_source(
    tmp_path: Path, monkeypatch
):
    monkeypatch.chdir(tmp_path)
    schema_file = tmp_path / "schema.json"
    schema_file.write_bytes(vb.canonicalize_json_bytes(SCHEMA_DRAFT_2020_12))

    # Неканонический порядок ключей и компактный формат без завершающего \n
    non_canonical_text = json.dumps(
        make_valid_payload("v1"), ensure_ascii=False, sort_keys=False, indent=4
    )
    src_file = tmp_path / "item.json"
    src_bytes = non_canonical_text.encode("utf-8")
    src_file.write_bytes(src_bytes)

    fix_dir = tmp_path / "fixed_out"
    report = vb.validate_batch(
        [src_file],
        schema_file,
        require_canonical=True,
        fix_canonical_dir=fix_dir,
    )

    assert report["all_valid"] is False
    assert report["results"][0]["canonical_json"] is False
    assert report["fixed_files_count"] == 1
    # Исходник не изменён
    assert src_file.read_bytes() == src_bytes

    fixed_copy = fix_dir / "item.json"
    assert fixed_copy.exists()
    fixed_bytes = fixed_copy.read_bytes()
    assert not fixed_bytes.startswith(b"\xef\xbb\xbf")
    assert fixed_bytes.endswith(b"\n")
    assert fixed_bytes == vb.canonicalize_json_bytes(
        json.loads(fixed_bytes.decode("utf-8"))
    )


def test_exclude_and_utf8_bom_detection(tmp_path: Path):
    schema_file = tmp_path / "schema.json"
    schema_file.write_bytes(vb.canonicalize_json_bytes(SCHEMA_DRAFT_2020_12))

    good_file = tmp_path / "good.json"
    good_file.write_bytes(vb.canonicalize_json_bytes(make_valid_payload("good")))

    ignored_file = tmp_path / "ignored.draft.json"
    ignored_file.write_bytes(vb.canonicalize_json_bytes(make_valid_payload("ignored")))

    bom_file = tmp_path / "with_bom.json"
    bom_bytes = b"\xef\xbb\xbf" + vb.canonicalize_json_bytes(make_valid_payload("bom"))
    bom_file.write_bytes(bom_bytes)

    paths = vb.expand_instance_paths(
        [str(tmp_path / "*.json")],
        recursive=False,
        exclude_patterns=["*.draft.json", "schema.json"],
    )
    assert [p.name for p in paths] == ["good.json", "with_bom.json"]

    report = vb.validate_batch(paths, schema_file)
    by_name = {Path(r["file"]).name: r for r in report["results"]}

    assert by_name["good.json"]["valid"] is True
    assert by_name["good.json"]["utf8_bom_absent"] is True
    assert by_name["good.json"]["byte_size"] == len(good_file.read_bytes())

    assert by_name["with_bom.json"]["valid"] is False
    assert by_name["with_bom.json"]["utf8_bom_absent"] is False
    assert any(
        err["path"] == "<encoding>" for err in by_name["with_bom.json"]["errors"]
    )


def test_merkle_proof_verification_and_tamper_detection(tmp_path: Path):
    schema_file = tmp_path / "schema.json"
    schema_file.write_bytes(vb.canonicalize_json_bytes(SCHEMA_DRAFT_2020_12))

    files = []
    for idx in range(3):
        f = tmp_path / f"doc_{idx}.json"
        f.write_bytes(vb.canonicalize_json_bytes(make_valid_payload(f"doc-{idx}")))
        files.append(f)

    report = vb.validate_batch(files, schema_file)
    assert report["all_valid"] is True
    assert report["merkle_leaf_count"] == 3
    assert report["merkle_root"] is not None

    for item in report["results"]:
        assert item["merkle_proof_verified"] is True
        assert (
            vb.verify_merkle_proof(
                item["sha256_raw"],
                item["merkle_proof"],
                report["merkle_root"],
            )
            is True
        )

    # Подмена одного шага в доказательстве должна провалить верификацию
    first = report["results"][0]
    tampered_proof = [dict(step) for step in first["merkle_proof"]]
    assert len(tampered_proof) > 0
    tampered_proof[0]["hash"] = hashlib.sha256(b"tampered").hexdigest()
    assert (
        vb.verify_merkle_proof(
            first["sha256_raw"],
            tampered_proof,
            report["merkle_root"],
        )
        is False
    )
