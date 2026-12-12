"""Inspect wheel bytes, distribution metadata, RECORD, source members and public results."""
import base64
import csv
from email.parser import BytesParser
import hashlib
import io
from pathlib import Path
import zipfile

RES = Path(__file__).resolve().parent / "resources"


def check(outputs, parameters):
    try:
        r, q = outputs["result"], outputs["request"]
        reference = parameters.get("reference", {})
        v = q["version"]
        if v not in ("1.0.0", "2.0.0") or r["installed_version"] != v or r["canonical_passed"] != 27:
            return False
        if any(r.get(key) != value for key, value in reference.items()):
            return False
        data = base64.b64decode(r["wheel_base64"], validate=True)
        if hashlib.sha256(data).hexdigest() != r["sha256"] or r["filename"] != f"field_roman-{v}-py3-none-any.whl":
            return False
        dist = f"field_roman-{v}.dist-info/"
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            files = z.namelist()
            if sorted(files) != sorted(["field_roman/__init__.py"] + [dist+k for k in ("RECORD","METADATA","WHEEL","LICENSE")]):
                return False
            records = list(csv.reader(z.read(dist+"RECORD").decode().splitlines()))
            if sorted(row[0] for row in records) != sorted(files):
                return False
            for name, digest, size in records:
                if name == dist+"RECORD":
                    if (digest, size) != ("", ""):
                        return False
                else:
                    member = z.read(name)
                    want = base64.urlsafe_b64encode(hashlib.sha256(member).digest()).decode().rstrip("=")
                    if digest != "sha256="+want or size != str(len(member)):
                        return False
            code = (RES / "encoder.py").read_bytes()
            if v == "2.0.0":
                code += b"\n\n" + (RES / "decoder.py").read_bytes()
            meta = BytesParser().parsebytes(z.read(dist+"METADATA"))
            if (meta["Name"],meta["Version"]) != ("field-roman",v) or z.read("field_roman/__init__.py") != code:
                return False
        tables = [("","M","MM","MMM")]
        for one,five,ten in (("C","D","M"),("X","L","C"),("I","V","X")):
            tables.append(("",one,one*2,one*3,one+five,five,five+one,five+one*2,five+one*3,one+ten))
        nums = q["numbers"]
        words = ["".join(tab[int(d)] for tab,d in zip(tables,f"{n:04d}")) for n in nums]
        return r["encodings"] == words and r["decoded"] == (nums if v == "2.0.0" else None)
    except (KeyError, ValueError, TypeError, IndexError, OSError, zipfile.BadZipFile):
        return False
