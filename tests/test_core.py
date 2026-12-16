import csv
import io
import zipfile
from datetime import date
from pathlib import Path
from uuid import uuid4

import psycopg
import pytest
from fastapi.testclient import TestClient

from app import db, ingest, main
from app.forecast import evaluate, predict, score


def test_naive():
    y = list(range(45))
    assert predict(y, True) == [33, 34, 35]
    assert predict(y, False) == [44] * 3
    v, h, s, t = evaluate(y)
    assert (v["n"], h["n"], v["mae"], s["mae"], t["bias"]) == (39, 6, 2, 12, -12)
    assert [r["mae"] for r in h["horizons"]] == [1, 2, 3]
    assert evaluate(y[:32]) == []
    assert score([1, -1], [0, 0])["wape"] is None


def test_no_holdout_leakage():
    y = list(range(45))
    for a, b in zip(evaluate(y), evaluate(y[:-6] + [100] * 6)):
        if a["phase"] == "Validation":
            assert a["horizons"] == b["horizons"]


def test_mapping():
    row = dict(
        zip(
            ingest.FIELDS,
            [
                "1",
                "2023-02-01",
                "Credit card or prepaid card",
                "General-purpose credit card",
                " Fees ",
                " X ",
                "",
                "No",
            ],
        )
    )
    seen = set()
    end = date(2024, 1, 1)
    assert ingest.classify(row, end, seen)[1][3:] == ("Cards", "Fees", "X", None, False)
    assert ingest.classify(row, end, seen)[0] == "duplicate"
    row["Sub-product"] = "Prepaid card"
    assert ingest.classify(row, end, set())[0] == "excluded"
    row["Date received"] = "2023-02-29"
    assert ingest.classify(row, end, set())[0] == "rejected"
    with pytest.raises(ValueError):
        ingest.load(csv.DictReader(io.StringIO("wrong\n")), {})


@pytest.fixture
def client(monkeypatch, tmp_path):
    schema = "test_" + uuid4().hex
    with db.connect() as conn:
        conn.execute("CREATE SCHEMA " + schema)
        conn.execute("SET search_path TO " + schema)
        conn.execute(Path("migrations/001.sql").read_text())

    def isolated():
        c = db.connect()
        c.execute("SET search_path TO " + schema)
        return c

    monkeypatch.setattr(main, "connect", isolated)
    monkeypatch.setattr(ingest, "connect", isolated)
    monkeypatch.chdir(tmp_path)
    try:
        with TestClient(main.app) as c:
            yield c
    finally:
        with db.connect() as conn:
            conn.execute("DROP SCHEMA " + schema + " CASCADE")


def test_pipeline(client):
    assert client.get("/api/health").status_code == 200
    assert client.get("/api/ready").status_code == 503
    meta = ingest.run("fixture")
    assert meta == ingest.run("fixture") == client.get("/api/v1/quality").json()
    assert client.get("/api/ready").status_code == 200
    assert meta["source"] == 19534 and meta["accepted"] == 19531
    assert meta["rejected"] == meta["duplicate"] == meta["excluded"] == 1
    assert meta["missing_state"] == 3794
    with ingest.connect() as conn:
        assert conn.execute("SELECT count(*) AS n FROM quarantine").fetchone()["n"] == 2
    url = "/api/v1/overview"
    d = client.get(url).json()
    assert d["total"] == 19531 == sum(x["total"] for x in d["ranking"])
    assert d["months"][-1]["baseline"] == 490.7
    assert d["months"][-1]["delta"] == 93
    assert d["months"][2]["baseline"] is None
    assert len(d["models"]) == 4
    assert client.get(url + "?product=bad").status_code == 422
    assert client.get(url + "?issue=unknown").json()["months"] == []
    assert (
        sum(
            client.get(url + "?product=" + p).json()["total"]
            for p in ["Cards", "Deposits"]
        )
        == 19531
    )
    g = "/api/v1/groups?snapshot=" + meta["id"]
    first = client.get(g).json()
    assert len(first["groups"]) == 15 and first["count"] > 15
    assert first["groups"] != client.get(g + "&offset=15").json()["groups"]
    assert client.get(g + "&search=unknown").json()["count"] == 0
    with pytest.raises(psycopg.errors.UniqueViolation), ingest.connect() as conn:
        conn.execute("INSERT INTO complaints SELECT * FROM complaints LIMIT 1")


def test_zip_gaps_and_rollback(client):
    header = ",".join(ingest.FIELDS) + "\n"
    with zipfile.ZipFile("sample.zip", "w") as z:
        z.writestr(
            "sample.csv", header + "1,2023-01-01,Credit card,,Billing,Example,,Yes\n"
        )
    meta = ingest.run("sample.zip", "2024-01-01")
    d = client.get("/api/v1/overview").json()
    assert d["total"] == 1 and not d["complete"] and not d["models"]
    Path("empty.csv").write_text(header)
    with pytest.raises(ValueError):
        ingest.run("empty.csv", "2024-01-01")
    assert client.get("/api/v1/quality").json() == meta
