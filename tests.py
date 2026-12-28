import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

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
            w.json.dumps({"endpoint": "https://example.invalid/mcp", "token": "test"})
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
            config.write_text(w.json.dumps({"endpoint": addr, "token": "test"}))
            with self.subTest(addr=addr), self.assertRaises(w.Problem):
                w.executor_config()

    def test_no_redirect(self):
        with self.assertRaises(w.Problem):
            w.NoRedirect().redirect_request()

    def test_web_query_only_goes_to_rss(self):
        with patch.object(
            w,
            "fetch",
            return_value="<rss><channel><item><title>Blue kite</title><link>https://example.org/kite</link></item></channel></rss>",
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
        with (
            patch.object(w.shutil, "copyfile", side_effect=OSError),
            self.assertRaises(OSError),
        ):
            w.run(f"prefix example- | 1 | {self.dir}")
        self.assertEqual(list(self.dir.parent.iterdir()), [self.dir])
        self.assertEqual(self.file.read_text(), "one\ntwo\ntwo\n")

    def test_rank_entire_feed_before_cutoff(self):
        bad = [
            ("Kite shows", f"https://example.org/{i}", "Other topics") for i in range(8)
        ]
        with patch.object(
            w,
            "bing",
            return_value=bad
            + [
                ("Build a blue kite", "https://example.org/build", ""),
                ("Blue kite", "https://example.org/build", ""),
                ("Blue kite", "javascript:alert(1)", ""),
            ],
        ):
            text = w.run("web blue kite")["text"]
            self.assertTrue(text.startswith("Build a blue kite"))
            self.assertEqual(text.count("https://example.org/build"), 1)
            self.assertNotIn("javascript", text)

    def test_download_retries_only_when_irrelevant(self):
        with patch.object(
            w,
            "bing",
            side_effect=[
                [("Download flight schedules", "https://air.example.org/", "")],
                [("Kite editor downloads", "https://kite.example.org/download", "")],
            ],
        ) as bing:
            self.assertIn(
                "kite.example.org",
                w.run("web official Kite editor Mac download page")["text"],
            )
            self.assertEqual(
                [call.args[0] for call in bing.call_args_list],
                ["official Kite editor Mac download page", "Kite editor"],
            )

    def test_help_publisher_boundaries(self):
        site = "support.google.com/mail"
        for url in (
            "http://support.google.com/mail/answer/1",
            "https://support.google.com.attacker.example/mail/answer/1",
            "https://support.google.com@attacker.example/mail/answer/1",
            "https://support.google.com/mail/thread/1",
            "https://support.google.com/drive/answer/1",
            "https://support.google.com/mail/answer/1/../2",
            "https://support.google.com/mail/answer/1%0a",
        ):
            self.assertIsNone(w.article_url(url, site))
        self.assertEqual(
            w.article_url("https://support.google.com/mail/answer/1?hl=en#view", site),
            "https://support.google.com/mail/answer/1",
        )

    def test_batch_preserves_order_and_canonicalizes(self):
        def serve(req, **kw):
            url = w.urllib.parse.urlsplit(req.full_url)
            if url.hostname == "lite.duckduckgo.com":
                return """<a class="result-link" href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fsupport.google.com%2Fmail%2Fanswer%2F42%3Fhl%3Den&amp;rut=m"><b>Schedule</b> email</a>"""
            self.assertEqual(url.hostname, "support.reddithelp.com")
            return w.json.dumps(
                {
                    "results": [
                        {
                            "title": "Change username",
                            "html_url": "https://support.reddithelp.com/hc/en-us/articles/33-Change-username",
                        }
                    ]
                }
            )

        with patch.object(w, "fetch", side_effect=serve) as get:
            result = w.run("links Gmail schedule email | Reddit change username")
            self.assertTrue(result["ok"])
            self.assertEqual(
                result["text"].splitlines(),
                [
                    "https://support.google.com/mail/answer/42",
                    "https://support.reddithelp.com/hc/en-us/articles/33-Change-username",
                ],
            )
            self.assertEqual(get.call_count, 2)

    def test_directory_fallback_only_fetches_product_topics(self):
        directory = """
            <a href="/mail/topic/15?hl=en">Write email</a>
            <a href="https://example.org/mail/topic/9">Schedule email</a>
            <a href="/chrome/topic/8">Schedule email</a>
            <a href="/mail/topic/7/../admin">Schedule email</a>
        """
        with (
            patch.object(w, "publisher_rows", side_effect=TimeoutError),
            patch.object(
                w,
                "web_fetch",
                side_effect=[
                    directory,
                    '<a href="/mail/answer/32?hl=en">Schedule emails to send</a>',
                ],
            ) as fetch,
        ):
            self.assertEqual(
                w.run("links Gmail schedule email")["text"],
                "https://support.google.com/mail/answer/32",
            )
            self.assertEqual(
                [call.args[0] for call in fetch.call_args_list],
                [
                    "https://support.google.com/mail/",
                    "https://support.google.com/mail/topic/15",
                ],
            )

    def test_help_search_does_not_accept_generic_topic_only(self):
        rows = [
            ("Upload videos in 4K", "https://support.google.com/youtube/answer/77", "")
        ]
        with (
            patch.object(w, "publisher_rows", return_value=[]),
            patch.object(w, "google_directory", return_value=rows),
            patch.object(w, "bing", return_value=[]),
        ):
            self.assertFalse(w.run("web YouTube help trim videos")["ok"])

    def test_github_search_is_first_party(self):
        page = '<a class="search-result-link" href="/en/repositories/archive"><mark>Archive</mark> repositories</a>'
        with patch.object(w, "web_fetch", return_value=page) as fetch:
            self.assertEqual(
                w.run("links GitHub archive repositories")["text"],
                "https://docs.github.com/en/repositories/archive",
            )
            fetch.assert_called_once_with(
                "https://docs.github.com/en/search", {"query": "archive repositories"}
            )

    @patch.object(w, "google_directory", return_value=[])
    def test_no_silent_winner_when_support_results_conflict(self, _directory):
        rows = [
            ("Captions", "https://support.google.com/youtube/answer/" + n, "")
            for n in ("11", "22")
        ]
        with (
            patch.object(w, "publisher_rows", side_effect=TimeoutError),
            patch.object(w, "bing", return_value=rows),
        ):
            self.assertFalse(w.run("links YouTube captions")["ok"])
            self.assertEqual(
                w.run("web YouTube help captions")["text"].count("https://"), 2
            )
        with (
            patch.object(w, "publisher_rows", return_value=rows[:1]),
            patch.object(w, "bing", return_value=[]),
        ):
            self.assertFalse(w.run("links YouTube captions offline")["ok"])

    def test_no_partial_dispatch_or_network_on_local_reads(self):
        with patch.object(w, "fetch") as get:
            for req in (
                "links YouTube captions |",
                "links YouTube captions | unknown query",
                "links Gmail filters | ~/Documents/secret",
                "links Reddit",
                "links Gmail read ~/Documents/secret",
                "web /Users/test/private.txt",
                "web user@example.org",
                "web password=secret",
                "peek invalid",
                "peek ~/Downloads | x",
            ):
                with self.subTest(req=req), self.assertRaises(w.Problem):
                    w.run(req)
            self.assertIn("two", w.run(f"peek {self.dir}")["text"])
            get.assert_not_called()

    def test_peek_only_visible_direct_children_and_bounded_read(self):
        (self.dir / ".hidden.txt").write_text("Secret")
        (self.dir / "nested").mkdir()
        (self.dir / "nested/child.txt").write_text("Secret")
        (self.dir / "other.txt").symlink_to(self.dir / ".hidden.txt")
        (self.dir / "more.txt").write_text("X" * 10000 + "Secret")
        text = w.run(f"peek {self.dir}")["text"]
        self.assertIn("one.txt", text)
        self.assertIn("[preview]", text)
        self.assertNotIn("Secret", text)
        for i in range(5):
            (self.dir / f"file{i}.md").touch()
        with self.assertRaises(w.Problem):
            w.run(f"peek {self.dir}")
        with self.assertRaises(w.Problem):
            w.run(f"peek {self.dir.parent}")

    def test_peek_reader_choice_and_partial_results(self):
        (self.dir / "screen.png").touch()
        (self.dir / "clip.mp4").touch()
        with (
            patch.object(w, "image_job", return_value={"text": "OCR text"}) as read,
            patch.object(w, "file_info", return_value={"text": "width  1920"}) as probe,
        ):
            r = w.run(f"peek {self.dir}")
            self.assertTrue(r["ok"])
            self.assertIn("width  1920", r["text"])
            self.assertIn("OCR text", r["text"])
            read.assert_called_once()
            probe.assert_called_once()
            (self.dir / "unknown.bin").touch()
            self.assertFalse(w.run(f"peek {self.dir}")["ok"])

    def test_release_markdown(self):
        digest = "af" * 32
        url = "https://github.com/example/demo/releases/download/v2.0/Tool.zip"
        asset = {
            "name": "Tool.zip",
            "state": "uploaded",
            "size": 12345,
            "digest": "sha256:" + digest,
            "browser_download_url": url,
        }
        payload = w.json.dumps({"tag_name": "v2.0", "assets": [asset]})
        with patch.object(w, "fetch", return_value=payload) as fetch:
            out = w.run("release example/demo | .zip")
            self.assertTrue(out["ok"])
            self.assertIn("[Tool.zip](" + url + ")", out["text"])
            self.assertIn(digest, out["text"])
            self.assertIn("12,345", out["title"])
            req = fetch.call_args.args[0]
            self.assertEqual(
                req.full_url,
                "https://api.github.com/repos/example/demo/releases/latest",
            )
            self.assertFalse(req.has_header("Authorization"))

    def test_release_never_guesses_an_asset_or_digest(self):
        url = "https://github.com/example/demo/releases/download/v2.0/Tool.zip"
        asset = {
            "name": "Tool.zip",
            "state": "uploaded",
            "size": 12,
            "digest": "sha256:" + "ab" * 32,
            "browser_download_url": url,
        }
        for bad in [
            [],
            [asset, asset],
            [dict(asset, digest=None)],
            [dict(asset, digest="sha256:bad")],
            [dict(asset, browser_download_url="https://example.org/file")],
            [dict(asset, state="pending")],
        ]:
            with (
                patch.object(
                    w,
                    "fetch",
                    return_value=w.json.dumps({"tag_name": "v2.0", "assets": bad}),
                ),
                self.assertRaises(w.Problem),
            ):
                w.run("release example/demo | .zip")

    def test_release_no_freeform_url(self):
        with patch.object(w, "fetch") as fetch:
            for req in (
                "release owner/repo",
                "release ../test | .zip",
                "release a/b | .zip | a",
                "release a/b | ",
                "release https://example.org | .zip",
            ):
                with self.assertRaises(w.Problem):
                    w.run(req)
            fetch.assert_not_called()


if __name__ == "__main__":
    unittest.main()
