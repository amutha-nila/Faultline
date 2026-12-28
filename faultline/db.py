
import sqlite3
import json
from contextlib import contextmanager

import pandas as pd

from faultline.config import DB_PATH


PRODUCTION_COLUMNS = [
    "event_date",
    "batch_id",
    "product",
    "line_id",
    "machine_id",
    "shift",
    "units_produced",
    "defects",
    "material_lot",
    "defect_type",
    "source_label",
]


@contextmanager
def connect():
    con = sqlite3.connect(str(DB_PATH), timeout=30)
    con.row_factory = sqlite3.Row

    try:
        yield con
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()


def init_db():
    with connect() as con:
        con.execute("""
            CREATE TABLE IF NOT EXISTS production (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_date TEXT NOT NULL,
                batch_id TEXT NOT NULL,
                product TEXT NOT NULL,
                line_id TEXT NOT NULL,
                machine_id TEXT NOT NULL,
                shift TEXT NOT NULL,
                units_produced INTEGER NOT NULL,
                defects INTEGER NOT NULL,
                material_lot TEXT DEFAULT '',
                defect_type TEXT DEFAULT 'Unspecified',
                source_label TEXT NOT NULL
            )
        """)

        con.execute("""
            CREATE TABLE IF NOT EXISTS capa (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                action_name TEXT NOT NULL,
                line_id TEXT NOT NULL,
                intervention_date TEXT NOT NULL,
                owner TEXT NOT NULL,
                status TEXT NOT NULL,
                description TEXT DEFAULT '',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

        con.execute("""
            CREATE TABLE IF NOT EXISTS telemetry (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                observed_at TEXT NOT NULL,
                source TEXT NOT NULL,
                temperature_c REAL,
                vibration_mm_s REAL,
                current_a REAL,
                rpm REAL,
                payload_json TEXT DEFAULT '{}'
            )
        """)

        con.execute("""
            CREATE TABLE IF NOT EXISTS ingestion_runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source TEXT NOT NULL,
                records_received INTEGER DEFAULT 0,
                records_inserted INTEGER DEFAULT 0,
                status TEXT NOT NULL,
                message TEXT DEFAULT '',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

        con.execute("""
            CREATE INDEX IF NOT EXISTS idx_production_date
            ON production(event_date)
        """)

        con.execute("""
            CREATE INDEX IF NOT EXISTS idx_production_line
            ON production(line_id)
        """)

        con.execute("""
            CREATE INDEX IF NOT EXISTS idx_telemetry_source_time
            ON telemetry(source, observed_at)
        """)

        con.execute("""
            CREATE INDEX IF NOT EXISTS idx_capa_line
            ON capa(line_id)
        """)

        con.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS uq_telemetry_source_observed
            ON telemetry(source, observed_at)
        """)


def _prepare_production(df):
    result = df.copy()

    for col in PRODUCTION_COLUMNS:
        if col not in result.columns:
            if col == "source_label":
                result[col] = "uploaded"
            elif col == "material_lot":
                result[col] = ""
            elif col == "defect_type":
                result[col] = "Unspecified"
            else:
                raise ValueError(f"Missing required column: {col}")

    result = result[PRODUCTION_COLUMNS]

    result["event_date"] = (
        pd.to_datetime(result["event_date"], errors="raise")
        .dt.strftime("%Y-%m-%d")
    )

    return result


def load_production():
    with connect() as con:
        df = pd.read_sql_query(
            "SELECT * FROM production ORDER BY event_date, id",
            con
        )

    if not df.empty:
        df["event_date"] = pd.to_datetime(df["event_date"])

    return df


def replace_production(df):
    data = _prepare_production(df)

    with connect() as con:
        con.execute("DELETE FROM production")

        data.to_sql(
            "production",
            con,
            if_exists="append",
            index=False
        )

    return len(data)


def append_production(df):
    data = _prepare_production(df)

    with connect() as con:
        data.to_sql(
            "production",
            con,
            if_exists="append",
            index=False
        )

    return len(data)


def add_capa(
    action_name,
    line_id,
    intervention_date,
    owner,
    status,
    description=""
):
    with connect() as con:
        con.execute("""
            INSERT INTO capa (
                action_name,
                line_id,
                intervention_date,
                owner,
                status,
                description
            )
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            action_name,
            line_id,
            str(intervention_date),
            owner,
            status,
            description
        ))


def load_capa():
    with connect() as con:
        return pd.read_sql_query(
            "SELECT * FROM capa ORDER BY id DESC",
            con
        )


def add_telemetry(
    observed_at,
    source,
    temperature_c=None,
    vibration_mm_s=None,
    current_a=None,
    rpm=None,
    payload=None
):
    with connect() as con:
        cursor = con.execute("""
            INSERT OR IGNORE INTO telemetry (
                observed_at,
                source,
                temperature_c,
                vibration_mm_s,
                current_a,
                rpm,
                payload_json
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            str(observed_at),
            str(source),
            temperature_c,
            vibration_mm_s,
            current_a,
            rpm,
            json.dumps(payload or {}, default=str)
        ))

        return cursor.rowcount == 1


def load_telemetry(source=None):
    query = "SELECT * FROM telemetry"
    params = ()

    if source is not None:
        query += " WHERE source = ?"
        params = (source,)

    query += " ORDER BY observed_at DESC"

    with connect() as con:
        return pd.read_sql_query(
            query,
            con,
            params=params
        )


def log_ingestion(
    source,
    received,
    inserted,
    status="success",
    message=""
):
    with connect() as con:
        con.execute("""
            INSERT INTO ingestion_runs (
                source,
                records_received,
                records_inserted,
                status,
                message
            )
            VALUES (?, ?, ?, ?, ?)
        """, (
            source,
            received,
            inserted,
            status,
            message
        ))


def load_ingestion_runs():
    with connect() as con:
        return pd.read_sql_query(
            "SELECT * FROM ingestion_runs ORDER BY id DESC",
            con
        )
