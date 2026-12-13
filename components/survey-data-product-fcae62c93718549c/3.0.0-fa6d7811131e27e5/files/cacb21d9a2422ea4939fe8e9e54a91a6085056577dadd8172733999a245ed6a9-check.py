"""Validate SQLite bytes, schema constraints, referential integrity, and SQL reports."""
import base64
import hashlib
import json
import sqlite3
import tempfile
from pathlib import Path

RES = Path(__file__).resolve().parent / "resources"
HASHES = {
    "person.csv": "7dbcaa538cadc97184606584550bf0937d8755f55835f3a445af003c7257d488",
    "site.csv": "f6a36635e49c4a1415427849887c465358841d1b6e4aba5aa2a358231516e46a",
    "survey.csv": "9a22b1b5265176b570d18f99763ba54c5b91aaa2354c6d95ff09e74bfb395b17",
    "visited.csv": "d29fa519099c31a912d765e16577164a9dcad5556e23ad62738139aa26d823b0",
}
DATABASE_SHA256 = "52764c2db95c0de5ba1e4ffcf12ae1db5f430c88cf2644854ae76f759939472b"


def check(outputs, parameters):
    temporary = None
    try:
        request = outputs.get("request", parameters["inputs"]["request"])
        result = outputs["result"]
        if "request" in outputs and request != parameters["inputs"]["request"]:
            return False
        if request["report"] != result["report_name"] or result["source_sha256"] != HASHES:
            return False
        if any(hashlib.sha256((RES / name).read_bytes()).hexdigest() != digest for name, digest in HASHES.items()):
            return False
        raw = base64.b64decode(result["database_base64"], validate=True)
        if (hashlib.sha256(raw).hexdigest() != result["database_sha256"]
                or result["database_sha256"] != DATABASE_SHA256
                or (RES / "antarctic-survey.sqlite").read_bytes() != raw):
            return False
        temporary = tempfile.TemporaryDirectory()
        path = Path(temporary.name) / "product.sqlite"
        path.write_bytes(raw)
        conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        if conn.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            return False
        if conn.execute("PRAGMA foreign_key_check").fetchall():
            return False
        expected_counts = {"Person": 5, "Site": 3, "Visited": 8, "Survey": 21}
        actual_counts = {table: conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0] for table in expected_counts}
        if result["row_counts"] != expected_counts or actual_counts != expected_counts:
            return False
        if request["report"] == "inventory":
            missing = conn.execute("SELECT count(*) FROM Survey WHERE person IS NULL").fetchone()[0]
            missing_dates = conn.execute("SELECT count(*) FROM Visited WHERE dated IS NULL").fetchone()[0]
            groups = conn.execute("SELECT quant,count(*),avg(reading),min(reading),max(reading) FROM Survey GROUP BY quant ORDER BY quant").fetchall()
            report = {"table_rows": expected_counts, "survey_missing_person_rows": missing,
                      "visit_missing_date_rows": missing_dates,
                      "quantities": [dict(quant=q,count=c,mean=avg,minimum=low,maximum=high) for q,c,avg,low,high in groups]}
        elif request["report"] == "radiation_by_site":
            rows = conn.execute("""SELECT Site.name,count(Survey.reading),avg(Survey.reading),min(Survey.reading),max(Survey.reading)
                FROM Site JOIN Visited ON Site.name=Visited.site JOIN Survey ON Visited.ident=Survey.taken
                WHERE Survey.quant='rad' GROUP BY Site.name ORDER BY Site.name""").fetchall()
            report = {"rows": [dict(site=n,count=c,mean=avg,minimum=low,maximum=high) for n,c,avg,low,high in rows]}
        else:
            return False
        return result["report"] == report and result["foreign_key_violations"] == 0 and result["integrity_check"] == "ok"
    except (KeyError, ValueError, TypeError, OSError, sqlite3.Error):
        return False
    finally:
        if temporary is not None:
            temporary.cleanup()
