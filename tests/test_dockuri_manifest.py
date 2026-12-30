"""Conformance tests for the closed DockURI v1 catalog (`src/dockuri.json`)."""

from __future__ import annotations

import importlib
import json
import sys
import unittest
from collections.abc import Callable
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC_ROOT = REPO_ROOT / "src"
MANIFEST_PATH = SRC_ROOT / "dockuri.json"

EXPECTED_SCHEMA = "wellmanifest.dockuri/manifest/v1"
EXPECTED_APP = "emllm-dun"
EXPECTED_VERSION = "1.0.0"
EXPECTED_REPOSITORY = "https://github.com/emllm/dun"
EXPECTED_AUTHORITY = "catalog_only_no_execution_grant"
EXPECTED_URI_PREFIX = "proc://emllm-dun/"
ALLOWED_EFFECTS = frozenset({"pure"})


def _load_manifest() -> dict[str, Any]:
    raw = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        msg = "Manifest root must be a JSON object"
        raise TypeError(msg)
    return raw


def _assert_schema_closed(schema: Any, location: str = "$") -> None:
    if not isinstance(schema, dict) or not schema:
        msg = f"{location}: schema must be a non-empty object"
        raise AssertionError(msg)
    schema_type = schema.get("type")
    if schema_type == "object":
        if schema.get("additionalProperties") is not False:
            msg = f"{location}: object schema must set additionalProperties=false"
            raise AssertionError(msg)
        props = schema.get("properties")
        if not isinstance(props, dict):
            msg = f"{location}: object schema must declare properties"
            raise AssertionError(msg)
        for key, child in props.items():
            _assert_schema_closed(child, f"{location}.properties.{key}")
    elif schema_type == "array":
        items = schema.get("items")
        if not isinstance(items, dict) or not items:
            msg = f"{location}: array schema must declare non-empty items schema"
            raise AssertionError(msg)
        _assert_schema_closed(items, f"{location}.items")
    elif schema_type not in {"string", "boolean", "integer", "number", "null"}:
        msg = f"{location}: unsupported schema type {schema_type!r}"
        raise AssertionError(msg)


def _assert_matches_schema(value: Any, schema: dict[str, Any], location: str = "$") -> None:
    schema_type = schema.get("type")
    if schema_type == "string":
        if not isinstance(value, str):
            msg = f"{location}: expected str, got {type(value).__name__}"
            raise AssertionError(msg)
        if "minLength" in schema and len(value) < schema["minLength"]:
            msg = f"{location}: string length {len(value)} < minLength {schema['minLength']}"
            raise AssertionError(msg)
    elif schema_type == "array":
        if not isinstance(value, list):
            msg = f"{location}: expected list, got {type(value).__name__}"
            raise AssertionError(msg)
        items_schema = schema.get("items")
        if isinstance(items_schema, dict):
            for idx, item in enumerate(value):
                _assert_matches_schema(item, items_schema, f"{location}[{idx}]")
    elif schema_type == "boolean":
        if not isinstance(value, bool):
            msg = f"{location}: expected bool, got {type(value).__name__}"
            raise AssertionError(msg)
    else:
        msg = f"{location}: unsupported schema type {schema_type!r}"
        raise AssertionError(msg)


def _resolve_runtime_ref(runtime_ref: str) -> Callable[..., Any]:
    src_str = str(SRC_ROOT)
    if src_str not in sys.path:
        sys.path.insert(0, src_str)

    rel_path, symbol_name = runtime_ref.split(":", maxsplit=1)
    prefix = "src/"
    if not rel_path.startswith(prefix):
        msg = f"Unexpected runtime ref root: {runtime_ref}"
        raise ValueError(msg)
    module_path = rel_path[len(prefix) :].removesuffix(".py")
    module_name = module_path.replace("/", ".")
    module = importlib.import_module(module_name)
    target = getattr(module, symbol_name)
    if not callable(target):
        msg = f"Runtime ref is not callable: {runtime_ref}"
        raise TypeError(msg)
    return target  # type: ignore[no-any-return]


