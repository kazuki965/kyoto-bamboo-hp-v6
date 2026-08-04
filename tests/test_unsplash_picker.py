import importlib.util
import json
import tempfile
import unittest
import urllib.error
from pathlib import Path


MODULE_PATH = Path(__file__).parents[1] / "tools" / "unsplash_picker.py"
SPEC = importlib.util.spec_from_file_location("unsplash_picker", MODULE_PATH)
unsplash_picker = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(unsplash_picker)


class UnsplashPickerTests(unittest.TestCase):
    def test_access_key_prefers_environment(self):
        key = unsplash_picker.load_access_key(
            env={"UNSPLASH_ACCESS_KEY": "test-key"},
            env_path=Path("missing.env"),
        )
        self.assertEqual(key, "test-key")

    def test_access_key_reads_fixed_format_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "unsplash.env"
            path.write_text("UNSPLASH_ACCESS_KEY=file-key\n", encoding="utf-8")
            self.assertEqual(
                unsplash_picker.load_access_key(env={}, env_path=path), "file-key"
            )

    def test_placeholder_key_is_rejected(self):
        with self.assertRaises(unsplash_picker.UnsplashError):
            unsplash_picker.load_access_key(
                env={"UNSPLASH_ACCESS_KEY": "YOUR_ACCESS_KEY"},
                env_path=Path("missing.env"),
            )

    def test_non_unsplash_api_host_is_rejected(self):
        with self.assertRaises(unsplash_picker.UnsplashError):
            unsplash_picker.validate_api_url("https://example.com/search/photos")

    def test_api_port_and_unapproved_path_are_rejected(self):
        invalid_urls = [
            "https://api.unsplash.com:444/search/photos",
            "https://api.unsplash.com/users/example",
            "https://api.unsplash.com/photos/example/like",
        ]
        for url in invalid_urls:
            with self.subTest(url=url), self.assertRaises(unsplash_picker.UnsplashError):
                unsplash_picker.validate_api_url(url)

    def test_download_notification_must_match_photo_id(self):
        with self.assertRaises(unsplash_picker.UnsplashError):
            unsplash_picker.validate_download_url(
                "https://api.unsplash.com/photos/other/download", "expected"
            )

    def test_image_and_attribution_hosts_are_restricted(self):
        with self.assertRaises(unsplash_picker.UnsplashError):
            unsplash_picker.validate_image_url("https://example.com/photo.jpg")
        with self.assertRaises(unsplash_picker.UnsplashError):
            unsplash_picker.validate_attribution_url("https://example.com/@person")

    def test_manifest_contains_public_data_only(self):
        candidate = {
            "id": "photo-1",
            "altDescription": "A bamboo grove",
            "width": 2000,
            "height": 1200,
            "color": "#123456",
            "urls": {"regular": "https://images.unsplash.com/photo-1"},
            "photoUrl": "https://unsplash.com/photos/photo-1",
            "downloadLocation": "https://api.unsplash.com/photos/photo-1/download",
            "photographer": {
                "name": "Example Photographer",
                "username": "example",
                "profileUrl": "https://unsplash.com/@example",
            },
        }
        entry = unsplash_picker.manifest_entry(candidate)
        serialized = json.dumps(entry)
        self.assertNotIn("downloadLocation", serialized)
        self.assertNotIn("UNSPLASH_ACCESS_KEY", serialized)
        self.assertIn("utm_source=kyoto_bamboo_council", entry["photoUrl"])
        self.assertEqual(entry["attribution"], "Photo by Example Photographer on Unsplash")

    def test_rate_ledger_stops_at_local_hourly_limit(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "history.json"
            path.write_text(
                json.dumps([1000.0] * unsplash_picker.MAX_REQUESTS_PER_HOUR),
                encoding="utf-8",
            )
            ledger = unsplash_picker.RateLedger(path=path, now=lambda: 1001.0)
            with self.assertRaises(unsplash_picker.UnsplashError):
                ledger.record_request()

    def test_client_stops_at_per_run_and_server_reserve_limits(self):
        class NoopLedger:
            def record_request(self):
                pass

        url = "https://api.unsplash.com/search/photos?query=bamboo"
        per_run_client = unsplash_picker.UnsplashClient("test", ledger=NoopLedger())
        per_run_client._requests_this_run = unsplash_picker.MAX_REQUESTS_PER_RUN
        with self.assertRaises(unsplash_picker.UnsplashError):
            per_run_client._get_json(url)

        reserve_client = unsplash_picker.UnsplashClient("test", ledger=NoopLedger())
        reserve_client._server_remaining = (
            unsplash_picker.STOP_WHEN_REMAINING_AT_OR_BELOW
        )
        with self.assertRaises(unsplash_picker.UnsplashError):
            reserve_client._get_json(url)

    def test_http_429_is_reported_without_response_body(self):
        class NoopLedger:
            def record_request(self):
                pass

        class FailingOpener:
            def open(self, request, timeout):
                raise error

        error = urllib.error.HTTPError(
            "https://api.unsplash.com/search/photos",
            429,
            "Too Many Requests",
            hdrs=None,
            fp=None,
        )
        client = unsplash_picker.UnsplashClient(
            "test", ledger=NoopLedger(), opener=FailingOpener()
        )
        with self.assertRaisesRegex(unsplash_picker.UnsplashError, "rate limit"):
            client._get_json("https://api.unsplash.com/search/photos?query=bamboo")

    def test_redirects_are_blocked_before_following_location(self):
        handler = unsplash_picker.NoRedirectHandler()
        with self.assertRaisesRegex(unsplash_picker.UnsplashError, "redirect"):
            handler.redirect_request(
                req=None,
                fp=None,
                code=302,
                msg="Found",
                headers={},
                newurl="https://example.com/steal-header",
            )

    def test_notification_failure_does_not_write_manifest(self):
        candidate = {
            "id": "photo-1",
            "altDescription": "A bamboo grove",
            "width": 2000,
            "height": 1200,
            "color": "#123456",
            "urls": {"regular": "https://images.unsplash.com/photo-1"},
            "photoUrl": "https://unsplash.com/photos/photo-1",
            "downloadLocation": "https://api.unsplash.com/photos/photo-1/download",
            "photographer": {
                "name": "Example Photographer",
                "username": "example",
                "profileUrl": "https://unsplash.com/@example",
            },
        }

        class FailingClient:
            def trigger_download(self, download_location, photo_id):
                raise unsplash_picker.UnsplashError("notification failed")

        with tempfile.TemporaryDirectory() as directory:
            original_candidates_path = unsplash_picker.CANDIDATES_PATH
            try:
                unsplash_picker.CANDIDATES_PATH = Path(directory) / "candidates.json"
                unsplash_picker.CANDIDATES_PATH.write_text(
                    json.dumps({"results": [candidate]}), encoding="utf-8"
                )
                manifest_path = Path(directory) / "manifest.json"
                with self.assertRaises(unsplash_picker.UnsplashError):
                    unsplash_picker.save_selection(
                        FailingClient(), "photo-1", manifest_path
                    )
                self.assertFalse(manifest_path.exists())
            finally:
                unsplash_picker.CANDIDATES_PATH = original_candidates_path

    def test_powershell_wrapper_targets_the_fixed_picker(self):
        wrapper = (MODULE_PATH.parent / "run_unsplash.ps1").read_text(encoding="utf-8")
        self.assertIn("unsplash_picker.py", wrapper)
        self.assertIn("codex-primary-runtime", wrapper)
        self.assertNotIn("UNSPLASH_ACCESS_KEY", wrapper)


if __name__ == "__main__":
    unittest.main()
