"""Tests for the labels in the archive (spec of 2026-12-18: the record laid out
like Triply's browser, its values as chips with their label).

The page fetches one data file per visit, so every ARK's entry carries the
labels of the addresses among its values: {"labels": {address: label}}. The
label comes from v1's knowledge graph, from the first of rdfs:label,
skos:prefLabel and schema:name that the address has; in two languages both,
Dutch first ("hoeden / hats"). An address without one has no entry, and the
page shows its code.

Run from the repository root: python3 -m unittest discover -s v2/archive
"""
import importlib.util
import pathlib
import unittest

HERE = pathlib.Path(__file__).parent
spec = importlib.util.spec_from_file_location("split", HERE / "split-knowledge-graph.py")
split = importlib.util.module_from_spec(spec)
spec.loader.exec_module(split)

ARK = "https://n2t.net/ark:/27023/"
CRM = "http://www.cidoc-crm.org/cidoc-crm/"
RDFS_LABEL = "http://www.w3.org/2000/01/rdf-schema#label"
PREF_LABEL = "http://www.w3.org/2004/02/skos/core#prefLabel"
SCHEMA_NAME = "https://schema.org/name"
MEMBER_OF = "https://linked.art/ns/terms/member_of"

TM01 = "352ac3d883a848206acd7a5dec9f5653"
TITLE = "274fdd14f5ff9bf93b16faff91fcf923"
IMAGE = "2b7f9b30d94217be19b6317494756fea"
BOTH = "f" * 32  # has an rdfs:label and a skos:prefLabel
HATS = "https://hdl.handle.net/20.500.11840/termmaster10069430"
COLLECTION = "https://data.colonialcollections.nl/nmvw/collection-archives"


def t(s, p, o):
    return f"<{s}> <{p}> {o} ."


KG = [
    t(ARK + TM01, CRM + "P1_is_identified_by", f"<{ARK}{TITLE}>"),
    t(ARK + TM01, CRM + "P65_shows_visual_item", f"<{ARK}{IMAGE}>"),
    t(ARK + TM01, CRM + "P2_has_type", f"<{HATS}>"),
    t(ARK + TM01, MEMBER_OF, f"<{COLLECTION}>"),
    t(ARK + TM01, CRM + "P3_has_note", f"<{ARK}{BOTH}>"),
    t(ARK + TITLE, RDFS_LABEL, '"Title"'),
    t(ARK + IMAGE, CRM + "P3_has_note", '"an image, no label"'),
    t(ARK + BOTH, PREF_LABEL, '"not this one"@en'),
    t(ARK + BOTH, RDFS_LABEL, '"this one"'),
    # Not ARKs: their triples are not in the archive, their labels are used.
    t(HATS, PREF_LABEL, '"hats"@en'),
    t(HATS, PREF_LABEL, '"hoeden"@nl'),
    t(COLLECTION, SCHEMA_NAME, '"NMVW Collection Archives"@nl'),
]


class LabelTest(unittest.TestCase):
    def setUp(self):
        files, self.counts = split.build(KG, [], lambda inventory: [])
        self.labels = files[TM01[:3]][TM01]["labels"]

    def test_an_ark_value_gets_its_rdfs_label(self):
        self.assertEqual(self.labels[ARK + TITLE], "Title")

    def test_a_thesaurus_term_gets_its_preflabel_in_two_languages_dutch_first(self):
        self.assertEqual(self.labels[HATS], "hoeden / hats")

    def test_a_collection_gets_its_schema_name(self):
        self.assertEqual(self.labels[COLLECTION], "NMVW Collection Archives")

    def test_rdfs_label_comes_before_skos_preflabel(self):
        self.assertEqual(self.labels[ARK + BOTH], "this one")

    def test_an_address_without_a_label_has_no_entry(self):
        self.assertNotIn(ARK + IMAGE, self.labels)

    def test_only_the_addresses_among_the_values_are_labelled(self):
        self.assertEqual(sorted(self.labels), sorted([ARK + TITLE, HATS, COLLECTION, ARK + BOTH]))

    def test_the_labels_found_and_missing_are_counted(self):
        # Five address values on TM-0-1; four have a label.
        self.assertEqual(self.counts["labels"], {"values": 5, "labelled": 4})


if __name__ == "__main__":
    unittest.main()
