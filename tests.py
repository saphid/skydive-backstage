import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
import worker as w


class Tests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.home = Path(scratch.name).resolve()
        root = patch.object(w, "HOME", self.home)
        root.start()
        self.addCleanup(root.stop)
        self.dir = self.home / "Backstage" / "Take 1"
        self.dir.mkdir(parents=True)
        self.file = self.dir / "one.txt"
        self.file.write_text("one\ntwo\ntwo\n")

    def test_count(self):
        r = w.run(f"file 4 lines,words,unique,bytes | {self.file}")
        self.assertEqual(r["text"], "lines    3\nwords    3\nunique    2\nbytes    12")

    def test_external_path(self):
        out = self.home / "private.txt"
        out.write_text("outside")
        (self.dir / "two").symlink_to(out)
        for path in (out, self.dir / "two"):
            with self.assertRaises(w.Problem):
                w.run(f"file 1 bytes | {path}")
        with self.assertRaises(w.Problem):
            w.run(f"prefix temp- | 2 | {self.dir}")

    def test_prefix(self):
        with self.assertRaises(w.Problem):
            w.run(f"prefix trip- | 2 | {self.dir}")
        r = w.run(f"prefix trip- | 1 | {self.dir}")
        self.assertEqual(
            (Path(r["text"]) / "trip-one.txt").read_bytes(), self.file.read_bytes()
        )

    def test_no_dispatch(self):
        with patch.object(w, "rpc") as rpc, patch.object(w.sp, "run") as process:
            for q in (
                "exec echo hi",
                "mail 2 subject | query",
                "mail 2 subject,subject | query",
                "mail 2 subject,unknown | q",
                "mail 1 subject |",
                "mail 2 booking | query",
                "bubbles 2 | /tmp/no | 0-1 Test",
                "web hello | pwd",
            ):
                with self.assertRaises(w.Problem):
                    w.run(q)
            rpc.assert_not_called()
            process.assert_not_called()

    def test_invalid_video(self):
        p = self.dir / "a.mp4"
        p.touch()
        with patch.object(w.sp, "run") as process:
            for args in ("0-2 Yes | 1-3 No", "3-1 A | 2-3 B", "0-1 Hey | "):
                with self.assertRaises(w.Problem):
                    w.run(f"bubbles 2 | {p} | {args}")
            process.assert_not_called()

    def test_non_unique_total(self):
        with patch.object(
            w,
            "remote",
            side_effect=[
                {"messages": [{"id": "t", "subject": "Demo"}]},
                {"body": "Total $4.00 Total $5.00"},
            ],
        ):
            r = w.run("mail 2 subject,amount | Demo")
            self.assertFalse(r["ok"])
            self.assertIn("Missing amount", r["title"])

    def test_receipt(self):
        with patch.object(
            w,
            "remote",
            side_effect=[
                {"messages": [{"id": "t"}]},
                {"body": "Amount paid $84.75. Booking ref QK-18"},
            ],
        ):
            r = w.run("mail 2 booking,amount | Demo")
            self.assertEqual(r["text"], "booking    QK-18\namount    $84.75")

    def test_no_results(self):
        with patch.object(w, "remote", return_value={"files": []}):
            self.assertFalse(w.run("drive nothing")["ok"])

    def test_unconfigured_cloud_never_contacts_service(self):
        with patch.object(w, "fetch") as fetch:
            for cmd in [
                "inbox sample",
                "drive sample",
                "calendar today",
                "docs sample",
                "mail 1 from | sample",
            ]:
                with (
                    self.subTest(cmd=cmd),
                    self.assertRaisesRegex(w.Problem, "Optional connection"),
                ):
                    w.run(cmd)
            fetch.assert_not_called()

    def test_private_config_required(self):
        config = self.home / ".config/backstage/executor.json"
        config.parent.mkdir(parents=True)
        config.write_text(
            w.json.dumps(dict(endpoint="https://example.invalid/mcp", token="test"))
        )
        config.chmod(0o644)
        with self.assertRaisesRegex(w.Problem, "0600"):
            w.executor_config()
        config.chmod(0o600)
        self.assertEqual(w.executor_config()[0], "https://example.invalid/mcp")
        for addr in [
            "http://example.invalid",
            "https://user@example.invalid",
            "https://example.invalid/?x=1",
            "bad",
        ]:
            config.write_text(w.json.dumps(dict(endpoint=addr, token="test")))
            with self.subTest(addr=addr), self.assertRaises(w.Problem):
                w.executor_config()

    def test_no_redirect(self):
        with self.assertRaises(w.Problem):
            w.NoRedirect().redirect_request()

    def test_web_query_only_goes_to_rss(self):
        with patch.object(
            w,
            "fetch",
            return_value="<rss><channel><item><title>Blue kite</title></item></channel></rss>",
        ) as get:
            self.assertTrue(w.run("web blue kite")["ok"])
            self.assertEqual(
                w.urllib.parse.urlsplit(get.call_args.args[0].full_url).hostname,
                "www.bing.com",
            )

    def test_failed_export_does_not_leave_partial_file(self):
        def fail(p):
            p.write_bytes(b"partial")
            raise w.Problem("cancel")

        with self.assertRaises(w.Problem):
            w.publish("Test", "txt", fail)
        self.assertEqual(list(self.dir.parent.iterdir()), [self.dir])

    def test_nested_hidden_file_skipped(self):
        (self.dir / ".private.txt").write_text("Secret")
        (self.dir / "ref.txt").symlink_to(self.file)
        with patch.object(w, "invoke", return_value="") as invoke:
            with self.assertRaises(w.Problem):
                w.text_search("hello", [str(self.dir)])
            self.assertEqual(
                [a for a in invoke.call_args.args if isinstance(a, Path)], [self.file]
            )

    def test_symlinked_root_is_not_a_location(self):
        root = self.home / "Documents"
        external = self.home / "private"
        external.mkdir()
        (external / "a.txt").write_text("example")
        root.symlink_to(external)
        with self.assertRaises(w.Problem):
            w.local_file(str(root / "a.txt"))

    def test_empty_fields_and_wrong_count(self):
        for query in [
            "file 1 lines,words",
            "mail 2 subject,",
            "mail 1 subject,subject",
            "file 2 lines,lines",
        ]:
            with self.subTest(query=query), self.assertRaises(w.Problem):
                w.fields(query, ["lines", "words", "subject"])

    def test_failed_batch_leaves_originals(self):
        with patch.object(w.shutil, "copyfile", side_effect=OSError):
            with self.assertRaises(OSError):
                w.run(f"prefix example- | 1 | {self.dir}")
        self.assertEqual(list(self.dir.parent.iterdir()), [self.dir])
        self.assertEqual(self.file.read_text(), "one\ntwo\ntwo\n")


if __name__ == "__main__":
    unittest.main()
