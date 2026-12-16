"""Verify exact reference bytes and their locally declared scientific identities."""

import json
import unittest
import xml.etree.ElementTree as ET
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).parent
INDEX = json.loads((ROOT / "sources.json").read_bytes())


class ReferenceTests(unittest.TestCase):
    def test_all_fourteen_resource_files_have_the_fixed_bytes(self):
        entries = [*INDEX["resources"], *INDEX["supporting_files"]]
        self.assertEqual(len(entries), 14)
        self.assertEqual(len({entry["path"] for entry in entries}), 14)
        for entry in entries:
            path = ROOT / entry["path"]
            with self.subTest(path=entry["path"]):
                self.assertFalse(path.is_symlink())
                self.assertTrue(path.resolve().is_relative_to(ROOT.resolve()))
                self.assertEqual(sha256(path.read_bytes()).hexdigest(), entry["sha256"])
        listed = {entry["path"] for entry in entries}
        self.assertEqual(
            listed,
            {
                path.relative_to(ROOT).as_posix()
                for path in (ROOT / "resources").rglob("*")
                if path.is_file()
            },
        )

    def test_scientific_sources_and_supporting_notice_links(self):
        declared = {
            entry["path"] for entry in [*INDEX["resources"], *INDEX["supporting_files"]]
        }
        for entry in INDEX["resources"]:
            self.assertTrue(entry["source"].startswith("https://"))
            self.assertTrue(entry["license"])
            for field in ("license_file", "attribution_file", "selection_manifest"):
                if field in entry:
                    self.assertIn(entry[field], declared)
        self.assertFalse((ROOT / "component.json").exists())

    def test_rdf_xml_header_version_and_import_identities(self):
        rdf = "{http://www.w3.org/1999/02/22-rdf-syntax-ns#}"
        owl = "{http://www.w3.org/2002/07/owl#}"
        for entry in INDEX["resources"]:
            if entry["format"] != "xml":
                continue
            with self.subTest(resource=entry["id"]):
                tree = ET.parse(ROOT / entry["path"])
                ontologies = tree.findall(owl + "Ontology")
                expected = {
                    entry["ontology_iri"],
                    *entry.get("additional_ontology_iris", []),
                }
                self.assertEqual(
                    {node.attrib[rdf + "about"] for node in ontologies}, expected
                )
                selected = next(
                    node
                    for node in ontologies
                    if node.attrib[rdf + "about"] == entry["ontology_iri"]
                )
                self.assertEqual(
                    selected.find(owl + "versionIRI").attrib[rdf + "resource"],
                    entry["version_iri"],
                )
                self.assertEqual(
                    {
                        node.attrib[rdf + "resource"]
                        for node in selected.findall(owl + "imports")
                    },
                    set(entry["imports"]),
                )

    def test_qudt_selection_manifest_matches_the_selected_file(self):
        qudt = next(
            entry for entry in INDEX["resources"] if entry["id"] == "qudt-selected"
        )
        selected = json.loads((ROOT / qudt["selection_manifest"]).read_bytes())
        self.assertEqual(selected["curated_sha256"], qudt["sha256"])
        self.assertEqual(selected["commit"], "91870e1e281e5ce048e019eb5871832f2ee69f1d")
        self.assertTrue(selected["selected_quantity_kinds"])
        self.assertTrue(selected["selected_ucum_codes"])

    def test_native_ucum_version_and_identifier_case(self):
        entry = next(entry for entry in INDEX["resources"] if entry["id"] == "ucum")
        tree = ET.parse(ROOT / entry["path"])
        root = tree.getroot()
        namespace = "{http://unitsofmeasure.org/ucum-essence}"
        self.assertEqual(root.attrib["version"], "2.2")
        units = [
            *root.findall(namespace + "unit"),
            *root.findall(namespace + "base-unit"),
        ]
        by_code = {unit.attrib["Code"]: unit for unit in units}
        prefixes = {
            prefix.attrib["Code"] for prefix in root.findall(namespace + "prefix")
        }
        self.assertIn("m", prefixes)
        self.assertIn("m", by_code)
        self.assertNotEqual(by_code["m"].attrib["Code"], by_code["m"].attrib["CODE"])


if __name__ == "__main__":
    unittest.main()
