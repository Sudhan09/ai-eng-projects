"""The recorder on a tiny project (tests/sample): one test for each thing it must handle (src/flowmap_tests/trace.py)."""

import atexit
import glob
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src", "flowmap_tests"))
import flowmap  # noqa: E402
import pickruns  # noqa: E402

SAMPLE = os.path.join(ROOT, "tests", "sample")


def project_python(*libs):
    """A project's own Python that has pytest (the recorder runs tests with it) and these libraries, or None."""
    for cfg in sorted(glob.glob(os.path.join(ROOT, "cfg", "*.py"))):
        c = flowmap.load(cfg)
        py = flowmap.machine.project_python(c)
        if os.path.exists(py) and subprocess.run([py, "-c", "; ".join(f"import {x}" for x in ("pytest", *libs))], capture_output=True).returncode == 0:
            return py
    return None


PY = project_python()
PY_HTTPX = project_python("httpx")
OUT = tempfile.mkdtemp(prefix="flowmap-rec-")
atexit.register(shutil.rmtree, OUT, True)  # gone when the tests end


def record(name, file="tests/unit/test_core.py", py=None, project=SAMPLE):
    out = os.path.join(OUT, name.replace("::", "__") + ".json")
    subprocess.run([py or PY, os.path.join(ROOT, "src", "flowmap_tests", "trace.py"), project, f"{file}::{name}", out],
                   capture_output=True, encoding="utf-8", timeout=90, env=pickruns.safe_env())
    d = json.load(open(out, encoding="utf-8"))
    d["text"] = open(out, encoding="utf-8").read()
    d["calls"] = [e for e in d["events"] if e["k"] in ("call", "new")]
    return d


def fns(d):
    return [e["fn"] for e in d["calls"]]


def play(entry, text, part=None):
    """A playground run: the sample driver's entry (of a Part, when given), called with your input."""
    out = os.path.join(OUT, f"play_{entry}.json")
    spec = f"play:{os.path.join(ROOT, 'tests', 'sample_driver.py')}:" + (f"{part}:{entry}" if part else entry)
    subprocess.run([PY, os.path.join(ROOT, "src", "flowmap_tests", "trace.py"), SAMPLE, spec, out, text],
                   capture_output=True, encoding="utf-8", timeout=90, env=pickruns.safe_env())
    d = json.load(open(out, encoding="utf-8"))
    d["text"] = open(out, encoding="utf-8").read()
    d["calls"] = [e for e in d["events"] if e["k"] in ("call", "new")]
    return d


@unittest.skipUnless(PY, "no project Python with pytest")
class Playground(unittest.TestCase):
    def test_your_input_enters_through_a_hidden_you_frame(self):
        d = play("sizes", "a bb")
        self.assertEqual(d["status"], "passed")
        root = d["calls"][0]
        self.assertEqual((root["fn"], root["def"]["file"]), ("test_playground.run_sizes", "tests/playground.py"))
        self.assertEqual(fns(d)[1], "core.sizes")  # START: your call, straight from the "you" frame
        self.assertNotIn("test_playground.words", fns(d))  # the driver's helpers stay out
        self.assertEqual([e["value"]["v"] for e in d["events"] if e["k"] == "yield"], [1, 2])

    def test_printed_rows_and_the_exit_code_are_kept(self):
        d = play("sizes", "a bb")
        self.assertEqual((d["printed"], d["exit"]), (["1", "2"], 0))

    def test_your_coroutine_under_asyncio_run_hangs_off_you(self):
        d = play("both", "1 2")
        both = next(e for e in d["calls"] if e["fn"] == "core.both")
        self.assertEqual((both["parent"], both["via"]), (d["calls"][0]["id"], "asyncio"))
        self.assertEqual([e["label"] for e in d["events"] if e["k"] == "task"], ["T1", "T2"])

    def test_an_entry_returning_a_dict_is_kept_as_what_it_gave_back(self):
        d = play("summary", "a bb")
        self.assertEqual((d["returned"]["t"], [k for k, _ in d["returned"]["items"]]), ("dict", ["sizes", "item"]))
        self.assertEqual(dict(d["returned"]["items"])["item"]["fields"][1], ["size", {"t": "int", "v": 4}])
        self.assertNotIn("returned", play("sizes", "a"))  # an entry that returns an exit code keeps it as before

    def test_a_parts_entry_from_another_driver_file_is_the_hidden_you_frame(self):
        d = play("shared", "abc", part="1")
        self.assertEqual(d["status"], "passed")
        root = d["calls"][0]
        self.assertEqual((root["fn"], root["def"]["file"]), ("test_playground.run_make", "tests/playground.py"))
        self.assertEqual(fns(d)[1], "core.make")
        self.assertEqual(d["run"], "play:sample_driver.py:1:shared")

    def test_code_imported_while_recording_is_recorded(self):
        self.assertEqual(fns(play("main_late", "x"))[1:3], ["__main__.main", "core.make"])

    def test_no_local_path_in_a_playground_run(self):
        for bad in ("/home/", "/tmp/", "AppData", "sample_driver.py:"):
            self.assertNotIn(bad, play("sizes", "a")["text"].replace('"play:sample_driver.py:sizes"', ""))


