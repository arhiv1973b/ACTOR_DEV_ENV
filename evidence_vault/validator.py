#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import json
from collections import defaultdict
from pathlib import Path


class ValidationError(Exception):
    pass


CONFIDENCE_RULES = {
    "fact": (90, 100),
    "conclusion": (50, 95),
    "hypothesis": (0, 80),
    "refutation": (70, 100)
}


ALLOWED_RELATIONS = {
    ("reference", "fact"): {"confirms"},
    ("reference", "reference"): {"corroborates"},

    ("fact", "fact"): {"corroborates"},

    ("fact", "conclusion"): {"supports"},
    ("fact", "hypothesis"): {"supports"},

    ("conclusion", "hypothesis"): {"supports"},

    ("fact", "refutation"): {"refutes"},
    ("conclusion", "refutation"): {"refutes"}
}


def load_registry(path):
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def build_indexes(registry):

    entries = {}
    refs = {}
    relations = registry.get("relations", [])

    for entry in registry.get("entries", []):
        entries[entry["id"]] = entry

    for ref in registry.get("references", []):
        refs[ref["reference_id"]] = ref

    return entries, refs, relations


def get_node_type(node_id, entries, refs):

    if node_id in refs:
        return "reference"

    if node_id in entries:
        return entries[node_id]["category"]

    return None


def validate_unique_ids(registry):

    errors = []
    seen = set()

    for ref in registry.get("references", []):

        ref_id = ref["reference_id"]

        if ref_id in seen:
            errors.append(f"Duplicate ID: {ref_id}")

        seen.add(ref_id)

    for entry in registry.get("entries", []):

        entry_id = entry["id"]

        if entry_id in seen:
            errors.append(f"Duplicate ID: {entry_id}")

        seen.add(entry_id)

    for relation in registry.get("relations", []):

        rel_id = relation["relation_id"]

        if rel_id in seen:
            errors.append(f"Duplicate ID: {rel_id}")

        seen.add(rel_id)

    return errors


def validate_confidence(entries):

    errors = []

    for node_id, node in entries.items():

        category = node["category"]

        if category not in CONFIDENCE_RULES:
            errors.append(
                f"{node_id}: unknown category '{category}'"
            )
            continue

        confidence = node["confidence"]

        low, high = CONFIDENCE_RULES[category]

        if confidence < low or confidence > high:
            errors.append(
                f"{node_id}: confidence={confidence}, "
                f"expected {low}-{high}"
            )

    return errors


def validate_relation_references(entries, refs, relations):

    errors = []

    known_nodes = set(entries.keys()) | set(refs.keys())

    for rel in relations:

        src = rel["source_id"]
        dst = rel["target_id"]

        if src not in known_nodes:
            errors.append(
                f"{rel['relation_id']}: unknown source '{src}'"
            )

        if dst not in known_nodes:
            errors.append(
                f"{rel['relation_id']}: unknown target '{dst}'"
            )

    return errors


def validate_no_self_loops(relations):

    errors = []

    for rel in relations:

        if rel["source_id"] == rel["target_id"]:
            errors.append(
                f"{rel['relation_id']}: self-loop detected"
            )

    return errors


def validate_relation_types(entries, refs, relations):

    errors = []

    for rel in relations:

        src_type = get_node_type(
            rel["source_id"],
            entries,
            refs
        )

        dst_type = get_node_type(
            rel["target_id"],
            entries,
            refs
        )

        if src_type is None or dst_type is None:
            continue

        rule_key = (src_type, dst_type)

        if rule_key not in ALLOWED_RELATIONS:

            errors.append(
                f"{rel['relation_id']}: illegal edge "
                f"{src_type} -> {dst_type}"
            )

            continue

        allowed = ALLOWED_RELATIONS[rule_key]

        if rel["relation_type"] not in allowed:

            errors.append(
                f"{rel['relation_id']}: relation "
                f"'{rel['relation_type']}' "
                f"not allowed for "
                f"{src_type}->{dst_type}"
            )

    return errors


def incoming_relations(relations):

    incoming = defaultdict(list)

    for rel in relations:
        incoming[rel["target_id"]].append(rel)

    return incoming


def validate_fact_confirmations(entries, relations):

    errors = []

    incoming = incoming_relations(relations)

    for node_id, node in entries.items():

        if node["category"] != "fact":
            continue

        confirms = [
            r for r in incoming[node_id]
            if r["relation_type"] == "confirms"
        ]

        if not confirms:

            errors.append(
                f"{node_id}: fact has no incoming "
                f"'confirms' relation"
            )

    return errors


def validate_conclusions(entries, relations):

    errors = []

    incoming = incoming_relations(relations)

    for node_id, node in entries.items():

        if node["category"] != "conclusion":
            continue

        supports = [
            r for r in incoming[node_id]
            if r["relation_type"] == "supports"
        ]

        if not supports:

            errors.append(
                f"{node_id}: conclusion has no "
                f"incoming supports relation"
            )

    return errors


def validate_orphans(entries, refs, relations):

    errors = []

    connected = set()

    for rel in relations:
        connected.add(rel["source_id"])
        connected.add(rel["target_id"])

    for node_id in entries:

        if node_id not in connected:
            errors.append(
                f"Orphan entry: {node_id}"
            )

    return errors


def validate_acyclic(entries, refs, relations):
    """
    Проверяем DAG только на аналитических узлах.

    references исключаем из графа.
    """

    graph = defaultdict(list)

    for rel in relations:

        src = rel["source_id"]
        dst = rel["target_id"]

        if src in refs:
            continue

        if dst in refs:
            continue

        graph[src].append(dst)

    visited = set()
    recursion_stack = set()

    def dfs(node):

        if node in recursion_stack:
            raise ValidationError(
                f"Cycle detected at {node}"
            )

        if node in visited:
            return

        recursion_stack.add(node)

        for child in graph.get(node, []):
            dfs(child)

        recursion_stack.remove(node)
        visited.add(node)

    for node_id in entries:
        if node_id not in visited:
            dfs(node_id)


def validate_registry(path):

    registry = load_registry(path)

    entries, refs, relations = build_indexes(
        registry
    )

    errors = []

    errors.extend(
        validate_unique_ids(registry)
    )

    errors.extend(
        validate_confidence(entries)
    )

    errors.extend(
        validate_relation_references(
            entries,
            refs,
            relations
        )
    )

    errors.extend(
        validate_no_self_loops(relations)
    )

    errors.extend(
        validate_relation_types(
            entries,
            refs,
            relations
        )
    )

    errors.extend(
        validate_fact_confirmations(
            entries,
            relations
        )
    )

    errors.extend(
        validate_conclusions(
            entries,
            relations
        )
    )

    errors.extend(
        validate_orphans(
            entries,
            refs,
            relations
        )
    )

    try:
        validate_acyclic(
            entries,
            refs,
            relations
        )

    except ValidationError as exc:
        errors.append(str(exc))

    return errors


def main():

    import sys

    if len(sys.argv) != 2:

        print(
            "Usage: python validator.py "
            "evidence_registry.json"
        )

        raise SystemExit(1)

    registry_path = Path(sys.argv[1])

    errors = validate_registry(
        registry_path
    )

    if errors:

        print("VALIDATION FAILED")
        print()

        for err in errors:
            print(f"- {err}")

        raise SystemExit(2)

    print("VALIDATION PASSED")


if __name__ == "__main__":
    main()
