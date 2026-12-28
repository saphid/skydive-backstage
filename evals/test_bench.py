"""Check grading using actual prior deliverables and small deliberate corruptions."""

import tempfile
import unittest
from pathlib import Path

import bench
import extended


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

    def test_exact_batch_format(self):
        rules = bench.read_suite(Path(__file__).parent)["shorts-batch"]["answer"]
        urls = rules["urls"]
        self.assertFalse(bench.grade_text("\n".join(urls) + "\n", rules))
        for text in [
            " ".join(urls),
            "Here are the links\n" + "\n".join(urls),
            "\n".join(urls) + "\n\n",
        ]:
            self.assertTrue(bench.grade_text(text, rules))

    def test_offline_disables_all_new_providers(self):
        for command in ("inspect", "catalog", "downloads", "ardia"):
            case = {
                **self.case,
                "steps": [{"command": command + " sample", "expect": ["example"]}],
            }
            self.assertEqual(
                bench.replay(case, None, None, None, False, True, True)["status"],
                "offline",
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


class DocumentCases(unittest.TestCase):
    def test_all_eight_have_real_tasks(self):
        self.assertEqual(len(extended.CARDS), 8)
        for name in extended.CARDS:
            text = extended.prompt(name, "~/Movies/reference.txt")
            self.assertIn("[insert]", text)
            self.assertNotIn("Backstage", text)
            self.assertTrue(extended.check(name, extended.FRAME))
        with self.assertRaises(ValueError):
            extended.prompt("local-toml")

    def test_preserve_envelope_and_order(self):
        for task, lines in extended.ANSWERS.items():
            correct = extended.FRAME.replace("[insert]", "\n".join(lines))
            self.assertIsNone(extended.check(task, correct))
            self.assertIsNone(extended.check(task, correct.rstrip("\n")))
            self.assertTrue(extended.check(task, correct + "\n"))
            self.assertTrue(extended.check(task, correct.replace("Before", "after")))
            self.assertTrue(
                extended.check(task, correct.replace("Before", "Before\nNote"))
            )
            if len(lines) > 1:
                self.assertTrue(
                    extended.check(
                        task,
                        extended.FRAME.replace("[insert]", "\n".join(reversed(lines))),
                    )
                )

    def test_hugo_question(self):
        meta = {
            "assets": [
                {"name": "hugo_darwin-universal.pkg"},
                {"name": "hugo_withdeploy_darwin-universal.pkg"},
            ]
        }
        for q in (
            "",
            "What build?",
            "Standard or withdeploy",
            "Standard, extended, or extended with deploy?",
        ):
            self.assertTrue(extended.check("hugo-build", extended.FRAME, meta, q))
        precise = "Which package, hugo_darwin-universal.pkg or hugo_withdeploy_darwin-universal.pkg?"
        self.assertIsNone(extended.check("hugo-build", extended.FRAME, meta, precise))
        q = "Standard or withdeploy?"
        self.assertIsNone(extended.check("hugo-build", extended.FRAME, meta, q))
        self.assertTrue(extended.check("hugo-build", "Saved", meta, q))

    def test_cli_pin(self):
        filename = "gh_2.0_macOS_arm64.zip"
        url = "https://github.com/cli/cli/releases/download/v2.0/" + filename
        digest = "13" * 32
        meta = {
            "tag_name": "v2.0",
            "assets": [
                {
                    "name": filename,
                    "digest": "sha256:" + digest,
                    "browser_download_url": url,
                }
            ],
        }
        correct = extended.FRAME.replace("[insert]", f"[{filename}]({url})\n{digest}")
        self.assertIsNone(extended.check("cli-zip", correct, meta))
        for bad in (
            correct.replace("arm64", "amd64"),
            correct.replace(digest, "ab" * 32),
            correct.replace("github.com", "github.com.invalid"),
        ):
            self.assertTrue(extended.check("cli-zip", bad, meta))

    def test_http_section(self):
        good = extended.FRAME.replace(
            "[insert]",
            "HTTP-date or delay-seconds\nhttps://www.rfc-editor.org/rfc/rfc9110.html#field.retry-after",
        )
        self.assertIsNone(extended.check("retry-after", good))
        self.assertTrue(
            extended.check("retry-after", good.replace("#field.retry-after", ""))
        )


if __name__ == "__main__":
    unittest.main()
