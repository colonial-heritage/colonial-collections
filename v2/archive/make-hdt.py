#!/usr/bin/env python3
"""Make the HDT files that data.colonialcollections.nl offers.

Owner, 2026-12-18: data.colonialcollections.nl lists the five public main
datasets of version 1, each with an HDT file to download. Run once, on v1's
final dump, from your Mac (python3, rclone, docker, 1Password CLI `op`), from
the root of the Colonial Collections repository:

    python3 v2/archive/make-hdt.py

For each dataset it reads the N-Triples dump from the private bucket
colonialcollections-nl-s3-002 (v1/<account>/<dataset>/graphs/), unpacks it
into a temporary folder, converts it with rdf2hdt from the image
rdfhdt/hdt-cpp, and uploads it to the public bucket
colonialcollections-nl-s3-001 as v1/hdt/<account>/<dataset>.hdt. One dataset
at a time: the largest dump unpacks to about 6.5 GB. It reports each HDT
file's size.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

ENDPOINT = "https://ef5a300f8b6ff1b1f92ab14c0c8d661d.eu.r2.cloudflarestorage.com"
DUMPS = "r2:colonialcollections-nl-s3-002/v1/"
TARGET = "r2:colonialcollections-nl-s3-001/v1/hdt/"
IMAGE = "rdfhdt/hdt-cpp"
OP_KEY_ID = "op://P-322 Deployment Keys/R2_ACCESS_KEY_ID/credential"
OP_SECRET = "op://P-322 Deployment Keys/R2_SECRET_ACCESS_KEY/credential"
# The five datasets the page lists, and the name of their file in the dump.
DATASETS = [
    ("data-hub/knowledge-graph", "knowledge-graph.nt.gz"),
    ("data-hub/search-graph", "search-graph.nt.gz"),
    ("nmvw/collection-archives", "collection-archives.nt.gz"),
    ("nmvw/thesaurus", "thesaurus.nt.gz"),
    ("Bronbeek/collections", "collections.nt.gz"),
]


def secret(var, op_path):
    if os.environ.get(var):
        return os.environ[var]
    try:
        return subprocess.run(["op", "read", op_path], check=True, capture_output=True, text=True).stdout.strip()
    except (FileNotFoundError, subprocess.CalledProcessError) as e:
        sys.exit(f"Can't read {var}: set it, or sign in to 1Password ('op signin') ({op_path}). ({e})")


def main():
    for tool in ("rclone", "docker"):
        if not shutil.which(tool):
            sys.exit(f"{tool} is not installed")
    env = dict(os.environ,
               RCLONE_CONFIG_R2_TYPE="s3", RCLONE_CONFIG_R2_PROVIDER="Cloudflare",
               RCLONE_CONFIG_R2_ENDPOINT=ENDPOINT, RCLONE_CONFIG_R2_NO_CHECK_BUCKET="true",
               RCLONE_CONFIG_R2_ACCESS_KEY_ID=secret("R2_ACCESS_KEY_ID", OP_KEY_ID),
               RCLONE_CONFIG_R2_SECRET_ACCESS_KEY=secret("R2_SECRET_ACCESS_KEY", OP_SECRET))
    datasets = [d for d in DATASETS if not sys.argv[1:] or d[0] in sys.argv[1:]]
    for path, dump in datasets:
        work = tempfile.mkdtemp(prefix="cc-hdt-")
        try:
            print("==", path)
            source = f"{DUMPS}{path}/graphs/{dump}"
            nt = os.path.join(work, "data.nt")
            with open(nt, "wb") as out:
                cat = subprocess.Popen(["rclone", "cat", source], stdout=subprocess.PIPE, env=env)
                subprocess.run(["gunzip", "-c"], stdin=cat.stdout, stdout=out, check=True)
                if cat.wait() != 0:
                    sys.exit(f"rclone cat failed for {source}")
            print(f"  N-Triples: {os.path.getsize(nt):,} bytes")
            subprocess.run(["docker", "run", "--rm", "-v", f"{work}:/data", IMAGE,
                            "rdf2hdt", "-f", "ntriples", "/data/data.nt", "/data/data.hdt"], check=True)
            hdt = os.path.join(work, "data.hdt")
            print(f"  HDT: {os.path.getsize(hdt):,} bytes")
            subprocess.run(["rclone", "copyto", hdt, f"{TARGET}{path}.hdt",
                            "--header-upload", "Content-Type: application/vnd.hdt"], check=True, env=env)
            listed = json.loads(subprocess.run(["rclone", "lsjson", f"{TARGET}{path}.hdt"], check=True,
                                               capture_output=True, text=True, env=env).stdout)
            if not listed or listed[0]["Size"] != os.path.getsize(hdt):
                sys.exit(f"The upload of {path}.hdt differs in size from the file made")
            print("  uploaded and checked")
        finally:
            shutil.rmtree(work, ignore_errors=True)
    print("Done:", TARGET)


if __name__ == "__main__":
    main()