class TestDockuriManifest(unittest.TestCase):
    def test_manifest_structure_and_closed_schemas(self) -> None:
        manifest = _load_manifest()

        self.assertEqual(manifest["schema"], EXPECTED_SCHEMA)
        self.assertEqual(manifest["app"], EXPECTED_APP)
        self.assertEqual(manifest["version"], EXPECTED_VERSION)
        self.assertEqual(manifest["repository"], EXPECTED_REPOSITORY)
        self.assertEqual(manifest["authority"], EXPECTED_AUTHORITY)
        self.assertIs(manifest["grants_execution_authority"], False)

        operations = manifest["operations"]
        self.assertIsInstance(operations, list)
        self.assertEqual(len(operations), 6)

        seen_ids: set[str] = set()
        seen_uris: set[str] = set()
        for op in operations:
            self.assertIsInstance(op, dict)
            op_id = op["id"]
            uri = op["uri"]
            description = op["description"]
            effects = op["effects"]
            runtime_ref = op["runtimeRef"]
            input_schema = op["inputSchema"]
            output_schema = op["outputSchema"]

            self.assertIsInstance(op_id, str)
            self.assertTrue(op_id)
            self.assertNotIn(op_id, seen_ids)
            seen_ids.add(op_id)

            self.assertIsInstance(uri, str)
            self.assertTrue(uri.startswith(EXPECTED_URI_PREFIX))
            self.assertTrue(uri.endswith("/v1"))
            self.assertNotIn(uri, seen_uris)
            seen_uris.add(uri)

            self.assertIsInstance(description, str)
            self.assertTrue(description)

            self.assertIsInstance(effects, list)
            self.assertTrue(effects)
            self.assertTrue(set(effects).issubset(ALLOWED_EFFECTS))

            self.assertIsInstance(runtime_ref, str)
            self.assertIn(":", runtime_ref)
            rel_path, symbol_name = runtime_ref.split(":", maxsplit=1)
            self.assertTrue((REPO_ROOT / Path(*rel_path.split("/"))).is_file())
            self.assertTrue(symbol_name)

            _assert_schema_closed(input_schema, f"{op_id}.inputSchema")
            _assert_schema_closed(output_schema, f"{op_id}.outputSchema")

    def test_runtime_refs_resolve_and_invoke_all_six_operations(self) -> None:
        manifest = _load_manifest()
        by_id: dict[str, Callable[..., Any]] = {}
        out_schemas: dict[str, dict[str, Any]] = {}
        for op in manifest["operations"]:
            by_id[op["id"]] = _resolve_runtime_ref(op["runtimeRef"])
            out_schemas[op["id"]] = op["outputSchema"]

        folded = by_id["fold_dun_text"]("Zażółć gęślą jaźń")
        self.assertEqual(folded, "zazolc gesla jazn")
        _assert_matches_schema(folded, out_schemas["fold_dun_text"], "fold_dun_text")

        toks = by_id["tokenize_dun_text"]("Zapisz plik CSV!")
        self.assertEqual(toks, ["zapisz", "plik", "csv"])
        _assert_matches_schema(toks, out_schemas["tokenize_dun_text"], "tokenize_dun_text")

        req_name = by_id["parse_dun_requirement_name"]("PyYAML>=6.0")
        self.assertEqual(req_name, "PyYAML")
        _assert_matches_schema(req_name, out_schemas["parse_dun_requirement_name"], "parse_dun_requirement_name")

        mod_name = by_id["map_dun_dist_to_module"]("beautifulsoup4>=4.12")
        self.assertEqual(mod_name, "bs4")
        _assert_matches_schema(mod_name, out_schemas["map_dun_dist_to_module"], "map_dun_dist_to_module")

        dist_name = by_id["map_dun_module_to_dist"]("yaml.safe_load")
        self.assertEqual(dist_name, "PyYAML")
        _assert_matches_schema(dist_name, out_schemas["map_dun_module_to_dist"], "map_dun_module_to_dist")

        is_std_true = by_id["check_dun_stdlib_module"]("json")
        is_std_false = by_id["check_dun_stdlib_module"]("requests")
        self.assertIs(is_std_true, True)
        self.assertIs(is_std_false, False)
        _assert_matches_schema(is_std_true, out_schemas["check_dun_stdlib_module"], "check_dun_stdlib_module(true)")
        _assert_matches_schema(is_std_false, out_schemas["check_dun_stdlib_module"], "check_dun_stdlib_module(false)")

    def test_output_schema_validator_rejects_invalid_type(self) -> None:
        manifest = _load_manifest()
        std_op = next(op for op in manifest["operations"] if op["id"] == "check_dun_stdlib_module")
        with self.assertRaisesRegex(AssertionError, "expected bool"):
            _assert_matches_schema("not-a-bool", std_op["outputSchema"], "negative.type")


if __name__ == "__main__":
    unittest.main()