@unittest.skipUnless(PY, "no project Python with pytest")
class Speed(unittest.TestCase):
    """Compiled files are kept between recordings (each library compiled once, not on every run), by each file's full
    path, so a project in a new place never reuses the old place's files."""

    def setUp(self):
        self.pyc = tempfile.mkdtemp(prefix="flowmap-pyc-test-")
        self.addCleanup(shutil.rmtree, self.pyc, ignore_errors=True)

    def run_test(self, project, name="test_fixture"):
        out = os.path.join(OUT, "speed.json")
        r = subprocess.run([PY, os.path.join(ROOT, "src", "flowmap_tests", "trace.py"), project, f"tests/unit/test_core.py::{name}", out],
                           capture_output=True, encoding="utf-8", timeout=90, env={**pickruns.safe_env(), "FLOWMAP_PYC": self.pyc})
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        d = json.load(open(out, encoding="utf-8"))
        return d, [(e["fn"], e["def"]["file"]) for e in d["events"] if e["k"] in ("call", "new")]

    def cached(self):
        return sorted(os.path.relpath(os.path.join(d, f), self.pyc) for d, _, fs in os.walk(self.pyc) for f in fs)

    def test_a_second_recording_compiles_nothing_new(self):
        self.run_test(SAMPLE)
        first = self.cached()
        self.assertTrue(any("site-packages" in f for f in first), "the libraries' compiled files are kept")
        self.run_test(SAMPLE)
        self.assertEqual(self.cached(), first)

    def test_a_moved_project_never_reuses_its_old_compiled_test_files(self):
        # the bug the fresh folder per recording was for: pytest's compiled test files keep the folder they were made
        # in, so after flowmap/ became flowmap_tests/ the test's code looked like it lived somewhere else
        home = tempfile.mkdtemp(prefix="flowmap-move-")
        self.addCleanup(shutil.rmtree, home, ignore_errors=True)
        old, new = os.path.join(home, "flowmap", "sample"), os.path.join(home, "flowmap_tests", "sample")
        shutil.copytree(SAMPLE, old, ignore=shutil.ignore_patterns("__pycache__"))
        d, before = self.run_test(old)
        os.makedirs(os.path.dirname(new))
        os.rename(old, new)
        d2, after = self.run_test(new)
        self.assertEqual((d2["status"], after), (d["status"], before))
        self.assertEqual(after[0], ("test_core.test_fixture", "tests/unit/test_core.py"))

    def test_a_playground_run_never_loads_pytest(self):
        d = play("pytest_loaded", "")
        self.assertEqual(dict(d["returned"]["items"])["pytest"], {"t": "bool", "v": False})


