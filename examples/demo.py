"""Generate minimal test archives. These are fixtures, not installable packages."""

from pathlib import Path
from zipfile import ZipFile


def make(directory, tag, extra="", entries=None, files=(), project="sample", version="1"):
    stem = f"{project}-{version}"
    path = Path(directory) / f"{stem}-py3-none-{tag}.whl"
    with ZipFile(path, "x") as archive:
        archive.writestr(f"{stem}.dist-info/METADATA",
                         f"Metadata-Version: 2.3\nName: {project}\nVersion: {version}\n{extra}\n")
        if entries is not None:
            archive.writestr(f"{stem}.dist-info/entry_points.txt", entries)
        for member in files:
            archive.writestr(member, b"")
    return path


if __name__ == "__main__":
    target = Path("demo-wheels")
    target.mkdir()
    make(target, "linux_x86_64", "Requires-Dist: click>=8",
         "[console_scripts]\nreport = sample:main", ["sample/py.typed"])
    make(target, "win_amd64", "Requires-Dist: click>=7")
