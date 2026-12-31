"""Time comparisons only. Run from the repository root after installation."""
import statistics
import tempfile
import timeit

from demo import make
from wheelchorus import compare

with tempfile.TemporaryDirectory() as directory:
    paths = [make(directory, f"tag{i}", "Requires-Dist: click>=8",
                  files=[f"pkg/{j}.py" for j in range(250)]) for i in range(20)]
    times = timeit.repeat(lambda: compare(paths, files=["*.py"]), repeat=7, number=1)
    print(f"20 wheels x 250 files, median {statistics.median(times)*1000:.1f} ms")
