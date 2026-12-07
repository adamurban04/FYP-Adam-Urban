"""download the RecBench small tier at a pinned revision and check every file

usage:
  python scripts/fetch_recbench.py                  # into data/recbench-small
  python scripts/fetch_recbench.py --verify-only    # re-check an existing copy

the revision is pinned so every run reads exactly the same bytes. each parquet
file is checked against the sha256 listed in the tier's manifest.json
"""
import argparse
import hashlib
import json
import sys
import urllib.request
from pathlib import Path

REPO = "end-close/recbench"
# the dataset commit on hugging face that this project was built against
REVISION = "8cf65de21434a480cb3a499e3c39246c9e8b744a"
URL = "https://huggingface.co/datasets/{repo}/resolve/{revision}/{tier}/{path}"


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def download(url: str, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    # write to a temporary name so an interrupted download is never mistaken for a full file
    partial = target.with_name(target.name + ".part")
    with urllib.request.urlopen(url, timeout=120) as response, partial.open("wb") as stream:
        for block in iter(lambda: response.read(1 << 20), b""):
            stream.write(block)
    partial.replace(target)


def fetch(dest: Path, tier: str, verify_only: bool) -> int:
    manifest_path = dest / "manifest.json"
    if not manifest_path.exists():
        if verify_only:
            print(f"no manifest at {manifest_path}", file=sys.stderr)
            return 1
        download(URL.format(repo=REPO, revision=REVISION, tier=tier, path="manifest.json"),
                 manifest_path)
    manifest = json.loads(manifest_path.read_text())
    print(f"RecBench {manifest['tier']} tier, generator {manifest['generator_version']}, "
          f"seed {manifest['seed']}, revision {REVISION[:7]}")

    failures = 0
    for entry in manifest["files"]:
        target = dest / entry["path"]
        if target.exists() and sha256_of(target) == entry["sha256"]:
            print(f"  ok        {entry['path']}")
            continue
        if verify_only:
            print(f"  {'changed' if target.exists() else 'missing':9} {entry['path']}")
            failures += 1
            continue
        print(f"  download  {entry['path']}")
        download(URL.format(repo=REPO, revision=REVISION, tier=tier, path=entry["path"]), target)
        if sha256_of(target) != entry["sha256"]:
            print(f"  changed   {entry['path']} (sha256 differs from the manifest)")
            failures += 1
    print("all files match the manifest" if not failures else f"{failures} file(s) do not match")
    return 1 if failures else 0


def main() -> None:
    parser = argparse.ArgumentParser(description="download and check RecBench")
    parser.add_argument("--tier", default="small", choices=["small", "medium", "large"])
    parser.add_argument("--dest", type=Path, default=None)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    sys.exit(fetch(args.dest or Path(f"data/recbench-{args.tier}"), args.tier, args.verify_only))


if __name__ == "__main__":
    main()
