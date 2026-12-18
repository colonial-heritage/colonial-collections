#!/usr/bin/env python3
"""Split v1's knowledge graph into the files the archive page reads.

Specs of 2026-12-17 and 2026-12-18: the v1 knowledge graph as an archive page,
with the data provider's PID and the labels of the values. Run once, on v1's
final dump, from your Mac (python3, rclone, 1Password CLI `op`), from the root
of the Colonial Collections repository:

    python3 v2/archive/split-knowledge-graph.py

What it does:
  1. reads knowledge-graph.nt.gz from the private bucket
     colonialcollections-nl-s3-002 (v1/data-hub/knowledge-graph/graphs/), and
     keeps the triples whose subject is an ARK of NAAN 27023;
  2. finds each object's PID: an object's ARK is the md5 of its data
     provider's IRI, so the md5 of every subject in the providers' own dumps
     (Wereldmuseum, Bronbeek, RCE) gives it; Rijksmuseum objects are looked up
     by inventory number in the Rijksmuseum's search service, and only the hit
     whose md5 is the ARK counts. A part gets the PID of its object; a part
     shared by several objects gets none;
  3. takes the label of every address among the values, from the knowledge
     graph: rdfs:label, else skos:prefLabel, else schema:name; in two
     languages both, Dutch first;
  4. writes 4,096 files, one per first three characters of the ARK's name:
     {name: {"pid": url or null, "object": bool, "rows": [[property, kind,
     value, language or datatype], ...], "labels": {address: label}}}, packed
     with gzip;
  5. uploads them to the public bucket colonialcollections-nl-s3-001, folder
     v1/archive/, labelled so that browsers unpack them themselves;
  6. checks three ARKs against Triply's SPARQL endpoint while it still runs.

It reports the counts, the PID coverage per collection, how many values got
a label, and every ARK name that is not 32 hexadecimal characters. It works in
a temporary folder on your disk: about 5 GB at its largest, removed at the
end. It holds the links between ARKs and the labels in memory: a few GB.
"""
import concurrent.futures
import gzip
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request

ENDPOINT = "https://ef5a300f8b6ff1b1f92ab14c0c8d661d.eu.r2.cloudflarestorage.com"
DUMPS = "r2:colonialcollections-nl-s3-002/v1/"
SOURCE = DUMPS + "data-hub/knowledge-graph/graphs/knowledge-graph.nt.gz"
PROVIDER_DUMPS = [
    DUMPS + "nmvw/collection-archives/graphs/collection-archives.nt.gz",
    DUMPS + "Bronbeek/collections/graphs/collections.nt.gz",
    DUMPS + "yn/rce-colonial-objects/graphs/rce-colonial-objects.nt.gz",
]
TARGET = "r2:colonialcollections-nl-s3-001/v1/archive"
PUBLIC = "https://colonialcollections-nl-s3-001.p-322.com/v1/archive/"
SPARQL = "https://api.colonialcollections.nl/datasets/data-hub/knowledge-graph/services/kg/sparql"
RIJKS_SEARCH = "https://data.rijksmuseum.nl/search/collection?objectNumber="
OP_KEY_ID = "op://P-322 Deployment Keys/R2_ACCESS_KEY_ID/credential"
OP_SECRET = "op://P-322 Deployment Keys/R2_SECRET_ACCESS_KEY/credential"
ARK = "https://n2t.net/ark:/27023/"
TM01 = "352ac3d883a848206acd7a5dec9f5653"
HASH = re.compile(r"^[0-9a-f]{32}$")
# On 2026-12-18 the public bucket answered 403 to this script's check while a
# browser got the same file; Python's own User-Agent ("Python-urllib/3.x") is the
# likely reason, so the checks say who they are.
AGENT = {"User-Agent": "p-322 split-knowledge-graph (gertjan@filarski.com)"}

