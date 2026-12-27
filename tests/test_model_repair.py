"""Synthetic, offline model-repair tests. Never mutate a real installed model."""
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "payload" / "app"))
import vieneu_studio_backend as b


class ModelRepairTests(unittest.TestCase):
    payload = b"pinned model bytes"
    revision = "a" * 40
    filename = "sub/model.bin"

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix=".svqa-", dir=Path(__file__).resolve().parents[1])
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name).resolve()
        self.cache = self.base / "hub"
        self.info = {"size": len(self.payload), "sha256": hashlib.sha256(self.payload).hexdigest(),
                     "backend": "common"}
        self.repo = {"repo": "example/official", "revision": self.revision,
                     "files": {self.filename: self.info}}
        self.root = self.cache / "models--example--official"
        self.path = self.root / "snapshots" / self.revision / self.filename
        self.path.parent.mkdir(parents=True)
        self.hub = types.ModuleType("huggingface_hub")
        self.hub.hf_hub_download = Mock(side_effect=self.download)
        self.stack = patch.dict(sys.modules, {"huggingface_hub": self.hub})
        self.stack.start()
        self.addCleanup(self.stack.stop)

    def download(self, **opts):
        self.assertEqual(opts["repo_id"], self.repo["repo"])
        self.assertEqual(opts["filename"], self.filename)
        self.assertEqual(opts["revision"], self.revision)
        self.assertEqual(opts["repo_type"], "model")
        self.assertIs(opts["token"], False)
        self.assertIs(opts["local_files_only"], False)
        self.assertIs(opts["force_download"], True)
        stage = Path(opts["cache_dir"])
        self.assertTrue(stage.is_relative_to(self.cache))
        self.assertNotEqual(stage, self.cache)
        p = stage / self.root.name / "snapshots" / self.revision / self.filename
        p.parent.mkdir(parents=True)
        p.write_bytes(self.payload)
        return str(p)

    def repair(self):
        b._repair_locked(self.cache, self.root, self.path, self.repo, self.filename, self.info)

    def quarantine(self):
        return list(self.path.parent.glob(".model.bin.corrupt-*.bad"))

    def no_temporary_artifacts(self):
        self.assertEqual(list(self.cache.glob(".svd-*")), [])
        self.assertEqual(list(self.path.parent.glob(".sv-model-repair-*.tmp")), [])

    def symlink(self, link, target, *, directory=False):
        try:
            link.symlink_to(target, target_is_directory=directory)
        except (OSError, NotImplementedError) as ex:
            self.skipTest(f"symlinks not supported on this test host ({type(ex).__name__})")

    def test_valid_skips_download_and_quarantine(self):
        self.path.write_bytes(self.payload)
        self.repair()
        self.hub.hf_hub_download.assert_not_called()
        self.assertEqual(self.quarantine(), [])
        self.assertEqual(self.path.read_bytes(), self.payload)
        self.no_temporary_artifacts()

    def test_missing_downloads_only_locked_artifact(self):
        self.repair()
        self.hub.hf_hub_download.assert_called_once()
        self.assertEqual(self.path.read_bytes(), self.payload)
        self.assertEqual(self.quarantine(), [])
        self.no_temporary_artifacts()

    def test_fresh_install_creates_missing_cache(self):
        for folder in (self.path.parent, *self.path.parent.parents):
            if folder == self.base:
                break
            folder.rmdir()
        self.assertFalse(self.cache.exists())
        self.repair()
        self.assertEqual(self.path.read_bytes(), self.payload)
        self.assertEqual(self.quarantine(), [])
        self.hub.hf_hub_download.assert_called_once()
        self.no_temporary_artifacts()

    def test_repair_only_accepts_manifest_path_and_hash_entry(self):
        wrong_revision = self.root / "snapshots" / ("b" * 40) / self.filename
        with self.assertRaises(RuntimeError):
            b._repair_locked(self.cache, self.root, wrong_revision, self.repo, self.filename, self.info)
        with self.assertRaises(RuntimeError):
            b._repair_locked(self.cache, self.root, self.path, self.repo, self.filename,
                             {**self.info, "size": self.info["size"]+1})
        self.hub.hf_hub_download.assert_not_called()
        self.assertFalse(wrong_revision.exists())

    def test_wrong_sha_and_wrong_size_quarantine_then_repair(self):
        for bad in (b"x" * len(self.payload), b"wrong"):
            with self.subTest(bad=bad):
                self.path.write_bytes(bad)
                count = len(self.quarantine())
                self.repair()
                self.assertEqual(self.path.read_bytes(), self.payload)
                self.assertEqual(len(self.quarantine()), count + 1)
                self.assertIn(bad, [p.read_bytes() for p in self.quarantine()])
                self.no_temporary_artifacts()
        self.assertEqual(self.hub.hf_hub_download.call_count, 2)

    def test_download_failure_never_changes_corrupt_original(self):
        bad = b"corrupt"
        self.path.write_bytes(bad)
        self.hub.hf_hub_download.side_effect = OSError("simulated network loss")
        with self.assertRaises(OSError):
            self.repair()
        self.assertEqual(self.path.read_bytes(), bad)
        self.assertEqual(self.quarantine(), [])
        self.no_temporary_artifacts()

    def test_partial_download_failure_cleans_staging_only(self):
        self.path.write_bytes(b"damaged")
        def partial(**opts):
            candidate = Path(opts["cache_dir"]) / "partial"
            candidate.write_bytes(b"partial remote bytes")
            raise ConnectionError("simulated connection lost")
        self.hub.hf_hub_download.side_effect = partial
        with self.assertRaises(ConnectionError):
            self.repair()
        self.assertEqual(self.path.read_bytes(), b"damaged")
        self.assertEqual(self.quarantine(), [])
        self.no_temporary_artifacts()

    def test_invalid_remote_sha_refuses_activation(self):
        bad = b"corrupt"
        self.path.write_bytes(bad)
        def wrong(**opts):
            path = Path(self.download(**opts))
            path.write_bytes(b"z" * len(self.payload))
            return str(path)
        self.hub.hf_hub_download.side_effect = wrong
        with self.assertRaises(RuntimeError):
            self.repair()
        self.assertEqual(self.path.read_bytes(), bad)
        self.assertEqual(self.quarantine(), [])
        self.no_temporary_artifacts()

    def test_wrong_returned_path_even_if_same_bytes_never_activates(self):
        self.path.write_bytes(b"damaged")
        external = self.base / "unrelated.bin"
        external.write_bytes(self.payload)
        self.hub.hf_hub_download.side_effect = None
        self.hub.hf_hub_download.return_value = str(external)
        with self.assertRaises(RuntimeError):
            self.repair()
        self.assertEqual(self.path.read_bytes(), b"damaged")
        self.assertEqual(external.read_bytes(), self.payload)
        self.assertEqual(self.quarantine(), [])
        self.no_temporary_artifacts()

    def test_snapshot_link_to_shared_blob_repaired_without_mutating_blob(self):
        shared = self.cache / "blobs" / "aa" / "test-blob"
        shared.parent.mkdir(parents=True)
        shared.write_bytes(b"bad blob bytes")
        self.symlink(self.path, shared)
        sibling = self.path.with_name("other.bin")
        self.symlink(sibling, shared)
        self.repair()
        self.assertFalse(self.path.is_symlink())
        self.assertEqual(self.path.read_bytes(), self.payload)
        self.assertTrue(sibling.is_symlink())
        self.assertEqual(shared.read_bytes(), b"bad blob bytes")
        self.assertEqual(sibling.read_bytes(), b"bad blob bytes")
        self.assertEqual(self.quarantine()[0].read_bytes(), b"bad blob bytes")
        self.no_temporary_artifacts()

    def test_valid_snapshot_blob_link_is_preserved(self):
        blob = self.root / "blobs" / "valid"
        blob.parent.mkdir(parents=True)
        blob.write_bytes(self.payload)
        self.symlink(self.path, blob)
        self.repair()
        self.assertTrue(self.path.is_symlink())
        self.hub.hf_hub_download.assert_not_called()
        self.assertEqual(blob.read_bytes(), self.payload)

    def test_broken_internal_blob_link_repaired_as_missing(self):
        blob = self.root / "blobs" / "missing"
        blob.parent.mkdir(parents=True)
        self.symlink(self.path, blob)
        self.repair()
        self.assertFalse(self.path.is_symlink())
        self.assertEqual(self.path.read_bytes(), self.payload)
        self.assertFalse(blob.exists())
        self.assertEqual(self.quarantine(), [])

    def test_escaped_leaf_link_rejected_even_when_bytes_match(self):
        outside = self.base / "private.bin"
        outside.write_bytes(self.payload)
        self.symlink(self.path, outside)
        with self.assertRaises(RuntimeError):
            self.repair()
        self.hub.hf_hub_download.assert_not_called()
        self.assertTrue(self.path.is_symlink())
        self.assertEqual(outside.read_bytes(), self.payload)
        self.assertEqual(self.quarantine(), [])

    def test_parent_link_rejected_before_download(self):
        outside = self.base / "private-directory"
        outside.mkdir()
        self.path.parent.rmdir()
        self.symlink(self.path.parent, outside, directory=True)
        with self.assertRaises(RuntimeError):
            self.repair()
        self.hub.hf_hub_download.assert_not_called()
        self.assertEqual(list(outside.iterdir()), [])

    def test_nested_blob_link_escape_rejected(self):
        outside = self.base / "private.bin"
        outside.write_bytes(self.payload)
        blob = self.root / "blobs" / "indirect"
        blob.parent.mkdir(parents=True)
        self.symlink(blob, outside)
        self.symlink(self.path, blob)
        with self.assertRaises(RuntimeError):
            self.repair()
        self.hub.hf_hub_download.assert_not_called()
        self.assertEqual(outside.read_bytes(), self.payload)

    def test_non_regular_target_rejected(self):
        self.path.mkdir()
        with self.assertRaises(RuntimeError):
            self.repair()
        self.hub.hf_hub_download.assert_not_called()
        self.assertTrue(self.path.is_dir())

    def test_atomic_replace_failure_leaves_original(self):
        self.path.write_bytes(b"damaged")
        with patch.object(b.os, "replace", side_effect=OSError("file in use")):
            with self.assertRaises(OSError):
                self.repair()
        self.assertEqual(self.path.read_bytes(), b"damaged")
        self.assertEqual(self.quarantine()[0].read_bytes(), b"damaged")
        self.no_temporary_artifacts()

    def test_concurrent_valid_activation_not_overwritten(self):
        self.path.write_bytes(b"damaged")
        def racing(**opts):
            source = self.download(**opts)
            self.path.write_bytes(self.payload)
            return source
        self.hub.hf_hub_download.side_effect = racing
        self.repair()
        self.assertEqual(self.path.read_bytes(), self.payload)
        self.assertEqual(self.quarantine(), [])
        self.no_temporary_artifacts()

    def test_offline_pinned_paths_never_repairs_corrupt_or_missing(self):
        fixture = self.base / "fixture-lock.json"
        manifest = {"schema": 1, "sdk_version": "qa", "repositories":
                    {key: self.repo for key in ("vieneu", "moss_cpu", "moss_gpu")}}
        fixture.write_text(json.dumps(manifest), encoding="utf8")
        with patch.dict(os.environ, {"HF_HUB_CACHE": str(self.cache)}), \
             patch.object(b, "MODEL_LOCK", fixture), patch.object(b, "package_version", return_value="qa"):
            self.path.write_bytes(b"wrong")
            with self.assertRaises(RuntimeError):
                b._pinned_paths("cpu", prepare=False)
            self.assertEqual(self.path.read_bytes(), b"wrong")
            self.path.unlink()
            with self.assertRaises(RuntimeError):
                b._pinned_paths("cpu", prepare=False)
            self.assertFalse(self.path.exists())
            repaired = b._pinned_paths("cpu", prepare=True)
        self.assertEqual(repaired["vieneu"], self.path.parents[1])
        self.assertEqual(self.path.read_bytes(), self.payload)
        self.assertEqual(self.hub.hf_hub_download.call_count, 1)
        self.no_temporary_artifacts()

    def test_lock_fields_reject_escaped_or_unsafe_filenames(self):
        for name in ("../outside", "x/../outside", "C:/unsafe", "x\\file", "NUL", "x/file.", "x/CON.txt"):
            with self.subTest(name=name), self.assertRaises(RuntimeError):
                b._locked_repo_parts(self.repo, name)
        for repo in ({"repo": "../official"}, {"revision": "main"}):
            with self.subTest(repo=repo), self.assertRaises(RuntimeError):
                b._locked_repo_parts({**self.repo, **repo}, self.filename)


if __name__ == "__main__":
    unittest.main(verbosity=2)
