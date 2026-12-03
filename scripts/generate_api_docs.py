"""Writes docs/api.md from the application's OpenAPI schema.

Run from backend/:  python ../scripts/generate_api_docs.py
"""

from pathlib import Path

from app.core.config import Settings
from app.main import create_app

settings = Settings(
    jwt_secret="documentation-only-secret-" + "x" * 32,
    postgres_user="unused",
    postgres_password="unused",
    postgres_db="unused",
)
schema = create_app(settings).openapi()


def type_name(node: dict) -> str:
    if "$ref" in node:
        return node["$ref"].rsplit("/", 1)[-1]
    if "anyOf" in node:
        return " or ".join(type_name(option) for option in node["anyOf"])
    if "enum" in node:
        return " / ".join(f"`{value}`" for value in node["enum"])
    if node.get("type") == "array":
        return f"list of {type_name(node.get('items', {}))}"
    return node.get("format") or node.get("type", "object")


lines = [
    "# API reference",
    "",
    "Generated from the OpenAPI schema by `scripts/generate_api_docs.py`; do not edit by hand.",
    "Interactive documentation is served by a running API at http://localhost:8000/docs.",
    "",
    "Send `Authorization: Bearer <access_token>` on every request except registration, login,",
    "health checks and signed audio URLs. Errors share one shape:",
    "",
    "```json",
    '{"error": {"code": "not_found", "message": "...", "details": null, "request_id": "..."}}',
    "```",
    "",
    "## Endpoints",
    "",
]
for path, operations in schema["paths"].items():
    for method, operation in operations.items():
        lines += [f"### `{method.upper()} {path}`", ""]
        text = operation.get("description") or operation.get("summary", "")
        lines += [text, ""]
        parameters = operation.get("parameters", [])
        if parameters:
            names = ", ".join(
                f"`{p['name']}` ({p['in']}{', required' if p.get('required') else ''})"
                for p in parameters
            )
            lines.append(f"- Parameters: {names}")
        for content_type, content in operation.get("requestBody", {}).get("content", {}).items():
            if content_type == "application/json":
                lines.append(f"- Body: {type_name(content['schema'])}")
        if path == "/api/v1/tracks" and method == "post":
            lines.append("- Body (multipart/form-data): `file` (required), `title` (optional)")
        responses = []
        for status, response in operation["responses"].items():
            content = response.get("content", {}).get("application/json", {}).get("schema")
            body = f" {type_name(content)}" if content and status.startswith("2") else ""
            responses.append(f"{status}{body}")
        lines += [f"- Responses: {', '.join(responses)}", ""]

lines += ["## Models", ""]
for name, model in sorted(schema["components"]["schemas"].items()):
    properties = model.get("properties")
    if not properties:
        continue
    required = set(model.get("required", []))
    lines += [f"### {name}", "", "| Field | Type | Required |", "|---|---|---|"]
    for field, node in properties.items():
        lines.append(f"| `{field}` | {type_name(node)} | {'yes' if field in required else 'no'} |")
    lines.append("")

target = Path(__file__).resolve().parents[1] / "docs" / "api.md"
target.write_text("\n".join(lines), encoding="utf-8")
print(f"Wrote {target}")