CRM = "http://www.cidoc-crm.org/cidoc-crm/"
TYPE = "http://www.w3.org/1999/02/22-rdf-syntax-ns#type"
OBJECT = CRM + "E22_Human-Made_Object"
IDENTIFIER = CRM + "E42_Identifier"
IDENTIFIED_BY = CRM + "P1_is_identified_by"
CONTENT = CRM + "P190_has_symbolic_content"
MEMBER_OF = "https://linked.art/ns/terms/member_of"
RIJKSMUSEUM = "https://id.rijksmuseum.nl/260210"
# Where a label comes from, the first that an address has.
LABEL_RANK = {
    "http://www.w3.org/2000/01/rdf-schema#label": 0,
    "http://www.w3.org/2004/02/skos/core#prefLabel": 1,
    "https://schema.org/name": 2,
    "http://schema.org/name": 2,
}
# Links between ARKs that do not make one a part of the other.
NOT_A_PART = {
    "http://www.w3.org/2000/01/rdf-schema#seeAlso",
    "http://www.w3.org/2002/07/owl#sameAs",
    "https://schema.org/sameAs",
    "http://schema.org/sameAs",
    "https://linked.art/ns/terms/equivalent",
}
SHARED = object()  # the parent of a part that more than one ARK links to

# One term of N-Triples: <iri>, _:blank, or "text" with @language or ^^<datatype>.
TERM = r'<[^>]*>|_:\S+|"(?:[^"\\]|\\.)*"(?:@[A-Za-z0-9-]+|\^\^<[^>]*>)?'
TRIPLE = re.compile(r"^\s*(<[^>]*>|_:\S+)\s+(<[^>]*>)\s+(" + TERM + r")\s*\.\s*$")
ESCAPE = re.compile(r'\\(u[0-9A-Fa-f]{4}|U[0-9A-Fa-f]{8}|[tbnrf"\'\\])')
SIMPLE = {"t": "\t", "b": "\b", "n": "\n", "r": "\r", "f": "\f", '"': '"', "'": "'", "\\": "\\"}


def unescape(text):
    def one(match):
        code = match.group(1)
        return chr(int(code[1:], 16)) if code[0] in "uU" else SIMPLE[code]

    return ESCAPE.sub(one, text)


def parse_line(line):
    """(subject, [property, kind, value, extra]) for a triple; None for anything else."""
    match = TRIPLE.match(line)
    if not match:
        return None
    subject, prop, obj = match.groups()
    if obj.startswith("<"):
        row = [prop[1:-1], "iri", obj[1:-1], ""]
    elif obj.startswith("_:"):
        row = [prop[1:-1], "bnode", obj, ""]
    else:
        end = obj.rindex('"')
        text, tail = unescape(obj[1:end]), obj[end + 1:]
        extra = tail[1:] if tail.startswith("@") else tail[3:-1] if tail.startswith("^^") else ""
        row = [prop[1:-1], "literal", text, extra]
    return subject, row


def ark_name(subject):
    """The name of an ARK of 27023 written as <…>, or None."""
    if subject.startswith("<" + ARK) and subject.endswith(">"):
        return subject[len(ARK) + 1:-1]
    return None


def split(lines):
    """In memory, for a small input: ({file: {name: rows}}, counts)."""
    files, counts = {}, {"triples": 0, "kept": 0, "arks": 0, "odd_names": []}
    for line in lines:
        parsed = parse_line(line)
        if not parsed:
            continue
        counts["triples"] += 1
        name = ark_name(parsed[0])
        if name is None:
            continue
        counts["kept"] += 1
        arks = files.setdefault(name[:3], {})
        if name not in arks:
            arks[name] = []
            counts["arks"] += 1
            if not HASH.match(name) and name not in counts["odd_names"]:
                counts["odd_names"].append(name)
        arks[name].append(parsed[1])
    return files, counts


def key(name):
    """An ARK name as it is kept in memory: 16 bytes for an md5, else itself."""
    return bytes.fromhex(name) if HASH.match(name) else name


def label_text(labels):
    """Labels in several languages, Dutch first, then English, then the rest."""
    order = {"nl": 0, "en": 1}
    seen, out = set(), []
    for lang, text in sorted(labels, key=lambda pair: order.get(pair[0], 2)):
        if text not in seen:
            seen.add(text)
            out.append(text)
    return " / ".join(out)


