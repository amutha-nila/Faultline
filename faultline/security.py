import hmac
import pandas as pd

from faultline.config import MAX_UPLOAD_MB


def authenticate(password):
    from faultline.config import ACCESS_PASSWORD

    if not ACCESS_PASSWORD or not password:
        return False

    return hmac.compare_digest(
        str(password),
        str(ACCESS_PASSWORD)
    )


def validate_upload(upload):
    if upload is None:
        raise ValueError("No file was provided.")

    size = getattr(upload, "size", 0)

    if size > MAX_UPLOAD_MB * 1024 * 1024:
        raise ValueError(
            f"File exceeds the {MAX_UPLOAD_MB} MB limit."
        )

    name = getattr(upload, "name", "")

    if not str(name).lower().endswith(".csv"):
        raise ValueError("Only CSV files are accepted.")

    return upload


def safe_text(value, max_length=300):
    text = str(value or "")

    # Remove HTML-like markup and control characters.
    import re
    text = re.sub(r"<[^>]*>", "", text)
    text = "".join(
        char for char in text
        if char.isprintable() or char in "\n\t"
    )

    return text.strip()[:max_length]