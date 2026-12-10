import unittest
import copy
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent))

from validator import validate_registry
from tests.conftest import write_registry

class TestValidator(unittest.TestCase):
    def setUp(self):
        self.valid_registry = {
            "registry_id": "REG-001",
            "references": [
                {
                    "reference_id": "REF-0001",
                    "reference_type": "event_log",
                    "title": "Error"
                }
            ],
            "entries": [
                {
                    "id": "F-001",
                    "category": "fact",
                    "status": "confirmed",
                    "confidence": 100,
                    "statement": "Error received"
                },
                {
                    "id": "C-001",
                    "category": "conclusion",
                    "status": "supported",
                    "confidence": 90,
                    "statement": "Inference"
                }
            ],
            "relations": [
                {
                    "relation_id": "REL-0001",
                    "source_id": "REF-0001",
                    "target_id": "F-001",
                    "relation_type": "confirms"
                },
                {
                    "relation_id": "REL-0002",
                    "source_id": "F-001",
                    "target_id": "C-001",
                    "relation_type": "supports"
                }
            ]
        }

    def test_valid_registry(self):
        path = write_registry(self.valid_registry)
        errors = validate_registry(path)
        self.assertEqual(errors, [])

    def test_broken_target_reference(self):
        data = copy.deepcopy(self.valid_registry)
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
        self.assertTrue(any("unknown target" in e for e in errors))

    def test_broken_source_reference(self):
        data = copy.deepcopy(self.valid_registry)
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
        self.assertTrue(any("unknown source" in e for e in errors))

    def test_self_loop(self):
        data = copy.deepcopy(self.valid_registry)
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
        self.assertTrue(any("self-loop" in e.lower() for e in errors))

    def test_simple_cycle(self):
        data = copy.deepcopy(self.valid_registry)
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
        self.assertTrue(any("cycle detected" in e.lower() for e in errors))

    def test_fact_without_confirmation(self):
        data = copy.deepcopy(self.valid_registry)
        data["relations"] = [
            r for r in data["relations"] if r["relation_type"] != "confirms"
        ]
        path = write_registry(data)
        errors = validate_registry(path)
        self.assertTrue(any("fact has no incoming" in e.lower() for e in errors))

    def test_duplicate_entry_id(self):
        data = copy.deepcopy(self.valid_registry)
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
        self.assertTrue(any("duplicate id" in e.lower() for e in errors))

    def test_duplicate_reference_id(self):
        data = copy.deepcopy(self.valid_registry)
        data["references"].append(
            {
                "reference_id": "REF-0001",
                "reference_type": "event_log",
                "title": "Duplicate"
            }
        )
        path = write_registry(data)
        errors = validate_registry(path)
        self.assertTrue(any("duplicate id" in e.lower() for e in errors))

    def test_duplicate_relation_id(self):
        data = copy.deepcopy(self.valid_registry)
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
        self.assertTrue(any("duplicate id" in e.lower() for e in errors))

if __name__ == "__main__":
    unittest.main()
