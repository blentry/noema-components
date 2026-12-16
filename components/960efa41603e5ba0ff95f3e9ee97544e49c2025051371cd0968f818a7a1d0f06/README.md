# OWL 2 DL Inference

This component evaluates one explicitly supplied ontology root and import
closure with the OWL API, Owlready2's pinned HermiT distribution, and RDFLib.
The caller supplies every ontology document as an artifact and identifies it
by its ontology IRI. Imports are resolved only from that supplied set, including
version IRIs and cycles. The caller must supply `scientific_scope` and `basis`.
Both are preserved verbatim. Unreachable supplied documents are reported and
contribute no axioms. Parsed annotations are excluded using the OWL API before
logical profile checking, as required by OWL Direct Semantics. Unsupported logical
datatypes remain unknown.

Supported queries are:

- `{"kind":"consistency"}`
- `{"kind":"subclass","sub":"...","super":"..."}`
- `{"kind":"entailment","individual":"...","class":"..."}`

The Python entry returns `{"result": report}`. The public output is `report`.
It includes the exact document digests, reachable closure, HermiT JAR digest,
Java executable digest and version, procedure digests, status, verdict, basis,
and `proof: null`. A positive entailment
that cannot be established returns `unknown`; it does not establish a
negative fact. Missing imports, parser/profile violations, engine failures,
and timeouts also return `unknown`.

The component does not claim proof reconstruction, OWL Full support, SHACL
validation, closed-world negation, or engineering applicability. It is an
explicit method for callers that provide those boundaries and assumptions.

## Verification Limits

The production path calls HermiT `isEntailed`. The checker re-parses the pinned
closure and asks whether a countermodel is satisfiable. Both paths share the
same HermiT engine and import parser. This is a distinct query formulation,
with no claim of engine-independent verification or a machine-checkable proof
trace. Seven fixed cases also have separately stated mathematical expectations.

The required claim `report-integrity` concerns agreement of the report with
its recheck. Its acceptance does not assert that the ontology query is true.
Consumers must inspect `report.verdict`, `report.status`, and the stated scope.
Inference and checking are fresh so a transient timeout is never reused as a
mathematical result.

## Runtime And Checks

Configure the optional `semantic` runtime profile explicitly. It needs Python
3.12, `owlready2==0.51`, `rdflib==7.6.0`, and a JDK 17 Java executable that supports
source-file launch mode. `JAVA_EXE` can select a local Java executable. The driver
fixes its absolute path and digest. These dependencies belong to this method.
They are not added to the core executor's default dependencies.

Run `python -B -m unittest -v test_inference` in this component directory with
the prepared Noema development interpreter. The suite includes real public-API
qualification, timeout, tampering, cyclic imports, missing version imports,
unreachable-ontology exclusion, annotation datatypes, and explicit staging.

The four small ontologies in `fixtures/` were independently authored for this
component and are covered by `LICENSE`. The installed HermiT and Owlready2 distributions retain their own
licenses. No reasoner binary is redistributed here.
