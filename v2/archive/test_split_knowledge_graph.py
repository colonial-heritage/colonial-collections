"""Tests for split-knowledge-graph.py (spec of 2026-12-17: the v1 knowledge
graph as an archive page).

The script reads v1's knowledge graph as N-Triples, keeps the triples whose
subject is an ARK of NAAN 27023, and writes them into 4,096 files named after
the first three characters of the ARK's name: {name: [[predicate, kind,
value, language or datatype], ...]}. The page reads one file per visit.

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
TM01 = "352ac3d883a848206acd7a5dec9f5653"
PART = "0a1b2c3d4e5f60718293a4b5c6d7e8f9"
TYPE = "http://www.w3.org/1999/02/22-rdf-syntax-ns#type"
LABEL = "http://www.w3.org/2000/01/rdf-schema#label"
NOTE = "http://www.cidoc-crm.org/cidoc-crm/P3_has_note"
BEGIN = "http://www.cidoc-crm.org/cidoc-crm/P82a_begin_of_the_begin"
XSD_DATE = "http://www.w3.org/2001/XMLSchema#date"

LINES = [
    f"<{ARK}{TM01}> <{TYPE}> <http://www.cidoc-crm.org/cidoc-crm/E22_Human-Made_Object> .",
    f"<{ARK}{TM01}> <http://www.cidoc-crm.org/cidoc-crm/P1_is_identified_by> <{ARK}{PART}> .",
    f'<{ARK}{TM01}> <{LABEL}> "Hoed"@nl .',
    f'<{ARK}{TM01}> <{LABEL}> "Hat"@en .',
    f'<{ARK}{TM01}> <{NOTE}> "a \\"quoted\\" word, a back\\\\slash,\\na new line, caf\\u00E9 \\U0001F600" .',
    f'<{ARK}{PART}> <{BEGIN}> "1850-01-01"^^<{XSD_DATE}> .',
    f"<{ARK}{PART}> <{NOTE}> _:b0 .",
    # Not an ARK of 27023: left out.
    '<http://vocab.getty.edu/aat/300046081> <http://www.w3.org/2004/02/skos/core#prefLabel> "hats"@en .',
    "<https://n2t.net/ark:/48229/p322:blog:01HX> <" + TYPE + "> <http://schema.org/BlogPosting> .",
    "_:b0 <" + LABEL + '> "anonymous" .',
    "",
    "# a comment line",
]


class SplitTest(unittest.TestCase):
    def setUp(self):
        self.files, self.counts = split.split(LINES)

    def test_each_ark_goes_into_the_file_of_its_first_three_characters(self):
        self.assertEqual(sorted(self.files), ["0a1", "352"])
        self.assertEqual(list(self.files["352"]), [TM01])
        self.assertEqual(list(self.files["0a1"]), [PART])

    def test_the_triples_keep_their_order(self):
        predicates = [row[0] for row in self.files["352"][TM01]]
        self.assertEqual(
            predicates,
            [TYPE, "http://www.cidoc-crm.org/cidoc-crm/P1_is_identified_by", LABEL, LABEL, NOTE],
        )

    def test_an_address_is_kept_as_an_address(self):
        self.assertEqual(
            self.files["352"][TM01][1],
            ["http://www.cidoc-crm.org/cidoc-crm/P1_is_identified_by", "iri", ARK + PART, ""],
        )

    def test_a_text_keeps_its_language_tag(self):
        self.assertEqual(self.files["352"][TM01][2], [LABEL, "literal", "Hoed", "nl"])
        self.assertEqual(self.files["352"][TM01][3], [LABEL, "literal", "Hat", "en"])

    def test_a_text_keeps_its_datatype(self):
        self.assertEqual(self.files["0a1"][PART][0], [BEGIN, "literal", "1850-01-01", XSD_DATE])

    def test_escapes_in_a_text_are_undone(self):
        self.assertEqual(
            self.files["352"][TM01][4][2],
            'a "quoted" word, a back\\slash,\na new line, café \U0001F600',
        )

    def test_a_blank_node_is_kept_as_a_blank_node(self):
        self.assertEqual(self.files["0a1"][PART][1], [NOTE, "bnode", "_:b0", ""])

    def test_subjects_that_are_no_ark_of_27023_are_left_out(self):
        values = [row[2] for arks in self.files.values() for rows in arks.values() for row in rows]
        self.assertNotIn("hats", values)
        self.assertNotIn("anonymous", values)
        self.assertNotIn("http://schema.org/BlogPosting", values)

    def test_the_counts_report_what_was_kept_and_what_was_not(self):
        self.assertEqual(self.counts["triples"], 10)
        self.assertEqual(self.counts["kept"], 7)
        self.assertEqual(self.counts["arks"], 2)
        self.assertEqual(self.counts["odd_names"], [])

    def test_an_ark_name_that_is_not_32_hexadecimal_characters_is_reported(self):
        _, counts = split.split([f'<{ARK}not-a-hash> <{LABEL}> "x" .'])
        self.assertEqual(counts["odd_names"], ["not-a-hash"])


if __name__ == "__main__":
    unittest.main()
