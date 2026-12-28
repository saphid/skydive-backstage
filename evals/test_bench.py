"""Check grading using actual prior deliverables and small deliberate corruptions."""

import tempfile
import unittest
from pathlib import Path

import bench


class Evaluation(unittest.TestCase):
    def setUp(self):
        self.case = bench.read_suite(Path(__file__).parent)["mac-setup"]
        self.answer = self.case["answer"]
        self.text = "\n".join(
            name + " — " + url
            for name, url in zip(
                ["OBS Studio", "HandBrake", "VLC"], self.answer["urls"]
            )
        )

    def test_exact_delivery(self):
        self.assertEqual(bench.grade_text(self.text, self.answer), [])

    def test_missing_last_link(self):
        self.assertTrue(bench.grade_text(self.text.split("\nVLC")[0], self.answer))

    def test_lookalike_host(self):
        self.assertTrue(
            bench.grade_text(
                self.text.replace("handbrake.fr", "handbrake.fr.example.invalid"),
                self.answer,
            )
        )

    def test_swapped_labels(self):
        self.assertTrue(
            bench.grade_text(self.text.replace("OBS Studio", "VLC"), self.answer)
        )

    def test_extra_link(self):
        self.assertTrue(
            bench.grade_text(self.text + "\nhttps://example.invalid/", self.answer)
        )

    def test_wrong_checksum(self):
        c = bench.read_suite(Path(__file__).parent)["release-guide"]
        url = c["answer"]["urls"][0]
        text = "[Backstage-Apple-Silicon.zip](" + url + ")\nSHA-256 " + "0" * 64
        self.assertTrue(bench.grade_text(text, c["answer"]))

    def test_noncomparable(self):
        def record(fp, status):
            return {
                "cases": [{"id": self.case["id"], "fingerprint": fp, "status": status}]
            }

        first = record("x", "pass")
        for k, status, meaning in [
            ("y", "fail", "case changed"),
            ("x", "offline", "not comparable"),
            ("x", "fail", "regression"),
        ]:
            self.assertEqual(
                bench.compare(first, record(k, status))[self.case["id"]], meaning
            )

    def test_links_are_never_dispatched_offline(self):
        case = dict(
            self.case,
            steps=[
                {"command": "links Reddit change username", "expect": ["reddithelp"]}
            ],
        )
        self.assertEqual(
            bench.replay(case, None, None, None, False)["status"], "offline"
        )

    def test_changed_source(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "corpus/mac-setup").mkdir(parents=True)
            p = root / "corpus/mac-setup/links.txt"
            p.write_text(self.text)
            self.case["inputs"] = {"links.txt": {"sha256": bench.sha(p)}}
            p.write_text(self.text.lower())
            with self.assertRaisesRegex(ValueError, "changed source"):
                bench.copy_inputs(root, self.case, root / "trial")


if __name__ == "__main__":
    unittest.main()
