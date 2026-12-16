import json
import logging
import os
from typing import Literal

import psycopg
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .db import connect
from .forecast import evaluate
from .schemas import Overview, Page

app = FastAPI(title="ComplaintIQ")
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("CORS_ORIGINS", "").split(","),
    allow_methods=["GET"],
)


@app.middleware("http")
async def log(request, call_next):
    response = await call_next(request)
    logging.getLogger("uvicorn.error").info(
        json.dumps({"path": request.url.path, "status": response.status_code})
    )
    return response


@app.exception_handler(psycopg.Error)
async def unavailable(request, exc):
    return JSONResponse({"detail": "Database unavailable"}, 503)


@app.get("/api/health")
def health():
    return {"status": "ok"}


def active(db):
    row = db.execute("SELECT manifest FROM snapshots WHERE active").fetchone()
    if not row:
        raise HTTPException(503, "Load a snapshot first")
    return row["manifest"]


@app.get("/api/ready")
def ready():
    with connect() as db:
        meta = active(db)
        if (
            db.execute(
                "SELECT count(*) n FROM complaints WHERE snapshot=%s", (meta["id"],)
            ).fetchone()["n"]
            != meta["accepted"]
        ):
            raise HTTPException(503, "Reconciliation failed")
        return {"status": "ready", "dataset": meta["kind"]}


@app.get("/api/v1/quality")
def quality():
    with connect() as db:
        return active(db)


@app.get("/api/v1/overview", response_model=Overview)
def overview(
    product: Literal["Cards", "Deposits", "All"] = "All",
    issue: str = Query("", max_length=300),
):
    with connect() as db:
        meta = active(db)
        args = {"id": meta["id"], "product": product, "issue": issue}
        filters = """ FROM complaints WHERE snapshot=%(id)s
   AND (%(product)s='All' OR product=%(product)s)"""
        issues = db.execute(
            "SELECT DISTINCT issue" + filters + " ORDER BY issue", args
        ).fetchall()
        filters += " AND (%(issue)s='' OR issue=%(issue)s)"
        months = db.execute(
            """WITH totals AS (
    SELECT date_trunc('month',received) m,count(*) volume,
    count(*) FILTER(WHERE product='Cards') cards,
    count(*) FILTER(WHERE product='Deposits') deposits """
            + filters
            + """ GROUP BY 1)
    SELECT to_char(m,'YYYY-MM') AS month, volume,cards,deposits,
    CASE WHEN row_number() OVER(ORDER BY m)>3 THEN round(avg(volume) OVER(ORDER BY m ROWS BETWEEN 3 PRECEDING AND 1 PRECEDING),1) END baseline,
    volume-lag(volume) OVER(ORDER BY m) delta,
    volume-lag(volume,12) OVER(ORDER BY m) annual FROM totals ORDER BY m""",
            args,
        ).fetchall()
        ranking = db.execute(
            """SELECT issue,count(*) total,
   count(*) filter(where received >= %(last)s::date) recent,
   count(*) filter(where received >= %(last)s::date - interval '1 month' and received < %(last)s::date) previous """
            + filters
            + " GROUP BY issue ORDER BY total DESC,issue",
            dict(args, last=meta["last"][:7] + "-01"),
        ).fetchall()
        y = [m["volume"] for m in months]
        if sum(y) != sum(g["total"] for g in ranking) or (
            product == "All" and not issue and sum(y) != meta["accepted"]
        ):
            raise HTTPException(503, "Totals disagree")

        def index(s):
            return int(s[:4]) * 12 + int(s[5:7])

        complete = len(y) == index(meta["end_exclusive"]) - index(meta["start"])
        if not complete:
            for row in months:
                row.update(delta=None, annual=None, baseline=None)
        return {
            "meta": meta,
            "issues": [i["issue"] for i in issues],
            "months": months,
            "ranking": ranking,
            "total": sum(y),
            "models": evaluate(y) if complete else [],
            "complete": complete,
        }


@app.get("/api/v1/groups", response_model=Page)
def groups(
    snapshot: str = Query(pattern="^[a-f0-9]{64}$"),
    product: Literal["Cards", "Deposits", "All"] = "All",
    issue: str = Query("", max_length=300),
    search: str = Query("", max_length=150),
    offset: int = Query(0, ge=0),
):
    with connect() as db:
        if active(db)["id"] != snapshot:
            raise HTTPException(409, "Snapshot changed. Refresh overview.")
        rows = db.execute(
            """SELECT issue,product,company,state,count(*) total,
    count(*) filter(where timely) timely,count(timely) known,count(*) OVER() AS matches
    FROM complaints WHERE snapshot=%(snapshot)s
    AND (%(product)s='All' OR product=%(product)s)
    AND (%(issue)s='' OR issue=%(issue)s)
    AND strpos(lower(concat_ws(' ',company,state,issue)),lower(%(search)s))>0
    GROUP BY 1,2,3,4 ORDER BY total DESC,1,2,3,4 LIMIT 15 OFFSET %(offset)s""",
            {
                "snapshot": snapshot,
                "product": product,
                "issue": issue,
                "search": search,
                "offset": offset,
            },
        ).fetchall()
        return {"groups": rows, "count": rows[0]["matches"] if rows else 0}
