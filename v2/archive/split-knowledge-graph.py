#!/usr/bin/env python3
"""Split v1's knowledge graph into the files the archive page reads.

Spec of 2026-12-17: the v1 knowledge graph as an archive page. Run once, on
v1's final dump, from your Mac (python3, rclone, 1Password CLI `op`):

    python3 v2/archive/split-knowledge-graph.py

What it does:
  1. reads knowledge-graph.nt.gz from the private bucket
     colonialcollections-nl-s3-002 (v1/data-hub/knowledge-graph/graphs/);
  2. keeps the triples whose subject is an ARK of NAAN 27023;
  3. writes 4,096 files, one per first three characters of the ARK's name:
     {name: [[property, kind, value, language or datatype], ...]}, where kind
     is iri, literal or bnode; packed with gzip;
  4. uploads them to the public bucket colonialcollections-nl-s3-001, folder
     v1/archive/, labelled so that browsers unpack them themselves;
  5. checks three ARKs against Triply's SPARQL endpoint while it still runs:
     each must have as many triples in the archive as there.

It reports how many triples and ARKs it kept, the largest file, and every ARK
name that is not 32 hexadecimal characters. It works in a temporary folder on
your disk: about 5 GB at its largest (the kept triples, unpacked, before they
are grouped), which it removes at the end. It holds one sixteenth of the data
in memory at a time.
"""
import gzip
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
SOURCE = "r2:colonialcollections-nl-s3-002/v1/data-hub/knowledge-graph/graphs/knowledge-graph.nt.gz"
TARGET = "r2:colonialcollections-nl-s3-001/v1/archive"
PUBLIC = "https://colonialcollections-nl-s3-001.p-322.com/v1/archive/"
SPARQL = "https://api.colonialcollections.nl/datasets/data-hub/knowledge-graph/services/kg/sparql"
OP_KEY_ID = "op://P-322 Deployment Keys/R2_ACCESS_KEY_ID/credential"
OP_SECRET = "op://P-322 Deployment Keys/R2_SECRET_ACCESS_KEY/credential"
ARK = "https://n2t.net/ark:/27023/"
TM01 = "352ac3d883a848206acd7a5dec9f5653"
HASH = re.compile(r"^[0-9a-f]{32}$")
# On 2026-12-18 the public bucket answered 403 to this script's check while a
# browser got the same file; Python's own User-Agent ("Python-urllib/3.x") is the
# likely reason, so the checks say who they are.
AGENT = {"User-Agent": "p-322 split-knowledge-graph (gertjan@filarski.com)"}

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
    """The name of an ARK of 27023, or None."""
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


def sparql_count(name):
    query = f"SELECT (COUNT(*) AS ?n) WHERE {{ <{ARK}{name}> ?p ?o }}"
    request = urllib.request.Request(
        SPARQL, data=urllib.parse.urlencode({"query": query}).encode(),
        headers={"Accept": "application/sparql-results+json", **AGENT})
    with urllib.request.urlopen(request, timeout=120) as r:
        return int(json.load(r)["results"]["bindings"][0]["n"]["value"])


def archive_count(name):
    request = urllib.request.Request(PUBLIC + name[:3] + ".json", headers=AGENT)
    with urllib.request.urlopen(request, timeout=60) as r:
        body = r.read()
    if body[:2] == b"\x1f\x8b":
        body = gzip.decompress(body)
    return len(json.loads(body).get(name, []))


def main():
    if not shutil.which("rclone"):
        sys.exit("rclone is not installed: brew install rclone")
    env = rclone_env()
    work = tempfile.mkdtemp(prefix="cc-archive-")
    try:
        # Pass 1: stream the dump, sort the kept triples into 16 piles by the
        # name's first character, one JSON line per triple.
        piles = {c: open(os.path.join(work, f"pile-{c}.jsonl"), "w", encoding="utf-8") for c in "0123456789abcdef"}
        odd = open(os.path.join(work, "pile-odd.jsonl"), "w", encoding="utf-8")
        counts = {"triples": 0, "kept": 0}
        print("Reading", SOURCE)
        cat = subprocess.Popen(["rclone", "cat", SOURCE], stdout=subprocess.PIPE, env=env)
        with gzip.open(cat.stdout, "rt", encoding="utf-8") as dump:
            for line in dump:
                parsed = parse_line(line)
                if not parsed:
                    continue
                counts["triples"] += 1
                name = ark_name(parsed[0])
                if name is None:
                    continue
                counts["kept"] += 1
                (piles.get(name[0]) or odd).write(json.dumps([name, parsed[1]], ensure_ascii=False) + "\n")
                if counts["triples"] % 5_000_000 == 0:
                    print(f"  {counts['triples']:,} triples read")
        if cat.wait() != 0:
            sys.exit("rclone cat failed")
        for pile in [*piles.values(), odd]:
            pile.close()

        # Pass 2: per pile, group by ARK and write one packed file per first
        # three characters.
        out = os.path.join(work, "archive")
        os.makedirs(out)
        arks, odd_names, largest = 0, [], (0, "")
        for c in [*"0123456789abcdef", "odd"]:
            files = {}
            with open(os.path.join(work, f"pile-{c}.jsonl"), encoding="utf-8") as pile:
                for line in pile:
                    name, row = json.loads(line)
                    group = files.setdefault(name[:3], {})
                    if name not in group:
                        group[name] = []
                        arks += 1
                        if not HASH.match(name):
                            odd_names.append(name)
                    group[name].append(row)
            for key, group in files.items():
                raw = json.dumps(group, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
                largest = max(largest, (len(raw), key))
                with open(os.path.join(out, urllib.parse.quote(key, safe="") + ".json"), "wb") as f:
                    f.write(gzip.compress(raw, 9))
            os.remove(os.path.join(work, f"pile-{c}.jsonl"))

        written = len(os.listdir(out))
        print(f"Triples read: {counts['triples']:,}; kept (ARK of 27023 as subject): {counts['kept']:,}; ARKs: {arks:,}")
        print(f"Files: {written:,}; largest unpacked: {largest[0]:,} bytes ({largest[1]}.json)")
        print(f"ARK names that are not 32 hexadecimal characters: {len(odd_names)}", odd_names[:20])

        # Upload, labelled as packed JSON so browsers unpack them.
        subprocess.run(["rclone", "copy", out, TARGET, "--transfers", "32",
                        "--header-upload", "Content-Encoding: gzip",
                        "--header-upload", "Content-Type: application/json"], check=True, env=env)
        subprocess.run(["rclone", "check", "--one-way", "--size-only", out, TARGET], check=True, env=env)

        # Three ARKs against Triply: TM-0-1 and the first ARK of the first and
        # last file.
        names = [TM01]
        for key in (sorted(os.listdir(out))[0], sorted(os.listdir(out))[-1]):
            with open(os.path.join(out, key), "rb") as f:
                names.append(next(iter(json.loads(gzip.decompress(f.read())))))
        failed = False
        for name in names:
            here, there = archive_count(name), sparql_count(name)
            print(f"  {name}: archive {here}, Triply {there}", "OK" if here == there else "DIFFERENT")
            failed |= here != there
        if failed:
            sys.exit("The archive differs from Triply for at least one ARK.")
        print("Done:", PUBLIC)
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    main()
