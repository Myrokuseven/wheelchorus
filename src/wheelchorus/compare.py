"""Read selected wheel members and group disagreements by observed value."""

import configparser
import email.policy
import fnmatch
import json
import re
import zipfile
import zlib
from collections import defaultdict
from email.parser import BytesHeaderParser
from pathlib import Path
from typing import Iterable

from packaging.requirements import Requirement
from packaging.specifiers import SpecifierSet
from packaging.utils import canonicalize_name, parse_wheel_filename
from packaging.version import Version


class CheckError(ValueError):
    """The inputs cannot be compared reliably."""


def _read(archive, path):
    member = archive.getinfo(path)
    if member.file_size > 2**20 or member.compress_type not in (0, 8):
        raise CheckError("unsupported compression or metadata over 1 MiB")
    return archive.read(member).decode("utf-8")


def _fields(raw, name, version):
    header = BytesHeaderParser(policy=email.policy.compat32).parsebytes(raw.encode())
    if header.defects:
        raise CheckError("malformed METADATA headers")

    def values(key):
        return [re.sub(r"\r?\n(?=[ \t])", "", str(item)).strip() for item in header.get_all(key, [])]

    def single(key, optional=False):
        found = values(key)
        if not found and optional:
            return ""
        if len(found) != 1 or not found[0] or not found[0].isascii():
            raise CheckError(f"invalid {key} header")
        return found[0]

    single("Metadata-Version")
    if (canonicalize_name(single("Name"), validate=True) != name
            or Version(single("Version")) != version):
        raise CheckError("filename and METADATA disagree")
    facts = {"Requires-Python": str(SpecifierSet(single("Requires-Python", True)))}
    for extra in values("Provides-Extra"):
        facts["extra/" + canonicalize_name(extra, validate=True)] = True
    groups = defaultdict(set)
    for line in values("Requires-Dist"):
        dependency = Requirement(line)
        if dependency.url:
            raise CheckError("direct references unsupported to avoid exposing URLs")
        dependency.name = canonicalize_name(dependency.name)
        dependency.extras = {canonicalize_name(x) for x in dependency.extras}
        groups["requires/" + dependency.name].add(str(dependency))
    facts.update({key: sorted(items) for key, items in groups.items()})
    return facts


def _inspect(path, name, version, patterns):
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)):
            raise CheckError("duplicate ZIP member")
        roots = {n.split("/")[0] for n in names
                 if "/" in n and n.split("/")[0].endswith(".dist-info")}
        if len(roots) != 1:
            raise CheckError("expected one dist-info directory")
        root = roots.pop()
        stem = root.removesuffix(".dist-info")
        project, release = stem.rsplit("-", 1)
        if canonicalize_name(project, validate=True) != name or Version(release) != version:
            raise CheckError("dist-info directory disagrees with filename")
        facts = _fields(_read(archive, root + "/METADATA"), name, version)
        entry = root + "/entry_points.txt"
        if entry in names:
            parser = configparser.ConfigParser(interpolation=None, delimiters=("=",))
            parser.optionxform = str
            parser.read_string(_read(archive, entry))
            if parser.defaults():
                raise CheckError("unsupported entry point defaults")
            for group in parser.sections():
                for key, value in parser.items(group):
                    if not value or "/" in group:
                        raise CheckError("invalid entry point")
                    facts[f"entry/{group}/{key}"] = re.sub(r"\s*:\s*", ":", value.strip())
        if patterns:
            for member in names:
                if member.endswith("/") or member.startswith(root + "/"):
                    continue
                if member.startswith(stem + ".data/"):
                    parts = member.split("/", 2)
                    if len(parts) != 3 or parts[1] not in ("purelib", "platlib"):
                        continue
                    member = parts[2]
                if any(fnmatch.fnmatchcase(member, p) for p in patterns):
                    facts["file/" + member] = True
        return facts


def compare(paths: Iterable[Path], *, files: Iterable[str] = ()) -> dict:
    """Compare at least two distinct wheel names for one project and version."""
    patterns = (files,) if isinstance(files, str) else tuple(files)
    wheels = sorted(map(Path, paths), key=lambda p: p.name)
    labels = [p.name for p in wheels]
    if len(set(labels)) != len(labels) or len(labels) < 2:
        raise CheckError("provide at least two wheels with distinct filenames")
    observations = defaultdict(lambda: defaultdict(list))
    identity = None
    for index, path in enumerate(wheels, 1):
        try:
            name, version, _, _ = parse_wheel_filename(path.name)
            if identity and identity != (name, version):
                raise CheckError("mixed projects or versions")
            identity = name, version
            facts = _inspect(path, name, version, patterns)
        except CheckError as exc:
            raise CheckError(f"wheel {index}: {exc}") from None
        except (ValueError, OSError, KeyError, EOFError, RuntimeError, zipfile.BadZipFile,
                zlib.error, configparser.Error, OverflowError, IndexError) as exc:
            raise CheckError(f"wheel {index}: invalid or unreadable input ({type(exc).__name__})") from None
        for key, value in facts.items():
            observations[key][json.dumps(value)].append(path.name)
    for pattern in patterns:
        if not any(key.startswith("file/") and fnmatch.fnmatchcase(key[5:], pattern)
                   for key in observations):
            raise CheckError("a file pattern matched no package files in any wheel")
    differences = []
    for key, groups in sorted(observations.items()):
        if len(groups) == 1 and len(next(iter(groups.values()))) == len(labels):
            continue
        absent = set(labels).difference(*groups.values())
        variants = [{"value": json.loads(v), "wheels": group}
                    for v, group in sorted(groups.items())]
        if absent:
            variants.append({"value": None, "wheels": sorted(absent)})
        differences.append({"field": key, "variants": variants})
    return {"schema": 1, "wheels": labels, "differences": differences}
