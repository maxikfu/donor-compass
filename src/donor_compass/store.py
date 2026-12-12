from collections.abc import Sequence
from datetime import date
from pathlib import Path
from typing import cast

import duckdb

from donor_compass.features import FEATURES_VIEW

type Scalar = str | float | int | bool | date | None
type Row = dict[str, Scalar]

SCHEMA = (
    """
    CREATE TABLE IF NOT EXISTS constituents (
        constituent_id VARCHAR PRIMARY KEY,
        constituent_type VARCHAR,
        zip VARCHAR,
        has_email BOOLEAN,
        has_phone BOOLEAN,
        do_not_solicit BOOLEAN,
        assigned_to VARCHAR,
        first_gift_date DATE,
        first_gift_channel VARCHAR,
        last_gift_date DATE,
        last_gift_amount DOUBLE,
        gift_count INTEGER,
        lifetime_giving_since_2024 DOUBLE,
        largest_gift DOUBLE,
        gave_fy25 BOOLEAN,
        gave_fy26 BOOLEAN,
        gave_fy27_so_far BOOLEAN,
        monthly_status VARCHAR,
        monthly_amount DOUBLE,
        giving_society_fy26 VARCHAR,
        volunteer_hours_last_12_mo DOUBLE,
        events_attended VARCHAR
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS gifts (
        gift_id VARCHAR PRIMARY KEY,
        constituent_id VARCHAR,
        gift_date DATE,
        amount DOUBLE,
        payment_method VARCHAR,
        appeal_code VARCHAR,
        fund VARCHAR,
        gift_type VARCHAR,
        acknowledged BOOLEAN,
        acknowledged_on DATE
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS contacts (
        date DATE,
        constituent_id VARCHAR,
        staff_role VARCHAR,
        contact_type VARCHAR,
        outcome VARCHAR,
        PRIMARY KEY (date, constituent_id, staff_role, contact_type, outcome)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS appeals (
        appeal_code VARCHAR PRIMARY KEY,
        appeal_name VARCHAR,
        channel VARCHAR,
        starts DATE,
        fiscal_year VARCHAR
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS zip_context (
        zip VARCHAR PRIMARY KEY,
        zip_median_income DOUBLE,
        zip_pct_bachelors DOUBLE,
        zip_median_home_value DOUBLE
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS ingest_log (
        sha256 VARCHAR PRIMARY KEY,
        file_name VARCHAR,
        kind VARCHAR,
        rows INTEGER,
        ingested_at TIMESTAMP DEFAULT current_timestamp
    )
    """,
    FEATURES_VIEW,
)


def connect(path: Path, *, read_only: bool = False) -> duckdb.DuckDBPyConnection:
    return duckdb.connect(str(path), read_only=read_only)


def initialize(connection: duckdb.DuckDBPyConnection) -> None:
    for statement in SCHEMA:
        connection.execute(statement)


def to_scalar(value: object) -> Scalar:
    if value is None or isinstance(value, (str, float, int, bool, date)):
        return value
    return str(value)


def fetch(
    connection: duckdb.DuckDBPyConnection, sql: str, parameters: Sequence[Scalar] = ()
) -> list[Row]:
    cursor = connection.execute(sql, list(parameters))
    description = cast("list[tuple[object, ...]]", cursor.description)
    names = [str(column[0]) for column in description]
    records = cast("list[tuple[object, ...]]", cursor.fetchall())
    return [
        {name: to_scalar(value) for name, value in zip(names, record, strict=True)}
        for record in records
    ]


def column_types(connection: duckdb.DuckDBPyConnection, table: str) -> dict[str, str]:
    rows = fetch(
        connection,
        "SELECT column_name, data_type FROM information_schema.columns "
        "WHERE table_name = ? ORDER BY ordinal_position",
        [table],
    )
    return {str(row["column_name"]): str(row["data_type"]) for row in rows}
