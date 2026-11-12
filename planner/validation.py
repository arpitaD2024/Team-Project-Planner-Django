import json
import re
from datetime import datetime, timezone
from .exceptions import ValidationError

_CONTROL = re.compile(r"[\x00-\x1f\x7f]")

def parse_request(raw, required=()):
    if not isinstance(raw, str):
        raise ValidationError("Request must be a JSON string")
    try:
        value = json.loads(raw, parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
    except (json.JSONDecodeError, ValueError) as exc:
        raise ValidationError("Request contains invalid JSON") from exc
    if not isinstance(value, dict):
        raise ValidationError("JSON request must be an object")
    missing = [key for key in required if key not in value]
    if missing:
        raise ValidationError("Missing required field(s): " + ", ".join(missing))
    return value

def json_result(value):
    return json.dumps(value, ensure_ascii=False)

def clean_text(value, field, maximum, allow_empty=False):
    if not isinstance(value, str):
        raise ValidationError(f"{field} must be a string")
    value = value.strip()
    if not value and not allow_empty:
        raise ValidationError(f"{field} cannot be empty")
    if len(value) > maximum:
        raise ValidationError(f"{field} cannot exceed {maximum} characters")
    if _CONTROL.search(value):
        raise ValidationError(f"{field} cannot contain control characters")
    return value

def required_id(value, field="id"):
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"{field} must be a non-empty string")
    return value.strip()

def timestamp(value=None):
    if value is None or value == "":
        return datetime.now(timezone.utc).isoformat(timespec="seconds")
    if not isinstance(value, str):
        raise ValidationError("creation_time must be an ISO-8601 string")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValidationError("creation_time must be a valid ISO-8601 date/time") from exc
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc).isoformat(timespec="seconds")