class Graph:
    """What the split needs to know across all ARKs: which are objects, of
    which collection, which ARK is a part of which, and the labels."""

    def __init__(self):
        self.objects = set()
        self.member = {}
        self.parent = {}
        self.labels = {}
        self.strings = {}
        self.pids = {}

    def take(self, subject, row):
        """One triple of the knowledge graph, any subject."""
        prop, kind, value = row[0], row[1], row[2]
        name = ark_name(subject)
        where = key(name) if name is not None else subject[1:-1] if subject.startswith("<") else None
        rank = LABEL_RANK.get(prop)
        if rank is not None and kind == "literal" and where is not None:
            text = self.strings.setdefault(value, value)
            known = self.labels.get(where)
            if known is None or rank < known[0]:
                self.labels[where] = (rank, [(row[3], text)])
            elif rank == known[0]:
                known[1].append((row[3], text))
        if name is None:
            return
        k = key(name)
        if prop == TYPE and value == OBJECT:
            self.objects.add(k)
        elif prop == MEMBER_OF:
            self.member[k] = value
        if kind == "iri" and value.startswith(ARK) and prop not in NOT_A_PART:
            child = key(value[len(ARK):])
            if child != k:
                known = self.parent.get(child)
                if known is None:
                    self.parent[child] = k
                elif known is not SHARED and known != k:
                    self.parent[child] = SHARED

    def object_of(self, k):
        """The object an ARK belongs to: itself, or up through its parents;
        None for a part shared by several, or that no object links to."""
        for _ in range(20):
            if k in self.objects:
                return k
            k = self.parent.get(k)
            if k is None or k is SHARED:
                return None
        return None

    def take_provider(self, subject):
        """A subject of a provider's own dump: the PID of the object whose ARK
        is its md5."""
        if subject.startswith("<") and subject.endswith(">"):
            iri = subject[1:-1]
            k = hashlib.md5(iri.encode("utf-8")).digest()
            if k in self.objects and k not in self.pids:
                self.pids[k] = iri

    def rijks_inventory(self, name, rows):
        """(object key, inventory number) for a Rijksmuseum identifier, else None."""
        if [TYPE, "iri", IDENTIFIER, ""] not in rows:
            return None
        owner = self.parent.get(key(name))
        if owner is None or owner is SHARED or owner not in self.objects:
            return None
        if self.member.get(owner) != RIJKSMUSEUM or owner in self.pids:
            return None
        for row in rows:
            if row[0] == CONTENT and row[1] == "literal":
                return owner, row[2]
        return None

    def take_rijks(self, owner, candidates):
        """The search service's hits for an object: the one whose md5 is its ARK."""
        for iri in candidates:
            if hashlib.md5(iri.encode("utf-8")).digest() == owner:
                self.pids[owner] = iri
                return

    def entry(self, name, rows, counts):
        k = key(name)
        owner = self.object_of(k)
        labels = {}
        for row in rows:
            if row[1] != "iri":
                continue
            counts["values"] += 1
            value = row[2]
            where = key(value[len(ARK):]) if value.startswith(ARK) else value
            found = self.labels.get(where)
            if found is not None:
                labels[value] = label_text(found[1])
                counts["labelled"] += 1
        return {
            "pid": self.pids.get(owner) if owner is not None else None,
            "object": k in self.objects,
            "rows": rows,
            "labels": labels,
        }

    def coverage(self):
        per = {}
        for k in self.objects:
            counts = per.setdefault(self.member.get(k, "(none)"), [0, 0])
            counts[0] += 1
            counts[1] += k in self.pids
        return per

    def shared_parts(self):
        return sum(1 for p in self.parent.values() if p is SHARED)


def build(kg_lines, provider_lines, search):
    """In memory, for a small input: ({file: {name: entry}}, counts)."""
    graph, piles = Graph(), {}
    counts = {"triples": 0, "kept": 0, "arks": 0, "odd_names": []}
    for line in kg_lines:
        parsed = parse_line(line)
        if not parsed:
            continue
        counts["triples"] += 1
        graph.take(*parsed)
        name = ark_name(parsed[0])
        if name is not None:
            counts["kept"] += 1
            piles.setdefault(name, []).append(parsed[1])
    for line in provider_lines:
        graph.take_provider(line.split(" ", 1)[0])
    for name, rows in piles.items():
        found = graph.rijks_inventory(name, rows)
        if found:
            graph.take_rijks(found[0], search(found[1]))
    files, label_counts = {}, {"values": 0, "labelled": 0}
    for name, rows in piles.items():
        counts["arks"] += 1
        if not HASH.match(name):
            counts["odd_names"].append(name)
        files.setdefault(name[:3], {})[name] = graph.entry(name, rows, label_counts)
    counts["labels"] = label_counts
    counts["pids"] = graph.coverage()
    counts["shared_parts"] = graph.shared_parts()
    return files, counts


