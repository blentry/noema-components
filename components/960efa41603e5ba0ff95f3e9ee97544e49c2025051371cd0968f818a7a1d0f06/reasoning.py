"""Pinned import closure, OWL API profile check and bounded HermiT queries."""

import re
import subprocess
import sys
from hashlib import sha256
from importlib.metadata import distribution, version
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from rdflib import OWL, RDF, BNode, Graph, URIRef


class Unsupported(ValueError):
    pass


def _digest(raw):
    return "sha256:" + sha256(raw).hexdigest()


def _closure(request, scope):
    owners, documents = {}, {}
    for source in [request["root"], *request.get("imports", [])]:
        iri = source["iri"]
        raw = source["document"]
        syntax = source.get("format", "turtle")
        if syntax not in {"turtle", "nt", "xml"} or not isinstance(raw, bytes):
            raise Unsupported("invalid_document")
        scope["documents"].append(
            {"iri": iri, "format": syntax, "digest": _digest(raw)}
        )
        graph = Graph()
        try:
            graph.parse(data=raw, format=syntax, publicID=iri)
        except Exception as exc:
            raise Unsupported("invalid_document") from exc
        header = URIRef(iri)
        if set(graph.subjects(RDF.type, OWL.Ontology)) != {header}:
            raise Unsupported("ontology_identity_mismatch")
        if any(
            s != header or not isinstance(o, URIRef)
            for p in (OWL.imports, OWL.versionIRI)
            for s, o in graph.subject_objects(p)
        ):
            raise Unsupported("invalid_ontology_header")
        versions = set(graph.objects(header, OWL.versionIRI))
        if len(versions) > 1:
            raise Unsupported("ambiguous_version")
        for alias in {header, *versions}:
            if alias in owners:
                raise Unsupported("ambiguous_ontology")
            owners[alias] = header
        documents[header] = graph

    # Only reachable documents contribute axioms. OWL imports are resolved locally
    # before Java sees the graph, including cycles and explicit version IRIs.
    root = URIRef(request["root"]["iri"])
    merged, pending, visited = Graph(), [root], set()
    while pending:
        header = pending.pop()
        if header in visited:
            continue
        visited.add(header)
        scope["used"].append(str(header))
        graph = documents[header]
        for target in sorted(graph.objects(header, OWL.imports), key=str):
            if target not in owners:
                scope["missing"].append(str(target))
                continue
            pending.append(owners[target])
        # Blank nodes are local to each original document, even in N-Triples.
        blanks = {}
        for s, p, o in graph:
            if p in {OWL.imports, OWL.versionIRI} or (
                p == RDF.type and o == OWL.Ontology
            ):
                continue
            merged.add(
                tuple(
                    blanks.setdefault(term, BNode())
                    if isinstance(term, BNode)
                    else term
                    for term in (s, p, o)
                )
            )
    if scope["missing"]:
        raise Unsupported("missing_import")
    merged.add((root, RDF.type, OWL.Ontology))
    return merged


def _reason(graph, query, java, jar, timeout, check):
    kind = query["kind"]
    arguments = {
        "consistency": (),
        "subclass": ("sub", "super"),
        "entailment": ("individual", "class"),
    }.get(kind)
    if arguments is None or set(query) != {"kind", *arguments}:
        return "unsupported_query"
    with TemporaryDirectory(prefix="owl2dl-") as temp:
        path = Path(temp) / "closure.rdf"
        graph.serialize(path, format="xml")
        command = [
            java,
            "-Xmx1024m",
            "-cp",
            str(jar),
            str(Path(__file__).with_name("Query.java")),
            str(path),
            kind,
            "check" if check else "answer",
            *(query[key] for key in arguments),
        ]
        try:
            reply = subprocess.run(
                command, capture_output=True, timeout=timeout, check=False
            )
        except subprocess.TimeoutExpired:
            return "timeout"
        except OSError:
            return "engine_unavailable"
    status = reply.stdout.decode("utf-8", errors="replace").strip()
    if reply.stderr:
        print(reply.stderr.decode("utf-8", errors="replace")[:2000], file=sys.stderr)
    if reply.returncode or status not in {
        "consistent",
        "inconsistent",
        "entailed",
        "not_entailed",
        "unsupported_profile",
        "unsupported_format",
        "unparsed_triples",
    }:
        return "engine_error"
    return status


def evaluate(request, parameters, *, check=False):
    jar = Path(distribution("owlready2").locate_file("owlready2/hermit/HermiT.jar"))
    with ZipFile(jar) as archive:
        manifest = archive.read("META-INF/MANIFEST.MF").decode()
    engine = {
        "name": "HermiT",
        "version": re.search(r"(?m)^Implementation-Version: ([^\r\n]+)", manifest)[1],
        "jar": _digest(jar.read_bytes()),
        "owlready2": version("owlready2"),
        "rdflib": version("rdflib"),
        "procedure": {
            "python": _digest(Path(__file__).read_bytes()),
            "java": _digest(Path(__file__).with_name("Query.java").read_bytes()),
        },
        "java": "not_invoked",
        "java_executable": parameters["java"],
        "java_executable_digest": "unavailable",
    }
    query = request["query"]
    scope = {
        "semantics": "OWL 2 DL Direct Semantics",
        "root": request["root"]["iri"],
        "timeout_seconds": request.get("timeout_seconds", 60),
        "documents": [],
        "used": [],
        "missing": [],
    }
    try:
        engine["java_executable_digest"] = _digest(
            Path(parameters["java"]).read_bytes()
        )
        graph = _closure(request, scope)
        java_path = Path(parameters["java"])
        engine["java_executable"] = str(java_path)
        engine["java_executable_digest"] = _digest(java_path.read_bytes())
        probe = subprocess.run(
            [str(java_path), "-version"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        detail = (probe.stderr or probe.stdout).strip().splitlines()
        if probe.returncode or not detail:
            status = "engine_unavailable"
        else:
            engine["java"] = detail[0]
            status = _reason(
                graph, query, str(java_path), jar, scope["timeout_seconds"], check
            )
    except Unsupported as exc:
        status = str(exc)
    except (OSError, subprocess.TimeoutExpired):
        status = "engine_unavailable"
    verdict = "unknown"
    basis = "The requested inference could not be established in the stated scope."
    if status == "entailed":
        verdict, basis = (
            "pass",
            "HermiT entails the requested axiom in the consistent import closure.",
        )
    elif status == "not_entailed":
        basis = "The axiom is not entailed. Its negation has not been established."
    elif status == "consistent":
        verdict, basis = "pass", "HermiT found the import closure consistent."
    elif status == "inconsistent":
        if query["kind"] == "consistency":
            verdict, basis = "fail", "HermiT found the import closure inconsistent."
        else:
            basis = "The import closure is inconsistent. No entailment conclusion is issued."
    scope["used"] = sorted(scope["used"])
    scope["scientific_scope"] = request.get(
        "scientific_scope", "No domain applicability was supplied."
    )
    scope["caller_basis"] = request.get(
        "basis", "No caller-specific basis was supplied."
    )
    return {
        "query": query,
        "scope": scope,
        "engine": engine,
        "status": status,
        "verdict": verdict,
        "basis": basis + " " + scope["caller_basis"],
        "proof": None,
    }
