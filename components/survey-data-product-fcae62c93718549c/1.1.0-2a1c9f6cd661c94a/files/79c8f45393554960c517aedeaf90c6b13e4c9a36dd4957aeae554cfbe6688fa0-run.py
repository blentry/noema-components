"""Build a pinned, normalized SQLite survey data product and run named reports."""
import base64
import csv
import hashlib
import io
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


def _source_rows(name):
    raw = (RES / name).read_bytes()
    if hashlib.sha256(raw).hexdigest() != HASHES[name]:
        raise ValueError(f"source material {name} digest mismatch")
    return list(csv.reader(io.StringIO(raw.decode("utf-8"))))


def _make_database(path):
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA page_size=4096")
    conn.execute("PRAGMA journal_mode=OFF")
    conn.execute("PRAGMA synchronous=OFF")
    conn.execute("PRAGMA foreign_keys=ON")
    conn.executescript("""
        CREATE TABLE Person(ident TEXT PRIMARY KEY, personal TEXT NOT NULL, family TEXT NOT NULL);
        CREATE TABLE Site(name TEXT PRIMARY KEY, lat REAL NOT NULL, long REAL NOT NULL);
        CREATE TABLE Visited(ident INTEGER PRIMARY KEY, site TEXT NOT NULL REFERENCES Site(name), dated TEXT);
        CREATE TABLE Survey(
            survey_id INTEGER PRIMARY KEY,
            taken INTEGER NOT NULL REFERENCES Visited(ident),
            person TEXT REFERENCES Person(ident),
            quant TEXT NOT NULL CHECK(quant IN ('rad','sal','temp')),
            reading REAL NOT NULL
        );
        CREATE INDEX survey_quant_taken ON Survey(quant, taken);
    """)
    persons = [(row[0], row[1], row[2]) for row in _source_rows("person.csv")]
    sites = [(row[0], float(row[1]), float(row[2])) for row in _source_rows("site.csv")]
    visits = [(int(row[0]), row[1], row[2] or None) for row in _source_rows("visited.csv")]
    surveys = [(int(row[0]), row[1] or None, row[2], float(row[3])) for row in _source_rows("survey.csv")]
    conn.executemany("INSERT INTO Person VALUES(?,?,?)", persons)
    conn.executemany("INSERT INTO Site VALUES(?,?,?)", sites)
    conn.executemany("INSERT INTO Visited VALUES(?,?,?)", visits)
    conn.executemany("INSERT INTO Survey(taken,person,quant,reading) VALUES(?,?,?,?)", surveys)
    conn.commit()
    return conn


def _report(conn, name):
    if name == "inventory":
        counts = dict(conn.execute("SELECT 'Person', count(*) FROM Person UNION ALL SELECT 'Site',count(*) FROM Site UNION ALL SELECT 'Visited',count(*) FROM Visited UNION ALL SELECT 'Survey',count(*) FROM Survey"))
        missing = conn.execute("SELECT count(*) FROM Survey WHERE person IS NULL").fetchone()[0]
        null_visit_dates = conn.execute("SELECT count(*) FROM Visited WHERE dated IS NULL").fetchone()[0]
        return {"table_rows": counts, "survey_missing_person_rows": missing,
                "visit_missing_date_rows": null_visit_dates,
                "quantities": [dict(quant=q, count=n, mean=mean, minimum=low, maximum=high)
                               for q,n,mean,low,high in conn.execute(
                                   "SELECT quant,count(*),avg(reading),min(reading),max(reading) FROM Survey GROUP BY quant ORDER BY quant") ]}
    if name == "radiation_by_site":
        rows = conn.execute("""SELECT Site.name, count(Survey.reading), avg(Survey.reading), min(Survey.reading), max(Survey.reading)
            FROM Site JOIN Visited ON Site.name=Visited.site JOIN Survey ON Visited.ident=Survey.taken
            WHERE Survey.quant='rad' GROUP BY Site.name ORDER BY Site.name""").fetchall()
        return {"rows": [{"site": n, "count": c, "mean": avg, "minimum": low, "maximum": high}
                          for n,c,avg,low,high in rows]}
    raise ValueError("report must be inventory or radiation_by_site")


def run(inputs, parameters):
    if type(inputs) is not dict or set(inputs) != {"request"}:
        raise ValueError("expected request")
    q = inputs["request"]
    if type(q) is not dict or q.get("report") not in ("inventory", "radiation_by_site"):
        raise ValueError("request.report must name a supported report")
    with tempfile.TemporaryDirectory() as temporary:
        path = Path(temporary) / "survey.sqlite"
        conn = _make_database(path)
        report = _report(conn, q["report"])
        integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
        foreign_key_errors = conn.execute("PRAGMA foreign_key_check").fetchall()
        conn.close()
        data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != DATABASE_SHA256:
        raise ValueError("generated SQLite product differs from the pinned data artifact")
    if (RES / "antarctic-survey.sqlite").read_bytes() != data:
        raise ValueError("pinned SQLite data artifact differs from regenerated product")
    if integrity != "ok" or foreign_key_errors:
        raise ValueError("generated data product failed SQLite integrity checks")
    return {"result": {
        "product_filename": "antarctic-survey.sqlite",
        "database_base64": base64.b64encode(data).decode("ascii"),
        "database_sha256": hashlib.sha256(data).hexdigest(),
        "source_sha256": HASHES,
        "row_counts": {"Person": 5, "Site": 3, "Visited": 8, "Survey": 21},
        "integrity_check": integrity,
        "foreign_key_violations": len(foreign_key_errors),
        "report_name": q["report"],
        "report": report,
    }}
