import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from psycopg.rows import dict_row

load_dotenv()


def connect():
    return psycopg.connect(
        host=os.getenv("PGHOST", "127.0.0.1"),
        user="complaintiq",
        dbname="complaintiq",
        password=os.getenv("POSTGRES_PASSWORD"),
        row_factory=dict_row,
        connect_timeout=4,
        options="-c statement_timeout=60000",
    )


if __name__ == "__main__":
    with connect() as db:
        db.execute(Path("migrations/001.sql").read_text())
