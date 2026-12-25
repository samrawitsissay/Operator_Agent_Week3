from datetime import datetime, timezone


def parse_utc_datetime(value, field_name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} is required.")

    try:
        parsed = datetime.fromisoformat(
            value.replace("Z", "+00:00")
        )
    except ValueError:
        raise ValueError(f"{field_name} must be a valid ISO timestamp.")

    if parsed.tzinfo is None:
        raise ValueError(f"{field_name} must include a timezone.")

    return parsed.astimezone(timezone.utc)


def validate_world_expiry(expires_at):
    expiry = parse_utc_datetime(expires_at, "world.expires_at")

    if expiry <= datetime.now(timezone.utc):
        raise ValueError("World operator token has expired.")

    return expiry
