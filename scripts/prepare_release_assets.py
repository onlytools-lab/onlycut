#!/usr/bin/env python3
"""Stage a verified OnlyCut candidate under the canonical ONLYTOOLS asset names."""
import argparse
import hashlib
import json
import re
import shutil
from pathlib import Path

from validate_candidate import validate as validate_candidate

VERSION_RE = re.compile(r"^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$")


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def prepare(source_dir, output_dir, version, commit):
    if not VERSION_RE.fullmatch(version):
        raise ValueError("OnlyCut MSI release version must be stable MAJOR.MINOR.PATCH")
    if not re.fullmatch(r"[a-f0-9]{40}", commit):
        raise ValueError("source commit must be a full lowercase Git SHA")

    source = Path(source_dir).resolve(strict=True)
    if not source.is_dir():
        raise ValueError("candidate source path must be a directory")
    output = Path(output_dir).resolve()
    if output == source or source in output.parents:
        raise ValueError("output directory must be separate from the source candidate")

    # Re-verify the original candidate before copying any bytes.
    validate_candidate(source, version, commit, allow_dirty=False)
    source_msi = source / "CutPic-Setup-x64.msi"
    if output.exists():
        if not output.is_dir() or any(output.iterdir()):
            raise ValueError("output directory must be absent or empty; stale files are never overwritten")
    else:
        output.mkdir(parents=True)

    payload_name = f"onlycut-setup-v{version}-windows-x64.msi"
    checksums_name = f"onlycut-checksums-v{version}-windows-x64.txt"
    manifest_name = f"onlycut-manifest-v{version}-windows-x64.json"
    payload_path = output / payload_name
    shutil.copyfile(source_msi, payload_path)
    entry = {
        "name": payload_name,
        "size": payload_path.stat().st_size,
        "sha256": sha256(payload_path)
    }
    manifest = {
        "schemaVersion": 1,
        "version": version,
        "checksums": checksums_name,
        "assets": [entry]
    }
    (output / manifest_name).write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline=""
    )
    (output / checksums_name).write_text(
        f"{entry['sha256']}  {payload_name}\n",
        encoding="utf-8",
        newline=""
    )
    print(f"Canonical OnlyCut candidate assets staged: {output}")
    print(f"Payload SHA-256: {entry['sha256']}  {payload_name}")
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--version", required=True)
    parser.add_argument("--commit", required=True)
    args = parser.parse_args()
    try:
        prepare(args.source_dir, args.output_dir, args.version, args.commit)
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.error(str(error))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
