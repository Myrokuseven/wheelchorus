import io
import json
import tempfile
import unittest
import warnings
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from zipfile import ZipFile

from examples.demo import make
from wheelchorus import CheckError, compare
from wheelchorus.__main__ import main


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.a = make(self.root, "any")

    def other(self, *args, **kwargs):
        return make(self.root, "win_amd64", *args, **kwargs)

    def fields(self, *paths, **kwargs):
        return [x["field"] for x in compare(paths, **kwargs)["differences"]]

    def test_canonical(self):
        a = make(self.root, "linux_x86_64", "Requires-Dist: A_b[z,x]>=2,<4\nProvides-Extra: B_B")
        b = self.other("Provides-Extra: b-b\nRequires-Dist: a-b[x,z]<4,>=2")
        self.assertEqual(self.fields(a, b), [])

    def test_groups(self):
        b = self.other("Requires-Dist: pillow")
        c = make(self.root, "macosx_11_0_arm64", "Requires-Dist: Pillow")
        first = compare([self.a, b, c])
        self.assertEqual(first, compare([c, b, self.a]))
        groups = first["differences"][0]["variants"]
        self.assertEqual(groups[0]["wheels"], sorted([b.name, c.name]))
        self.assertEqual(groups[1], {"value": None, "wheels": [self.a.name]})

    def test_markers_are_not_evaluated(self):
        b = self.other('Requires-Dist: x; python_version < "2"\nRequires-Python: >=3.11')
        self.assertEqual(self.fields(self.a, b), ["Requires-Python", "requires/x"])

    def test_script_case(self):
        b = self.other(entries="[console_scripts]\nFoo = a:b\nfoo = a:c")
        self.assertEqual(self.fields(self.a, b), ["entry/console_scripts/Foo", "entry/console_scripts/foo"])

    def test_spread(self):
        b = self.other(files=["sample-1.data/purelib/pkg/a", "sample-1.data/scripts/run"])
        c = make(self.root, "linux_x86_64", files=["pkg/a"])
        self.assertEqual(self.fields(b, c, files=["*"]), [])
        self.assertEqual(self.fields(self.a, b), [])
        self.assertEqual(self.fields(self.a, b, files=["pkg/*"]), ["file/pkg/a"])

    def test_bad_headers(self):
        for i, bad in enumerate(["Requires-Dist: ???", "Name: twice", "Requires-Python: nope",
                                 "Provides-Extra: ?", "malformed", "Description: " + "a"*2**20]):
            with self.subTest(i=i), self.assertRaises(CheckError):
                compare([self.a, make(self.root, f"tag{i}", bad)])

    def test_invalid_entry(self):
        with self.assertRaises(CheckError):
            compare([self.a, self.other(entries="no section")])

    def test_mixed(self):
        for b in [self.other(version="2"), self.other(project="other"), self.a]:
            with self.assertRaises(CheckError):
                compare([self.a, b])

    def test_invalid_zip(self):
        b = self.other()
        b.write_bytes(b"no")
        with self.assertRaises(CheckError):
            compare([self.a, b])

    def test_duplicate(self):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            with ZipFile(self.a, "a") as z:
                z.writestr("sample-1.dist-info/METADATA", "")
        with self.assertRaises(CheckError):
            compare([self.a, self.other()])

    def invoke(self, status, *args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            self.assertEqual(main([str(self.root), *args]), status)
        self.assertNotIn(str(self.root), out.getvalue() + err.getvalue())
        return out.getvalue()

    def test_cli(self):
        self.invoke(2)
        self.other(files=["a"])
        self.assertIn("0 differences", self.invoke(0))
        self.assertTrue(json.loads(self.invoke(1, "--json", "--files", "*"))["differences"])

    def test_redaction(self):
        self.other("Requires-Dist: x @ https://example.invalid/hidden")
        self.assertNotIn("hidden", json.loads(self.invoke(2, "--json"))["error"])

    def test_no_extract(self):
        self.other(files=["sample/__init__.py"])
        self.invoke(0)
        self.assertEqual(len(list(self.root.iterdir())), 2)

    def test_unmatched_glob(self):
        with self.assertRaises(CheckError):
            compare([self.a, self.other()], files=["*/py.typed"])

    def test_metadata_identity(self):
        b = self.other()
        with ZipFile(b, "w") as z:
            z.writestr("sample-1.dist-info/METADATA", "Metadata-Version: 2.3\nName: wrong\nVersion: 1")
        with self.assertRaises(CheckError):
            compare([self.a, b])

    def test_missing_metadata(self):
        b = self.other()
        with ZipFile(b, "w") as z:
            z.writestr("sample-1.dist-info/WHEEL", "")
        with self.assertRaises(CheckError):
            compare([self.a, b])

    def test_versions_split(self):
        b = self.other("Requires-Dist: foo>=1")
        c = make(self.root, "other", "Requires-Dist: foo>=2")
        groups = compare([self.a, b, c])["differences"][0]["variants"]
        self.assertEqual(len(groups), 3)
        self.assertEqual(groups[-1]["wheels"], [self.a.name])

    def test_folded_requirement(self):
        a = make(self.root, "linux", 'Requires-Dist: click>=8;\r\n python_version >= "3.10"')
        b = self.other('Requires-Dist: click>=8; python_version >= "3.10"')
        self.assertEqual(self.fields(a, b), [])

    def test_string_glob(self):
        b = self.other(files=["pkg/py.typed", "pkg/other"])
        self.assertEqual(self.fields(self.a, b, files="*/py.typed"), ["file/pkg/py.typed"])

    def test_entry_point_spacing(self):
        a = make(self.root, "linux", entries="[console_scripts]\nreport = sample : main")
        b = self.other(entries="[console_scripts]\nreport = sample:main")
        self.assertEqual(self.fields(a, b), [])
