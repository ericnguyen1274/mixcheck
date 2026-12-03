"""Error responses listed in the OpenAPI documentation."""

from app.schemas.common import ErrorResponse

DESCRIPTIONS = {
    401: "Missing or invalid credentials",
    404: "Not found",
    409: "Conflicts with the current state",
    413: "Too large",
    415: "Unsupported format",
    422: "Validation failed",
    429: "Too many attempts",
    503: "An outside service is not set up or not available",
}


def errors(*codes: int) -> dict:
    return {code: {"model": ErrorResponse, "description": DESCRIPTIONS[code]} for code in codes}
