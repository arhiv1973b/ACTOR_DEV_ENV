import sys
from pathlib import Path
import copy

# Add evidence_vault parent or current dir to path if needed
sys.path.insert(0, str(Path(__file__).parent.parent))

from validator import validate_registry
from conftest import write_registry


# 1. Валидный реестр
def test_valid_registry(valid_registry):

    path = write_registry(valid_registry)

    errors = validate_registry(path)

    assert errors == []


# 2. Битая ссылка на target
def test_broken_target_reference(valid_registry):

    data = copy.deepcopy(valid_registry)

    data["relations"].append(
        {
            "relation_id": "REL-9999",
            "source_id": "F-001",
            "target_id": "H-999",
            "relation_type": "supports"
        }
    )

    path = write_registry(data)

    errors = validate_registry(path)

    assert any(
        "unknown target" in e
        for e in errors
    )


# 3. Битая ссылка на source
def test_broken_source_reference(valid_registry):

    data = copy.deepcopy(valid_registry)

    data["relations"].append(
        {
            "relation_id": "REL-9999",
            "source_id": "F-999",
            "target_id": "C-001",
            "relation_type": "supports"
        }
    )

    path = write_registry(data)

    errors = validate_registry(path)

    assert any(
        "unknown source" in e
        for e in errors
    )


# 4. Self-loop
def test_self_loop(valid_registry):

    data = copy.deepcopy(valid_registry)

    data["relations"].append(
        {
            "relation_id": "REL-9999",
            "source_id": "F-001",
            "target_id": "F-001",
            "relation_type": "corroborates"
        }
    )

    path = write_registry(data)

    errors = validate_registry(path)

    assert any(
        "self-loop" in e.lower()
        for e in errors
    )


# 5. Простой цикл
def test_simple_cycle(valid_registry):

    data = copy.deepcopy(valid_registry)

    data["relations"].append(
        {
            "relation_id": "REL-9999",
            "source_id": "C-001",
            "target_id": "F-001",
            "relation_type": "supports"
        }
    )

    path = write_registry(data)

    errors = validate_registry(path)

    assert any(
        "cycle detected" in e.lower()
        for e in errors
    )


# 6. Факт без подтверждения
def test_fact_without_confirmation(valid_registry):

    data = copy.deepcopy(valid_registry)

    data["relations"] = [
        r
        for r in data["relations"]
        if r["relation_type"] != "confirms"
    ]

    path = write_registry(data)

    errors = validate_registry(path)

    assert any(
        "fact has no incoming" in e.lower()
        for e in errors
    )


# 7. Дубликат Entry ID
def test_duplicate_entry_id(valid_registry):

    data = copy.deepcopy(valid_registry)

    data["entries"].append(
        {
            "id": "F-001",
            "category": "fact",
            "status": "confirmed",
            "confidence": 100,
            "statement": "Duplicate"
        }
    )

    path = write_registry(data)

    errors = validate_registry(path)

    assert any(
        "duplicate id" in e.lower()
        for e in errors
    )


# 8. Дубликат Reference ID
def test_duplicate_reference_id(valid_registry):

    data = copy.deepcopy(valid_registry)

    data["references"].append(
        {
            "reference_id": "REF-0001",
            "reference_type": "event_log",
            "title": "Duplicate"
        }
    )

    path = write_registry(data)

    errors = validate_registry(path)

    assert any(
        "duplicate id" in e.lower()
        for e in errors
    )


# 9. Дубликат Relation ID
def test_duplicate_relation_id(valid_registry):

    data = copy.deepcopy(valid_registry)

    data["relations"].append(
        {
            "relation_id": "REL-0001",
            "source_id": "F-001",
            "target_id": "C-001",
            "relation_type": "supports"
        }
    )

    path = write_registry(data)

    errors = validate_registry(path)

    assert any(
        "duplicate id" in e.lower()
        for e in errors
    )
