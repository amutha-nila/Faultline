
import math
import re

import requests
import pandas as pd

from faultline.db import add_telemetry, log_ingestion


BASE_URL = "https://api.thingspeak.com"


def _log_failure(source, message, received=0, inserted=0):
    """Record a failed ingestion attempt without hiding the original error."""
    try:
        log_ingestion(
            source=source,
            received=received,
            inserted=inserted,
            status="failed",
            message=str(message)[:500],
        )
    except Exception:
        # Preserve the original connector exception.
        pass


def freshness_status(timestamp):
    try:
        observed = pd.Timestamp(timestamp)

        if pd.isna(observed):
            return "UNKNOWN"

        if observed.tzinfo is None:
            observed = observed.tz_localize("UTC")
        else:
            observed = observed.tz_convert("UTC")

        age = (
            pd.Timestamp.now(tz="UTC") - observed
        ).total_seconds()

        if age < -60:
            return "UNKNOWN"
        if age <= 300:
            return "LIVE"
        if age <= 3600:
            return "DELAYED"

        return "STALE"

    except (ValueError, TypeError, OverflowError):
        return "UNKNOWN"


def _numeric(value):
    try:
        if value is None or str(value).strip() == "":
            return None

        number = float(value)

        if not math.isfinite(number):
            return None

        return number

    except (ValueError, TypeError, OverflowError):
        return None


def _field_mapping(channel):
    mapping = {
        "temperature_c": None,
        "vibration_mm_s": None,
        "current_a": None,
        "rpm": None,
    }

    for key, label in channel.items():
        if not isinstance(key, str):
            continue

        if not key.startswith("field") or not label:
            continue

        label = str(label).lower()
        field_number = key.replace("field", "")

        if "temperature" in label or "temp" in label:
            mapping["temperature_c"] = "field" + field_number

        elif "vibration" in label:
            mapping["vibration_mm_s"] = "field" + field_number

        elif "current" in label or "amp" in label:
            mapping["current_a"] = "field" + field_number

        elif "rpm" in label or "speed" in label:
            mapping["rpm"] = "field" + field_number

    return mapping


def fetch_thingspeak(channel_id, results=100, api_key=None):
    channel_id = str(channel_id).strip()
    source = f"thingspeak:{channel_id or 'unknown'}"

    # Keep counters outside try so partial progress survives failures.
    received = 0
    inserted = 0

    try:
        if not re.fullmatch(r"\d+", channel_id):
            raise ValueError("Invalid ThingSpeak channel ID.")

        try:
            results = int(results)
        except (ValueError, TypeError, OverflowError):
            raise ValueError("Records must be a valid integer.")

        if not 1 <= results <= 8000:
            raise ValueError("Records must be between 1 and 8000.")

        params = {"results": results}

        if api_key:
            params["api_key"] = str(api_key).strip()

        url = f"{BASE_URL}/channels/{channel_id}/feeds.json"

        response = requests.get(
            url,
            params=params,
            timeout=20,
        )
        response.raise_for_status()

        data = response.json()

        if not isinstance(data, dict):
            raise ValueError("Invalid ThingSpeak API response.")

        channel = data.get("channel")

        if not isinstance(channel, dict) or not channel:
            raise ValueError(
                "Channel not found, inaccessible, or invalid API response."
            )

        feeds = data.get("feeds")

        if not isinstance(feeds, list):
            raise ValueError("Invalid ThingSpeak feeds response.")

        if not feeds:
            raise ValueError("This channel has no available observations.")

        # Record the full batch size before processing any feed.
        received = len(feeds)

        mapping = _field_mapping(channel)

        rejected = 0
        latest_timestamp = None
        latest_original = None

        for feed in feeds:
            if not isinstance(feed, dict):
                rejected += 1
                continue

            timestamp = feed.get("created_at")

            if not timestamp:
                rejected += 1
                continue

            parsed_timestamp = pd.to_datetime(
                timestamp,
                utc=True,
                errors="coerce",
            )

            if pd.isna(parsed_timestamp):
                rejected += 1
                continue

            if (
                latest_timestamp is None
                or parsed_timestamp > latest_timestamp
            ):
                latest_timestamp = parsed_timestamp
                latest_original = timestamp

            payload = {
                "channel_id": channel_id,
                "entry_id": feed.get("entry_id"),
                "raw_fields": feed,
            }

            values = {
                metric: (
                    _numeric(feed.get(field))
                    if field
                    else None
                )
                for metric, field in mapping.items()
            }

            inserted_record = add_telemetry(
                observed_at=timestamp,
                source=source,
                temperature_c=values["temperature_c"],
                vibration_mm_s=values["vibration_mm_s"],
                current_a=values["current_a"],
                rpm=values["rpm"],
                payload=payload,
            )

            # Count only records actually inserted.
            if inserted_record:
                inserted += 1

        if rejected:
            status = "partial"
            message = (
                f"ThingSpeak ingestion completed with "
                f"{rejected} rejected records."
            )
        else:
            status = "success"
            message = "ThingSpeak REST API ingestion"

        log_ingestion(
            source=source,
            received=received,
            inserted=inserted,
            status=status,
            message=message,
        )

        return {
            "received": received,
            "inserted": inserted,
            "latest_observation": latest_original,
            "channel": channel,
        }

    except Exception as exc:
        _log_failure(
            source,
            exc,
            received=received,
            inserted=inserted,
        )
        raise
