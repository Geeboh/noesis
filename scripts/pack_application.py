#!/usr/bin/env python3
"""Stage only declared application files and verify the actual npm tarball."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import tarfile
from tempfile import TemporaryDirectory


def verify_archive(archive, expected):
    seen = set()
    with tarfile.open(archive, "r:gz") as bundle:
        for member in bundle:
            if member.name not in expected or member.name in seen or member.type != tarfile.REGTYPE:
                raise ValueError("unexpected, duplicate, or non-regular archive member")
            payload = bundle.extractfile(member)
            with payload:
                if member.size != expected[member.name].stat().st_size or (
                    hashlib.file_digest(payload, "sha256").digest() != digest(expected[member.name])
                ):
                    raise ValueError(f"archive content differs from staging: {member.name}")
            seen.add(member.name)
    if seen != expected.keys():
        raise ValueError("archive is missing a required application file")


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").digest()


def pack_application(root, destination):
    package = json.loads((root / "package.json").read_text(encoding="utf-8"))
    if package.get("name") != "noesis" or not re.fullmatch(
        r"[0-9]+\.[0-9]+\.[0-9]+(?:-[a-zA-Z0-9.-]+)?", package.get("version", "")
    ):
        raise ValueError("unexpected package identity")
    files = ["package.json", *package["files"]]
    if len(set(files)) != len(files):
        raise ValueError("duplicate entry in package allowlist")
    artifact_name = f"noesis-{package['version']}.tgz"
    with TemporaryDirectory(prefix="noesis-app-pack-") as temporary:
        stage = Path(temporary) / "stage"
        output = Path(temporary) / "out"
        output.mkdir()
        expected = {}
        for name in files:
            if not re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9_.-]*(?:/[A-Za-z0-9_-][A-Za-z0-9_.-]*)*", name):
                raise ValueError("package allowlist must contain only literal, relative file names")
            source = root
            for part in PurePosixPath(name).parts:
                source = source / part
                if source.is_symlink():
                    raise ValueError(f"symlink not allowed in application package: {name}")
            if not source.is_file():
                raise ValueError(f"required application file is missing: {name}")
            staged = stage / name
            staged.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, staged)
            expected[f"package/{name}"] = staged
        subprocess.run(
            ["npm", "pack", "--ignore-scripts", "--offline", "--cache", str(Path(temporary) / "cache"),
             "--pack-destination", str(output)],
            cwd=stage, check=True, stdout=subprocess.DEVNULL,
        )
        archive = output / artifact_name
        verify_archive(archive, expected)
        destination.mkdir(parents=True, exist_ok=True)
        result = destination / artifact_name
        with result.open("xb") as target, archive.open("rb") as source:
            shutil.copyfileobj(source, target)
        print(f"{digest(result).hex()}  {result}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", required=True, type=Path)
    args = parser.parse_args()
    try:
        pack_application(Path(__file__).resolve().parents[1], args.out_dir.resolve())
    except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError, tarfile.TarError) as exc:
        parser.exit(1, f"Application packaging failed: {exc}\n")
