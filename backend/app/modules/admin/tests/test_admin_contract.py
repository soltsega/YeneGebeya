"""Contract tests verifying the admin module and full OpenAPI coverage."""

import json
from pathlib import Path

from app.main import app

OPENAPI_PATH = Path(__file__).resolve().parents[5] / "docs" / "openapi.json"


def _paths_and_methods(spec: dict) -> set[tuple[str, str]]:
    pairs: set[tuple[str, str]] = set()
    for path, methods in spec["paths"].items():
        for method in methods:
            if method.lower() in {"get", "post", "put", "patch", "delete"}:
                pairs.add((method.upper(), path))
    return pairs


def _admin_operations(spec: dict) -> dict[str, tuple[str, str]]:
    ops: dict[str, tuple[str, str]] = {}
    for path, methods in spec["paths"].items():
        for method, meta in methods.items():
            if isinstance(meta, dict) and "reports and admin" in meta.get("tags", []):
                ops[meta["operationId"]] = (method.upper(), path)
    return ops


def test_all_63_openapi_paths_and_methods_registered() -> None:
    documented = _paths_and_methods(
        json.loads(OPENAPI_PATH.read_text(encoding="utf-8"))
    )
    live = _paths_and_methods(app.openapi())

    missing = documented - live
    assert not missing, f"Missing OpenAPI endpoints: {sorted(missing)}"


def test_admin_operations_match_openapi() -> None:
    documented = _admin_operations(json.loads(OPENAPI_PATH.read_text(encoding="utf-8")))
    live = _admin_operations(app.openapi())
    assert live == documented


def test_admin_schemas_present() -> None:
    schemas = app.openapi()["components"]["schemas"]
    for name in (
        "ReportCreate",
        "ReportOut",
        "TargetPreview",
        "ReportDetail",
        "RemoveIn",
        "SuspendIn",
        "AdminUserOut",
        "CategoryAdmin",
        "CategoryCreate",
        "CategoryUpdate",
        "AdminActionOut",
        "OwnerCard",
        "ErrorResponse",
    ):
        assert name in schemas, f"Missing schema {name}"
