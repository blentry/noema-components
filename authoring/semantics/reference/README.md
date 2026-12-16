# Scientific Vocabulary References

These are explicit local reference materials. `sources.json` records their
current paths, exact file digests, published source locations, versions,
ontology identities, imports and license locations. The files in `resources/`
retain their scientific bytes and associated notices without normalization.

| Reference | Material | License And Attribution |
| --- | --- | --- |
| BFO 2020 | `resources/ontologies/bfo-2020.owl` | CC BY 4.0, `resources/ontologies/BFO-LICENSE` |
| IAO 2022-11-07 | `resources/ontologies/iao.owl` | CC BY 4.0, `resources/ontologies/IAO-LICENSE` |
| IOF Core 202603 | `resources/ontologies/iof-core-202603.rdf` | MIT, `resources/ontologies/IOF-LICENSE` |
| IOF Annotation Vocabulary 202603 | `resources/ontologies/iof-annotation-vocabulary-202603.rdf` | MIT, `resources/ontologies/IOF-LICENSE` |
| PROV-O 2013-04-30 | `resources/ontologies/prov-o.owl` | W3C publication and licensing reference in `sources.json` |
| QUDT 3.5.4 selection | `resources/qudt/qudt-selected.ttl` | `resources/qudt/LICENSE`, `ATTRIBUTION.md` and `sources.json` |
| UCUM 2.2 | `resources/ontologies/ucum-2.2-ucum-essence.xml` | `resources/ontologies/ucum-2.2-LICENSE.md` |

## Explicit Use

This directory declares no executable component and loads no vocabulary.
A caller selects the necessary documents, fixes their content as artifacts,
and supplies them to an explicitly chosen method. The supplied import closure
and that method's supported profile determine the meaning of its result.
Declarations and schemas belonging to a product are separate from these
external scientific vocabularies.

IOF Core imports the versioned BFO 2020 ontology and IOF Annotation Vocabulary.
Their ontology and version IRIs are listed separately in `sources.json` so
callers can assemble the exact closure without network resolution. IAO is a
merged ontology with zero declared imports. PROV-O contains both published
ontology headers, which are recorded as distinct IRIs for the same artifact.
Consumers must check whether their selected method supports those headers.

The IOF Annotation Vocabulary file retains a version IRI containing `202603`
and a version-info literal containing `202502`. Its bytes and identities remain
as published.

QUDT is a selected collection of quantity kinds and units. The exact selected
term identifiers, UCUM codes and upstream source hashes are in
`resources/qudt/sources.json`. Its original attribution remains alongside it.

UCUM is the native XML unit-definition document. It is not an OWL ontology.
Its case-sensitive `Code` and alternate `CODE` identifiers must remain distinct,
and prefix identifiers must remain distinct from unit identifiers. Any conversion
or derivation requires its own explicit method and provenance.

## Integrity Checks

Run `python -B -m unittest -v test_resources` in this directory. The checks use
only the Python standard library. They verify all 14 scientific and supporting
files against the fixed digests, source and license links, the QUDT selection
manifest, ontology header/import identities, and native UCUM identifiers.
