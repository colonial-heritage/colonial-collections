"""Tests for the data provider's PID in the archive (spec of 2026-12-18).

Every object ARK of version 1 is the md5 of its data provider's IRI (measured:
TM-0-1 is md5("https://hdl.handle.net/20.500.11840/1"); NG-1995-1-1-14 is
md5("https://id.rijksmuseum.nl/200531374")). The split finds each object's PID
by that rule: in the providers' own datasets (Wereldmuseum, Bronbeek, RCE) or,
for the Rijksmuseum, through its search service by inventory number. A part
(a title, a production, the production's time-span) gets the PID of the
object it belongs to.

Every ARK in a data file becomes {"pid": url or None, "object": bool, "rows":
[...]}.

Run from the repository root: python3 -m unittest discover -s v2/archive
"""
import hashlib
import importlib.util
import pathlib
import unittest

HERE = pathlib.Path(__file__).parent
spec = importlib.util.spec_from_file_location("split", HERE / "split-knowledge-graph.py")
split = importlib.util.module_from_spec(spec)
spec.loader.exec_module(split)

ARK = "https://n2t.net/ark:/27023/"
CRM = "http://www.cidoc-crm.org/cidoc-crm/"
TYPE = "http://www.w3.org/1999/02/22-rdf-syntax-ns#type"
MEMBER_OF = "https://linked.art/ns/terms/member_of"
WERELDMUSEUM = "https://data.colonialcollections.nl/nmvw/collection-archives"
BRONBEEK = "https://data.colonialcollections.nl/Bronbeek/collections"
RIJKSMUSEUM = "https://id.rijksmuseum.nl/260210"

HANDLE = "https://hdl.handle.net/20.500.11840/1"
RIJKS_IRI = "https://id.rijksmuseum.nl/200531374"
TM01 = hashlib.md5(HANDLE.encode()).hexdigest()  # 352ac3d883a848206acd7a5dec9f5653
RIJKS = hashlib.md5(RIJKS_IRI.encode()).hexdigest()  # 0ef31fdd6c29293ab43463d95198bd2d
BRON = hashlib.md5(b"https://example.org/bronbeek/not-in-the-dump").hexdigest()

TITLE = "a" * 32
PRODUCTION = "b" * 32
TIMESPAN = "c" * 32
RIJKS_ID = "d" * 32
LOOSE = "e" * 32  # an ARK no object links to


def t(s, p, o):
    return f"<{ARK}{s}> <{p}> {o} ."


KG = [
    t(TM01, TYPE, f"<{CRM}E22_Human-Made_Object>"),
    t(TM01, MEMBER_OF, f"<{WERELDMUSEUM}>"),
    t(TM01, CRM + "P1_is_identified_by", f"<{ARK}{TITLE}>"),
    t(TM01, CRM + "P108i_was_produced_by", f"<{ARK}{PRODUCTION}>"),
    t(TITLE, CRM + "P190_has_symbolic_content", '"Hoed"'),
    t(PRODUCTION, CRM + "P4_has_time-span", f"<{ARK}{TIMESPAN}>"),
    t(TIMESPAN, CRM + "P82a_begin_of_the_begin", '"1850-01-01"'),
    t(RIJKS, TYPE, f"<{CRM}E22_Human-Made_Object>"),
    t(RIJKS, MEMBER_OF, f"<{RIJKSMUSEUM}>"),
    t(RIJKS, CRM + "P1_is_identified_by", f"<{ARK}{RIJKS_ID}>"),
    t(RIJKS_ID, TYPE, f"<{CRM}E42_Identifier>"),
    t(RIJKS_ID, CRM + "P190_has_symbolic_content", '"NG-1995-1-1-14"'),
    t(BRON, TYPE, f"<{CRM}E22_Human-Made_Object>"),
    t(BRON, MEMBER_OF, f"<{BRONBEEK}>"),
    t(LOOSE, CRM + "P3_has_note", '"nobody links here"'),
]

# The providers' own datasets: only the subjects matter.
PROVIDERS = [
    f'<{HANDLE}> <{CRM}P3_has_note> "the Wereldmuseum\'s own record" .',
    '<https://hdl.handle.net/20.500.11840/2> <' + TYPE + f"> <{CRM}E22_Human-Made_Object> .",
]

ASKED = []


def search(inventory):
    """The Rijksmuseum's search service: two hits, as for NG-1995-1-1-14."""
    ASKED.append(inventory)
    return ["https://id.rijksmuseum.nl/20057360", RIJKS_IRI] if inventory == "NG-1995-1-1-14" else []


class PidTest(unittest.TestCase):
    def setUp(self):
        ASKED.clear()
        self.files, self.counts = split.build(KG, PROVIDERS, search)

    def entry(self, name):
        return self.files[name[:3]][name]

    def test_an_object_gets_its_providers_pid_by_the_md5_rule(self):
        self.assertEqual(self.entry(TM01)["pid"], HANDLE)
        self.assertTrue(self.entry(TM01)["object"])

    def test_a_part_gets_the_pid_of_its_object(self):
        self.assertEqual(self.entry(TITLE)["pid"], HANDLE)
        self.assertFalse(self.entry(TITLE)["object"])

    def test_a_part_of_a_part_gets_the_pid_of_the_object(self):
        self.assertEqual(self.entry(PRODUCTION)["pid"], HANDLE)
        self.assertEqual(self.entry(TIMESPAN)["pid"], HANDLE)
        self.assertFalse(self.entry(TIMESPAN)["object"])

    def test_a_rijksmuseum_object_gets_the_hit_whose_md5_is_its_ark(self):
        self.assertEqual(self.entry(RIJKS)["pid"], RIJKS_IRI)
        self.assertEqual(self.entry(RIJKS_ID)["pid"], RIJKS_IRI)

    def test_only_rijksmuseum_objects_are_looked_up_by_inventory_number(self):
        self.assertEqual(ASKED, ["NG-1995-1-1-14"])

    def test_an_object_without_a_match_gets_none(self):
        self.assertIsNone(self.entry(BRON)["pid"])
        self.assertTrue(self.entry(BRON)["object"])

    def test_an_ark_no_object_links_to_gets_none(self):
        self.assertIsNone(self.entry(LOOSE)["pid"])
        self.assertFalse(self.entry(LOOSE)["object"])

    def test_the_rows_are_kept(self):
        self.assertEqual(self.entry(TITLE)["rows"], [[CRM + "P190_has_symbolic_content", "literal", "Hoed", ""]])

    def test_a_part_shared_by_two_objects_gets_none(self):
        # Proposed while building (2026-12-18): some parts are shared, such as
        # the Rijksmuseum's time-spans, minted from their dates alone. A
        # shared part has no single object, so it gets no PID rather than the
        # PID of whichever object came first.
        shared = "9" * 32
        lines = KG + [
            t(TM01, CRM + "P4_has_time-span", f"<{ARK}{shared}>"),
            t(RIJKS, CRM + "P4_has_time-span", f"<{ARK}{shared}>"),
            t(shared, CRM + "P82a_begin_of_the_begin", '"1850"'),
        ]
        files, counts = split.build(lines, PROVIDERS, search)
        self.assertIsNone(files[shared[:3]][shared]["pid"])
        self.assertEqual(counts["shared_parts"], 1)

    def test_the_coverage_is_counted_per_collection(self):
        self.assertEqual(
            self.counts["pids"],
            {WERELDMUSEUM: [1, 1], RIJKSMUSEUM: [1, 1], BRONBEEK: [1, 0]},
        )


if __name__ == "__main__":
    unittest.main()
