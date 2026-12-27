"""Classify an exported Fluent MCP tools/list response without calling a server."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

# Roles are hints for the operator to verify against descriptions and live schemas.
GROUPS = {
    "status": "server_info session_status solver_status",
    "discovery": "find_api get_help get_targeted_context list_named_objects find_named_object select_named_objects",
    "inspection": "get_state summarize_setup simulation_report mesh_quality list_fields compare_files screenshot",
    "check_code": "validate_code",
    "connect_or_launch": "connect",
    "launch": "launch_fluent",
    "attach": "connect_to_fluent",
    "replace_input": "read_case read_case_data read_data read_mesh",
    "advance": "iterate dual_time_iterate",
    "save": "write_case write_case_data",
    "tui": "run_tui",
    "code": "run_code execute_python",
    "disconnect": "disconnect",
    "exit": "exit_fluent",
}
ROLES = {k: role for role, names in GROUPS.items() for k in names.split()}


def classify(catalog, *, prefix=""):
    """Match exact names from a single server. Never choose between ambiguous tools."""
    if isinstance(catalog, dict):
        catalog = catalog.get("result", catalog)
    if isinstance(catalog, dict):
        if catalog.get("nextCursor"):
            raise ValueError("Collect all pages of tools/list before classification")
        catalog = catalog.get("tools")
    if not isinstance(catalog, list):
        raise ValueError("Expected a tools array, tools/list result or JSON-RPC response")
    mapped, unresolved, unknown = {}, [], []
    counts = {}
    for item in catalog:
        if not isinstance(item, dict) or not isinstance(item.get("name"), str) or not item["name"].strip():
            raise ValueError("Expected a nonempty tool name")
        name = item["name"]
        if not name.startswith(prefix):
            continue
        key = name[len(prefix):]
        if key not in ROLES:
            unknown.append(name)
            continue
        counts[name] = counts.get(name, 0) + 1
        schema = item.get("inputSchema", item.get("input_schema"))
        if (not isinstance(schema, dict) or schema.get("type") != "object"
                or not isinstance(schema.get("properties", {}), dict)
                or not isinstance(schema.get("required", []), list)
                or any(not isinstance(k, str) or k not in schema.get("properties", {})
                       for k in schema.get("required", []))):
            unresolved.append(name)
            continue
        mapped[name] = {"role": ROLES[key], "required": schema.get("required", []),
                        "parameters": sorted(schema.get("properties", {}))}
    ambiguous = sorted(k for k, v in counts.items() if v > 1)
    for name in ambiguous:
        mapped.pop(name, None)
    return {"scope": "catalog_only", "prefix": prefix, "candidates": mapped,
            "missing_or_unusable_schema": sorted(set(unresolved)), "ambiguous": ambiguous,
            "other_tools": sorted(unknown), "solver_verified": False, "tools_called": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("catalog", type=Path)
    parser.add_argument("--prefix", default="", help="Exact namespace, for example mcp__fluent__")
    args = parser.parse_args()
    try:
        result = classify(json.loads(args.catalog.read_text(encoding="utf-8-sig")), prefix=args.prefix)
        print(json.dumps(result, indent=2))
        return 0
    except (OSError, ValueError, RecursionError) as exc:
        print(json.dumps({"error": str(exc)}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
