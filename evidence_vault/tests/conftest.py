import copy
import json
import tempfile

import pytest


@pytest.fixture
def valid_registry():

    return {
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


def write_registry(data):

    fh = tempfile.NamedTemporaryFile(
        mode="w",
        suffix=".json",
        delete=False,
        encoding="utf-8"
    )

    json.dump(
        data,
        fh,
        ensure_ascii=False,
        indent=2
    )

    fh.close()

    return fh.name