def secret(var, op_path):
    if os.environ.get(var):
        return os.environ[var]
    try:
        return subprocess.run(["op", "read", op_path], check=True, capture_output=True, text=True).stdout.strip()
    except (FileNotFoundError, subprocess.CalledProcessError) as e:
        sys.exit(f"Can't read {var}: set it, or sign in to 1Password ('op signin') ({op_path}). ({e})")


def rclone_env():
    return dict(os.environ,
                RCLONE_CONFIG_R2_TYPE="s3", RCLONE_CONFIG_R2_PROVIDER="Cloudflare",
                RCLONE_CONFIG_R2_ENDPOINT=ENDPOINT, RCLONE_CONFIG_R2_NO_CHECK_BUCKET="true",
                RCLONE_CONFIG_R2_ACCESS_KEY_ID=secret("R2_ACCESS_KEY_ID", OP_KEY_ID),
                RCLONE_CONFIG_R2_SECRET_ACCESS_KEY=secret("R2_SECRET_ACCESS_KEY", OP_SECRET))


def read_dump(source, env):
    """The lines of a packed N-Triples file in a bucket, as they come in."""
    cat = subprocess.Popen(["rclone", "cat", source], stdout=subprocess.PIPE, env=env)
    with gzip.open(cat.stdout, "rt", encoding="utf-8") as dump:
        yield from dump
    if cat.wait() != 0:
        sys.exit(f"rclone cat failed for {source}")


def rijks_search(inventory):
    """The Rijksmuseum's search service: the IRIs it finds for an inventory number."""
    request = urllib.request.Request(RIJKS_SEARCH + urllib.parse.quote(inventory), headers=AGENT)
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=60) as r:
                return [item["id"] for item in json.load(r).get("orderedItems", [])]
        except (OSError, ValueError):
            if attempt == 2:
                return []
    return []


def sparql_count(name):
    query = f"SELECT (COUNT(*) AS ?n) WHERE {{ <{ARK}{name}> ?p ?o }}"
    request = urllib.request.Request(
        SPARQL, data=urllib.parse.urlencode({"query": query}).encode(),
        headers={"Accept": "application/sparql-results+json", **AGENT})
    with urllib.request.urlopen(request, timeout=120) as r:
        return int(json.load(r)["results"]["bindings"][0]["n"]["value"])


def archive_entry(name):
    request = urllib.request.Request(PUBLIC + name[:3] + ".json", headers=AGENT)
    with urllib.request.urlopen(request, timeout=60) as r:
        body = r.read()
    if body[:2] == b"\x1f\x8b":
        body = gzip.decompress(body)
    return json.loads(body).get(name)


def piles_of(work):
    for c in [*"0123456789abcdef", "odd"]:
        path = os.path.join(work, f"pile-{c}.jsonl")
        groups = {}
        with open(path, encoding="utf-8") as pile:
            for line in pile:
                name, row = json.loads(line)
                groups.setdefault(name, []).append(row)
        yield c, groups


