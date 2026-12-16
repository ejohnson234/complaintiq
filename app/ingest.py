"""One atomic, content-addressed snapshot per extract and reporting window."""

import argparse
import csv
import hashlib
import io
import json
import random
import shutil
import tempfile
import urllib.request
import zipfile
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

from psycopg.types.json import Jsonb

from .db import connect

URL = "https://files.consumerfinance.gov/ccdb/complaints.csv.zip"
PRODUCTS = {
    "Credit card": "Cards",
    "Credit card or prepaid card": "Cards",
    "Checking or savings account": "Deposits",
}
FIELDS = [
    "Complaint ID",
    "Date received",
    "Product",
    "Sub-product",
    "Issue",
    "Company",
    "State",
    "Timely response?",
]
START = date(2023, 1, 1)


def fixture(file):
    rng = random.Random(42)
    writer = csv.writer(file)
    writer.writerow(FIELDS)
    i = 0
    for m in range(45):
        for card in (True, False):
            for _ in range(
                (180 if card else 110)
                + m * 2
                + 45 * (m % 12 in [2, 8])
                + rng.randrange(40)
            ):
                i += 1
                issues = (
                    [
                        "Billing dispute",
                        "Interest charges",
                        "Payment processing",
                        "Account access",
                    ]
                    if card
                    else [
                        "Account access",
                        "Transfers",
                        "Overdraft fees",
                        "Closing an account",
                    ]
                )
                writer.writerow(
                    [
                        i,
                        date(2023 + m // 12, m % 12 + 1, rng.randint(1, 28)),
                        "Credit card" if card else "Checking or savings account",
                        "",
                        rng.choices(issues, [4, 3, 2, 1])[0],
                        rng.choice(["Example Bank A", "Example Bank B"]),
                        rng.choice(["CA", "NY", "TX", "FL", ""]),
                        "Yes" if rng.random() < 0.94 else "No",
                    ]
                )
    writer.writerow([i, "2026-09-01", "Credit card", "", "Billing dispute", "", "", ""])
    writer.writerow(["bad", "invalid", "", "", "", "", "", ""])
    writer.writerow([i + 1, "2023-01-01", "Mortgage", "", "Other", "", "", ""])


def classify(row, end, seen):
    try:
        key = int(row["Complaint ID"])
        day = date.fromisoformat(row["Date received"])
        raw = row["Product"].strip()
        issue = row["Issue"].strip()
        if (
            not 0 < key < 2**63
            or not raw
            or not issue
            or None in row
            or None in row.values()
        ):
            return "rejected", None
    except (TypeError, AttributeError, ValueError):
        return "rejected", None
    if (
        not START <= day < end
        or raw not in PRODUCTS
        or (
            raw == "Credit card or prepaid card"
            and "credit card" not in row["Sub-product"].lower()
        )
    ):
        return "excluded", None
    if key in seen:
        return "duplicate", None
    seen.add(key)
    return "accepted", (
        key,
        day,
        raw,
        PRODUCTS[raw],
        issue,
        row["Company"].strip() or None,
        row["State"].strip() or None,
        {"Yes": True, "No": False}.get(row["Timely response?"].strip()),
    )


def load(reader, meta, acquired=None):
    if len(set(reader.fieldnames or [])) != len(reader.fieldnames or []):
        raise ValueError("Duplicate CSV fields")
    if not set(FIELDS) <= set(reader.fieldnames or []):
        raise ValueError("Missing CFPB columns")
    ident = hashlib.sha256(json.dumps(meta, sort_keys=True).encode()).hexdigest()
    counts = {
        "source": 0,
        "accepted": 0,
        "rejected": 0,
        "duplicate": 0,
        "excluded": 0,
        "missing_state": 0,
        "missing_timely": 0,
    }
    end = date.fromisoformat(meta["end_exclusive"])
    seen = set()
    with connect() as db:
        db.execute("LOCK TABLE snapshots IN SHARE ROW EXCLUSIVE MODE")
        existing = db.execute(
            "SELECT manifest FROM snapshots WHERE id=%s", (ident,)
        ).fetchone()
        if not existing:
            db.execute(
                "INSERT INTO snapshots(id,manifest) VALUES (%s,%s)",
                (ident, Jsonb(meta)),
            )
            quarantine = []
            with db.cursor().copy("COPY complaints FROM STDIN") as out:
                for row in reader:
                    status, data = classify(row, end, seen)
                    counts["source"] += 1
                    counts[status] += 1
                    if status in ("duplicate", "rejected"):
                        quarantine.append((ident, counts["source"], status))
                    if data:
                        counts["missing_state"] += data[-2] is None
                        counts["missing_timely"] += data[-1] is None
                        out.write_row((ident, *data))
            with db.cursor().copy("COPY quarantine FROM STDIN") as out:
                for entry in quarantine:
                    out.write_row(entry)
            audit = db.execute(
                "SELECT count(*) n,min(received)::text first,max(received)::text last FROM complaints WHERE snapshot=%s",
                (ident,),
            ).fetchone()
            if (
                not audit["n"]
                or audit["n"] != counts["accepted"]
                or counts["source"]
                != sum(
                    counts[k] for k in ["accepted", "duplicate", "excluded", "rejected"]
                )
            ):
                raise ValueError("Empty or unreconciled load")
            meta.update(
                counts,
                **audit,
                fields=reader.fieldnames,
                acquired=acquired,
                loaded=datetime.now(UTC).isoformat(),
                id=ident,
            )
            db.execute(
                "UPDATE snapshots SET manifest=%s WHERE id=%s", (Jsonb(meta), ident)
            )
        db.execute("UPDATE snapshots SET active=false WHERE active")
        db.execute("UPDATE snapshots SET active=true WHERE id=%s", (ident,))
        return existing["manifest"] if existing else meta


def run(source, as_of=None):
    root = Path("data")
    root.mkdir(exist_ok=True)
    now = datetime.now(UTC)
    synthetic = source == "fixture"
    if synthetic:
        as_of = "2026-12-01"
    elif source == "download":
        as_of = now.date().isoformat()
    elif not as_of:
        raise ValueError("Supply --as-of YYYY-MM-DD for the extract")
    cutoff = date.fromisoformat(as_of)
    if not synthetic and cutoff > now.date():
        raise ValueError("Future snapshot")
    end = min(date(2027, 1, 1), (cutoff - timedelta(days=60)).replace(day=1))
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        path = Path(tmp) / "extract"
        if synthetic:
            with path.open("w", newline="", encoding="utf8") as f:
                fixture(f)
        elif source == "download":
            with (
                urllib.request.urlopen(URL, timeout=120) as response,
                path.open("wb") as out,
            ):
                shutil.copyfileobj(response, out)
        else:
            shutil.copyfile(source, path)
        with path.open("rb") as f:
            digest = hashlib.file_digest(f, "sha256").hexdigest()
        target = root / digest
        if not target.exists():
            path.rename(target)
        else:
            with target.open("rb") as f:
                if hashlib.file_digest(f, "sha256").hexdigest() != digest:
                    raise ValueError("Snapshot corrupted")
        if (
            not synthetic
            and digest
            == "3f07c94ef92d8229f1a5975fd0f20cf57ed33a54c201cc01286750625a15d623"
        ):
            raise ValueError("Use fixture mode for the bundled synthetic example")
        meta = {
            "kind": "Synthetic" if synthetic else "CFPB",
            "url": "fixture:42" if synthetic else URL,
            "method": source if source in ("fixture", "download") else "local",
            "as_of": as_of,
            "sha256": digest,
            "start": str(START),
            "end_exclusive": str(end),
            "taxonomy": "v1",
            "transform": "v1.1",
            "products": PRODUCTS,
        }
        csv.field_size_limit(10000000)

        def process(stream):
            return load(
                csv.DictReader(
                    io.TextIOWrapper(stream, encoding="utf-8-sig", newline=""),
                    strict=True,
                ),
                meta,
                now.isoformat(),
            )

        if zipfile.is_zipfile(target):
            with zipfile.ZipFile(target) as archive:
                (name,) = [n for n in archive.namelist() if n.lower().endswith(".csv")]
                with archive.open(name) as f:
                    return process(f)
        with target.open("rb") as f:
            return process(f)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", help="fixture, download or official CSV/ZIP path")
    p.add_argument("--as-of")
    print(json.dumps(run(**vars(p.parse_args())), indent=2))
