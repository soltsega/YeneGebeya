"""Contract checks for auth and users endpoints."""

import json
from pathlib import Path

from app.main import app

OPENAPI_PATH = Path(__file__).resolve().parents[5] / "docs" / "openapi.json"


def test_auth_and_users_operations_match_openapi() -> None:
    spec = json.loads(OPENAPI_PATH.read_text(encoding="utf-8"))
    live = app.openapi()

    expected_ops = {
        "list_areas",
        "list_categories",
        "register",
        "login",
        "logout",
        "get_me",
        "update_me",
        "change_password",
        "upload_my_photo",
        "get_user",
    }

    documented = {}
    for path, methods in spec["paths"].items():
        for method, meta in methods.items():
            if isinstance(meta, dict) and meta.get("operationId") in expected_ops:
                documented[meta["operationId"]] = (method.upper(), path)

    actual = {}
    for path, methods in live["paths"].items():
        for method, meta in methods.items():
            if isinstance(meta, dict) and meta.get("operationId") in expected_ops:
                actual[meta["operationId"]] = (method.upper(), path)

    assert actual == documented