def main():
    if not shutil.which("rclone"):
        sys.exit("rclone is not installed: brew install rclone")
    env = rclone_env()
    work = tempfile.mkdtemp(prefix="cc-archive-")
    graph = Graph()
    try:
        # Pass 1: the knowledge graph. Every triple teaches the graph (objects,
        # parts, labels); the kept triples go into 16 piles by the name's first
        # character, one JSON line per triple.
        piles = {c: open(os.path.join(work, f"pile-{c}.jsonl"), "w", encoding="utf-8") for c in "0123456789abcdef"}
        odd = open(os.path.join(work, "pile-odd.jsonl"), "w", encoding="utf-8")
        counts = {"triples": 0, "kept": 0}
        print("Reading", SOURCE)
        for line in read_dump(SOURCE, env):
            parsed = parse_line(line)
            if not parsed:
                continue
            counts["triples"] += 1
            graph.take(*parsed)
            name = ark_name(parsed[0])
            if name is not None:
                counts["kept"] += 1
                (piles.get(name[0]) or odd).write(json.dumps([name, parsed[1]], ensure_ascii=False) + "\n")
            if counts["triples"] % 5_000_000 == 0:
                print(f"  {counts['triples']:,} triples read")
        for pile in [*piles.values(), odd]:
            pile.close()

        # Pass 2: the providers' own dumps, for the md5 rule.
        for source in PROVIDER_DUMPS:
            print("Reading", source)
            for line in read_dump(source, env):
                graph.take_provider(line.split(" ", 1)[0])

        # Pass 3: the Rijksmuseum's objects, by inventory number.
        wanted = []
        for _, groups in piles_of(work):
            for name, rows in groups.items():
                found = graph.rijks_inventory(name, rows)
                if found:
                    wanted.append(found)
        print(f"Asking the Rijksmuseum for {len(wanted):,} inventory numbers")
        with concurrent.futures.ThreadPoolExecutor(8) as pool:
            for (owner, _), hits in zip(wanted, pool.map(lambda w: rijks_search(w[1]), wanted)):
                graph.take_rijks(owner, hits)

        # Pass 4: per pile, the entries, one packed file per first three characters.
        out = os.path.join(work, "archive")
        os.makedirs(out)
        arks, odd_names, largest = 0, [], (0, "")
        label_counts = {"values": 0, "labelled": 0}
        for c, groups in piles_of(work):
            files = {}
            for name, rows in groups.items():
                arks += 1
                if not HASH.match(name):
                    odd_names.append(name)
                files.setdefault(name[:3], {})[name] = graph.entry(name, rows, label_counts)
            for file_key, group in files.items():
                raw = json.dumps(group, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
                largest = max(largest, (len(raw), file_key))
                with open(os.path.join(out, urllib.parse.quote(file_key, safe="") + ".json"), "wb") as f:
                    f.write(gzip.compress(raw, 9))
            os.remove(os.path.join(work, f"pile-{c}.jsonl"))

        packed = sum(os.path.getsize(os.path.join(out, f)) for f in os.listdir(out))
        print(f"Triples read: {counts['triples']:,}; kept (ARK of 27023 as subject): {counts['kept']:,}; ARKs: {arks:,}")
        print(f"Files: {len(os.listdir(out)):,}; packed in all: {packed:,} bytes; largest unpacked: {largest[0]:,} bytes ({largest[1]}.json)")
        print(f"ARK names that are not 32 hexadecimal characters: {len(odd_names)}", odd_names[:20])
        print("Objects with the data provider's PID, per collection:")
        for collection, (n, with_pid) in sorted(graph.coverage().items()):
            print(f"  {collection}: {with_pid:,} of {n:,}")
        print(f"Parts shared by several objects (no PID): {graph.shared_parts():,}")
        print(f"Address values with a label: {label_counts['labelled']:,} of {label_counts['values']:,}")

        # Upload, labelled as packed JSON so browsers unpack them.
        subprocess.run(["rclone", "copy", out, TARGET, "--transfers", "32",
                        "--header-upload", "Content-Encoding: gzip",
                        "--header-upload", "Content-Type: application/json"], check=True, env=env)
        subprocess.run(["rclone", "check", "--one-way", "--size-only", out, TARGET], check=True, env=env)

        # Three ARKs against Triply: TM-0-1 and the first ARK of the first and
        # last file.
        names = [TM01]
        for file_key in (sorted(os.listdir(out))[0], sorted(os.listdir(out))[-1]):
            with open(os.path.join(out, file_key), "rb") as f:
                names.append(next(iter(json.loads(gzip.decompress(f.read())))))
        failed = False
        for name in names:
            found = archive_entry(name)
            here, there = len(found["rows"]) if found else 0, sparql_count(name)
            pid = found["pid"] if found else None
            print(f"  {name}: archive {here}, Triply {there}", "OK" if here == there else "DIFFERENT", f"(PID {pid})")
            failed |= here != there
        if failed:
            sys.exit("The archive differs from Triply for at least one ARK.")
        print("Done:", PUBLIC)
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    main()
