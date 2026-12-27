
import re
import requests
import pandas as pd

from datetime import datetime, timezone

from faultline.db import add_telemetry, log_ingestion, connect


BASE_URL = "https://api.thingspeak.com"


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

        if not pd.notna(number):
            return None

        return number

    except (ValueError, TypeError):
        return None


def _field_mapping(channel):
    mapping = {
        "temperature_c": None,
        "vibration_mm_s": None,
        "current_a": None,
        "rpm": None,
    }

    for key, label in channel.items():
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

    if not re.fullmatch(r"\d+", channel_id):
        raise ValueError("Invalid ThingSpeak channel ID.")

    results = int(results)

    if not 1 <= results <= 8000:
        raise ValueError("Records must be between 1 and 8000.")

    params = {"results": results}

    if api_key:
        params["api_key"] = str(api_key).strip()

    url = f"{BASE_URL}/channels/{channel_id}/feeds.json"

    response = requests.get(
        url,
        params=params,
        timeout=20
    )

    response.raise_for_status()

    data = response.json()

    if not isinstance(data, dict) or not data.get("channel"):
        raise ValueError(
            "Channel not found, inaccessible, or invalid API response."
        )

    channel = data["channel"]
    feeds = data.get("feeds", [])

    if not feeds:
        raise ValueError("This channel has no available observations.")

    mapping = _field_mapping(channel)

    received = len(feeds)
    inserted = 0
    latest = None

    for feed in feeds:
        timestamp = feed.get("created_at")

        if not timestamp:
            continue

        latest = max(
            latest or timestamp,
            timestamp
        )

        payload = {
            "channel_id": channel_id,
            "entry_id": feed.get("entry_id"),
            "raw_fields": feed,
        }

        values = {}

        for metric, field in mapping.items():
            values[metric] = (
                _numeric(feed.get(field))
                if field else None
            )

        source = f"thingspeak:{channel_id}"

        # Avoid inserting the same channel observation twice.
        with connect() as con:
            exists = con.execute(
                """
                SELECT 1 FROM telemetry
                WHERE source = ? AND observed_at = ?
                LIMIT 1
                """,
                (source, timestamp)
            ).fetchone()

        if exists:
            continue

        add_telemetry(
            observed_at=timestamp,
            source=source,
            temperature_c=values["temperature_c"],
            vibration_mm_s=values["vibration_mm_s"],
            current_a=values["current_a"],
            rpm=values["rpm"],
            payload=payload,
        )

        inserted += 1

    log_ingestion(
        source=f"thingspeak:{channel_id}",
        received=received,
        inserted=inserted,
        status="success",
        message="ThingSpeak REST API ingestion"
    )

    return {
        "received": received,
        "inserted": inserted,
        "latest_observation": latest,
        "channel": channel,
    }
