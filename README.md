# WheelChorus

Did every build of this release ship the same command, dependencies and type markers?

Compare local Python wheels before uploading them. WheelChorus groups builds by what they declare, so you can find an outlier without choosing a “good” build first. It never imports or extracts the package under review.

## Try it

Use Python 3.11+ in a virtual environment. From the source checkout run

```sh
python -m pip install .
python examples/demo.py
wheelchorus demo-wheels --files '*/py.typed'
```

The demo creates a new directory of synthetic fixtures once. Expect exit **1** and three differences. The Windows fixture lacks the report command and type marker, and asks for an older minimum version of Click. The fixtures are intentionally incomplete and cannot be installed.

## Release check

Put at least two differently named wheels for a single release in a flat directory. Use ordinary wheel filenames supported by packaging. Run after collecting build artifacts and before uploading. Choose patterns that match your project.

```sh
wheelchorus dist
wheelchorus dist --files 'my_lib/*.json' --files 'my_lib/py.typed' --json > report.json
```

| Exit | Meaning | Action |
| --- | --- | --- |
| 0 | Selected fields agree | Continue with installation and platform tests |
| 1 | Differences found | Review variants against build configuration |
| 2 | Bad inputs or unmatched pattern | Correct inputs and retry |

By default the check covers Requires-Python, Requires-Dist (including unevaluated markers), Provides-Extra and all entry point groups. It groups requirements by normalized name, normalizes extras and ignores ordering and duplicate requirements. Marker expressions are parsed, not logically simplified. Entry point values are trimmed and whitespace around colons is ignored. Other spelling differences may still produce a report. Different builds may legitimately disagree. Investigate before changing a dependency or dropping platform support.

Each optional --files pattern compares path presence only. Quoted, case-sensitive Python fnmatch patterns match across slashes. Paths in the wheel's .data/purelib and .data/platlib trees are relative to those roots. Other .data trees, directories and dist-info are excluded. A pattern that matches nothing anywhere is an input error, preventing a misspelling from silently passing.

### Interpreting a difference

In the published [Apache Beam 2.55.0 wheels](https://pypi.org/project/apache-beam/2.55.0/#files) for CPython 3.11, the Windows x64 build declares pyarrow and pyarrow-hotfix. The 32-bit build omits both. A difference like this can be intentional. Check platform support before changing your build.

Avoid `--files '*'` for native extensions. On orjson 3.10.15 this flags both the Windows .pyd and macOS .so, even though each belongs on its own platform. For a typed package, prefer `--files '*/py.typed'`.

[PEP 825's appendix](https://peps.python.org/pep-0825/appendix-metadata-consistency/) discusses dependency variation. Its variant metadata rules do not require identical dependencies. WheelChorus does not check PEP 825 conformance.

## Python and JSON

```python
from pathlib import Path
from wheelchorus import compare

report = compare(Path("dist").glob("*.whl"), files=["*/py.typed"])
for change in report["differences"]:
    print(change["field"], change["variants"])
```

The API accepts a single glob string or an iterable of patterns. It raises `CheckError` for detected input errors. Schema 1 reports sorted wheel basenames and differences. Each variant has a value and the wheels sharing it. A null value means absent. Requirement values are arrays, file and extra presence use true, and other values are strings. An omitted Requires-Python is the empty string. JSON input errors contain schema and error instead. Argument syntax errors go to stderr.

## Limits

Use trusted local build artifacts. ZIP directories are read in memory. Each inspected metadata member is limited to 1 MiB and must be stored or deflated. Direct URL requirements are rejected. Reports can reveal internal names, markers, filenames and entry point values. Review output before sharing.

This check cannot prove installability, metadata validity, file integrity, or compatibility. It ignores code contents, binary ABI, RECORD and wheel tags beyond filename parsing. Two builds can agree and both be wrong. Pair this with per-wheel checks and real installation tests.

See [contributing](CONTRIBUTING.md), [security](SECURITY.md) and [changes](CHANGELOG.md). MIT licensed.
