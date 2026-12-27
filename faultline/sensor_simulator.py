import argparse
import signal
import time
from datetime import datetime, timezone
import random

from faultline.db import add_telemetry, init_db


_running = True


def _shutdown(*_):
    global _running
    _running = False


def emit(source="simulated:sensor"):
    now = datetime.now(timezone.utc).isoformat()
    payload = {
        "temperature_c": round(random.uniform(20, 35), 3),
        "vibration_mm_s": round(random.uniform(0.1, 8), 3),
        "current_a": round(random.uniform(1, 12), 3),
        "rpm": round(random.uniform(800, 2400), 3),
    }
    add_telemetry(observed_at=now, source=source, payload=payload, **payload)
    return {"observed_at": now, "source": source, **payload}


def main():
    parser = argparse.ArgumentParser(description="Emit explicitly simulated telemetry.")
    parser.add_argument("--interval", type=float, default=5)
    parser.add_argument("--source", default="simulated:sensor")
    args = parser.parse_args()
    if args.interval <= 0:
        parser.error("--interval must be positive")
    signal.signal(signal.SIGINT, _shutdown)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, _shutdown)
    init_db()
    global _running
    _running = True
    print("Starting simulated telemetry; data is not physical sensor measurement.")
    while _running:
        print(emit(args.source))
        time.sleep(args.interval)


if __name__ == "__main__":
    main()
