import hashlib
import io
import tempfile
import unittest
from pathlib import Path

import portable_update as update


class UpdateTests(unittest.TestCase):
    payload = b"MZfake-content"

    def release(self):
        return {
            "tag_name": "v1.1.5",
            "draft": False,
            "prerelease": False,
            "assets": [
                {
                    "name": update.ASSET,
                    "state": "uploaded",
                    "size": len(self.payload),
                    "digest": "sha256:" + hashlib.sha256(self.payload).hexdigest(),
                }
            ],
        }

    def test_only_newer_stable_exact_asset_with_digest_can_be_installed(self):
        data = self.release()
        offer = update.select_offer(data, "1.1.4")
        self.assertEqual(offer.version, "1.1.5")
        self.assertIsNone(update.select_offer(data, "1.1.5"))
        for tag in ("v1.1.5-beta.1", "v1.1.3", "v1.1.5/path"):
            with self.subTest(tag=tag):
                self.assertIsNone(update.select_offer({**data, "tag_name": tag}, "1.1.4"))
        for flag in ("draft", "prerelease"):
            self.assertIsNone(update.select_offer({**data, flag: True}, "1.1.4"))
        data["assets"][0]["digest"] = None
        with self.assertRaises(ValueError):
            update.select_offer(data, "1.1.4")

    def test_preview_channel_accepts_only_its_exact_prerelease(self):
        tag = "v1.1.5-preview.1"
        stable = self.release()
        preview = {**stable, "tag_name": tag, "prerelease": True}
        self.assertIsNone(update.select_offer(preview, "1.1.4"))
        self.assertIsNone(update.select_offer(stable, "1.1.4", preview_tag=tag))
        self.assertIsNone(update.select_offer(preview, "1.1.5", preview_tag=tag))
        self.assertIsNone(
            update.select_offer(
                {**preview, "tag_name": "v1.1.6-preview.1"}, "1.1.4", preview_tag=tag
            )
        )
        offer = update.select_offer(preview, "1.1.4", preview_tag=tag)
        self.assertEqual(offer.version, "1.1.5")
        self.assertTrue(offer.url.endswith(f"/{tag}/{update.ASSET}"))

    def test_accepts_exact_download_and_refuses_corrupted_or_extra_bytes(self):
        offer = update.select_offer(self.release(), "1.1.4")
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder, "package")
            with io.BytesIO(self.payload) as stream:
                update.write_verified(stream, target, offer)
            self.assertEqual(target.read_bytes(), self.payload)
            for wrong in (b"MZ" + b"x" * (len(self.payload) - 2), self.payload + b"x", b"MZ"):
                target.unlink(missing_ok=True)
                with self.assertRaises(ValueError), io.BytesIO(wrong) as stream:
                    update.write_verified(stream, target, offer)
                self.assertFalse(target.exists())
