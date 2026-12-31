# Contributing

Use Python 3.11+ in a fresh environment. Run `python -m pip install -e .` and `python -m unittest discover -s tests -v` from the checkout. To check the demo, run `python examples/demo.py` once and then `wheelchorus demo-wheels --files "*/py.typed"`. Exit 1 with three differences is expected. Use `python examples/benchmark.py` for a seven-run median on synthetic data. Compare on the same machine and Python version.

For a first change, try one of these tasks.

- Add a fixture with a plugin group present on only one of three platforms. Assert the exact missing wheel names in JSON.
- Add a tested example for namespace packages with separate py.typed markers. Show why a broad glob can miss a file that all builds omit.
- Exercise two conditional requirements for one package in reverse order and verify that changing one marker produces exactly one difference.

Use synthetic inputs only. Include the failing test, expected output and rationale. Discuss schema changes before implementation. Keep reports deterministic, avoid printing absolute paths and describe any AI assistance accurately. Run the full suite and update the Unreleased section for behavior changes.