@unittest.skipUnless(PY, "no project Python with pytest")
class Recorder(unittest.TestCase):
    def test_a_fixture_test_records_its_body_only(self):
        d = record("test_fixture")
        self.assertEqual(d["status"], "passed")
        self.assertEqual(fns(d), ["test_core.test_fixture", "core.make", "core.Item", "core.Item.__post_init__"])  # not the autouse make("setup")
        self.assertNotIn("pytest_pyfunc_call", d["text"])  # a conftest hook is pytest's, not the test's

    def test_parametrize_records_the_first_case(self):
        d = record("test_param")
        self.assertEqual([a[1]["v"] for e in d["calls"] if e["fn"] == "core.make" for a in e["args"]], ["ab"])

    def test_a_test_in_a_class_and_a_subpackage(self):
        d = record("TestGroup::test_in_class")
        self.assertEqual(fns(d), ["test_core.TestGroup.test_in_class", "adapters.alpha.shout"])

    def test_an_error_class_without_transient(self):
        d = record("test_error_without_transient")
        self.assertEqual(d["status"], "passed")
        throw = next(e for e in d["events"] if e["k"] == "throw")
        self.assertEqual(throw["exc"]["t"], "AppError")
        self.assertNotIn("transient", json.dumps(throw))

    def test_gather_and_taskgroup_get_a_lane_per_task(self):
        for name, n in (("test_gather", 2), ("test_taskgroup", 3)):
            d = record(name)
            tasks = [e for e in d["events"] if e["k"] == "task"]
            self.assertEqual([t["label"] for t in tasks], [f"T{i + 1}" for i in range(n)])
            by = {e["id"]: e["fn"] for e in d["calls"]}
            self.assertTrue(all(by[t["by"]] in ("core.both", "core.grouped") for t in tasks))
            self.assertEqual({e["task"] for e in d["calls"] if e["fn"] == "core.one"}, {t["label"] for t in tasks})

    def test_to_thread_gets_a_thread_lane_under_the_call_that_sent_it(self):
        d = record("test_thread")
        work = next(e for e in d["calls"] if e["fn"] == "core.slow_double")
        self.assertEqual(work["task"], "TH1")
        self.assertEqual(next(e["fn"] for e in d["calls"] if e["id"] == work["parent"]), "core.threaded")
        self.assertEqual(work["via"], "concurrent")  # the thread pool, never the recorder's own file

    def test_a_moved_project_still_records_its_test(self):
        # pytest's cached test files keep the folder they were made in (flowmap/ became flowmap_tests/)
        here = os.path.join(tempfile.mkdtemp(prefix="flowmap-move-"), "a")
        self.addCleanup(shutil.rmtree, os.path.dirname(here), ignore_errors=True)
        shutil.copytree(SAMPLE, here, ignore=shutil.ignore_patterns("__pycache__"))
        record("test_fixture", project=here)
        moved = here[:-1] + "b"
        os.rename(here, moved)
        d = record("test_fixture", project=moved)
        self.assertEqual(fns(d)[0], "test_core.test_fixture")
        make = next(e for e in d["calls"] if e["fn"] == "core.make")
        self.assertEqual(make["site"]["file"], "tests/unit/test_core.py")
        self.assertIn("core.make(word)", make["site"]["text"])

    def test_a_function_inside_lru_cache_is_recorded(self):
        self.assertIn("core.config", fns(record("test_cached")))

    def test_a_generator_yields_its_values(self):
        d = record("test_generator")
        self.assertEqual([e["value"]["v"] for e in d["events"] if e["k"] == "yield"], [1, 2])

    def test_the_network_is_refused_but_this_machine_is_not(self):
        self.assertEqual(record("test_network_refused")["status"], "passed")  # passes only while recording
        self.assertEqual(record("test_network_refused_async")["status"], "passed")
        self.assertEqual(record("test_local_connection_works")["status"], "passed")

    def test_values_never_carry_a_local_path(self):
        for name in ("test_tmp_path", "test_folder"):  # a file, and a folder ending in "/"
            d = record(name)
            self.assertEqual(d["status"], "passed")
            for bad in ("/tmp/", "/home/", "AppData", "pytest-of-"):
                self.assertNotIn(bad, d["text"], name)

    def test_a_test_file_skipped_at_import_is_skipped(self):
        if PY_HTTPX == PY:
            self.skipTest("this project Python has httpx")
        self.assertEqual(record("test_mock_transport", "tests/unit/test_http.py")["status"], "skipped")

    @unittest.skipUnless(PY_HTTPX, "no project Python with httpx")
    def test_a_fake_transport_shows_its_real_handler(self):
        d = record("test_mock_transport", "tests/unit/test_http.py", PY_HTTPX)
        self.assertEqual(d["status"], "passed")
        self.assertIn("MockTransport(handler=flaky_api)", d["text"])


if __name__ == "__main__":
    unittest.main()
