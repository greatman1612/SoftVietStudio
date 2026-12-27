"""CPU selection/offline environment behavior; no external package or model required."""
import builtins
import hashlib
import json
from pathlib import Path
import os
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "payload/app"))
from vieneu_studio_backend import configure_environment, load_backend, _pinned_paths, _verify_model_file


class FakeVieneu:
    def __init__(self, **opts):
        self.opts = opts
        self.backend = opts["backend"]

    def list_preset_voices(self):
        return [("QA", "qa")]


class BackendTests(unittest.TestCase):
    def test_explicit_cpu_does_not_import_torch(self):
        viu = types.ModuleType("vieneu")
        viu.Vieneu = FakeVieneu
        actual_import = builtins.__import__
        attempts = []

        def guarded_import(name, *args, **kwargs):
            if name == "torch" or name.startswith("torch."):
                attempts.append(name)
                raise AssertionError("Explicit CPU requested torch")
            return actual_import(name, *args, **kwargs)

        paths = {"vieneu": Path("verified-vieneu"), "moss_cpu": Path("verified-codec")}
        def construct_cpu(cls, verified):
            self.assertIs(cls, FakeVieneu)
            self.assertEqual(verified, paths)
            return cls(mode="v3turbo",device="cpu",backend="onnx",precision="fp32")
        with (patch.dict(sys.modules, {"vieneu": viu}),
              patch("builtins.__import__", side_effect=guarded_import),
              patch("vieneu_studio_backend._pinned_paths", return_value=paths) as pin,
              patch("vieneu_studio_backend._construct_cpu", side_effect=construct_cpu)):
            engine, torch, presets = load_backend("cpu")
            pin.assert_called_once_with("cpu",prepare=False)
        self.assertEqual(attempts, [])
        self.assertIsNone(torch)
        self.assertEqual(engine.opts, dict(mode="v3turbo",device="cpu",backend="onnx",precision="fp32"))
        self.assertEqual(presets, [("QA","qa")])

    def test_exact_snapshot_and_hash_are_enforced(self):
        payload = b"synthetic-model-test-fixture"
        entry = {"size":len(payload), "sha256":hashlib.sha256(payload).hexdigest(), "backend":"common"}
        revision = "a" * 40
        manifest = {"schema":1, "sdk_version":"qa-sdk", "repositories":{
            key: {"repo":"example/"+key, "revision":revision, "files":{"file.bin":entry}}
            for key in ("vieneu","moss_cpu","moss_gpu")
        }}
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            cache = root/"hub"
            mf = root/"fixture-lock.json"
            mf.write_text(json.dumps(manifest),encoding="utf8")
            snapshot_files = {}
            for key in ("vieneu","moss_cpu"):
                repo = cache/("models--example--"+key)
                wrong = repo/"snapshots"/("b"*40)
                refs = repo/"refs"
                refs.mkdir(parents=True)
                (refs/"main").write_text("b"*40)
                wrong.mkdir(parents=True)
                (wrong/"file.bin").write_bytes(b"wrong revision")
                snapshot = repo/"snapshots"/revision
                snapshot.mkdir()
                pfile = snapshot/"file.bin"
                pfile.write_bytes(payload)
                snapshot_files[key]=pfile
            env={"HF_HUB_CACHE":str(cache)}
            with patch.dict(os.environ,env), patch("vieneu_studio_backend.MODEL_LOCK", mf), patch("vieneu_studio_backend.package_version",return_value="qa-sdk"):
                verified = _pinned_paths("cpu", prepare=False)
                self.assertEqual(verified["vieneu"].resolve(),snapshot_files["vieneu"].parent.resolve())
                self.assertEqual(verified["moss_cpu"].resolve(),snapshot_files["moss_cpu"].parent.resolve())
                # Same size, wrong bytes: prevents accidentally trusting refs/main or corrupt cache.
                snapshot_files["vieneu"].write_bytes(b"x"*len(payload))
                with self.assertRaises(RuntimeError):
                    _pinned_paths("cpu", prepare=False)
                snapshot_files["vieneu"].unlink()
                with self.assertRaises(RuntimeError):
                    _pinned_paths("cpu", prepare=False)
            with patch("vieneu_studio_backend.MODEL_LOCK", mf), patch("vieneu_studio_backend.package_version",return_value="different-sdk"):
                with self.assertRaises(RuntimeError):
                    _pinned_paths("cpu",prepare=False)

    def test_shared_cache_blob_is_verified_but_external_path_is_rejected(self):
        payload = b"synthetic blob"
        info = {"size":len(payload), "sha256":hashlib.sha256(payload).hexdigest()}
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            repo = root/"hub/models--official--repo"
            repo.mkdir(parents=True)
            shared = root/"hub/blobs"/info["sha256"][:2]/info["sha256"]
            shared.parent.mkdir(parents=True)
            external = root/"external.bin"
            sibling = root/"hub/models--unrelated--repo"/"test.bin"
            sibling.parent.mkdir()
            for f in (shared,external,sibling):
                f.write_bytes(payload)
            _verify_model_file(shared,repo,info)
            for f in (external,sibling):
                with self.assertRaises(RuntimeError):
                    _verify_model_file(f,repo,info)
            shared.write_bytes(b"x"*len(payload))
            with self.assertRaises(RuntimeError):
                _verify_model_file(shared,repo,info)

    def test_offline_flags_and_private_cache(self):
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ, {}, clear=False):
            root = Path(d).resolve()
            os.environ.pop("VIENEU_CACHE_DIR", None)
            os.environ["HF_HOME"] = str(root/"unrelated")
            configure_environment(root, prepare=False)
            self.assertEqual(os.environ["HF_HOME"], str((root/"model-cache").resolve()))
            self.assertEqual(os.environ["HF_HUB_OFFLINE"], "1")
            self.assertEqual(os.environ["TRANSFORMERS_OFFLINE"], "1")
            self.assertEqual(os.environ["HF_HUB_DISABLE_IMPLICIT_TOKEN"], "1")
            configure_environment(root, prepare=True)
            self.assertNotIn("HF_HUB_OFFLINE", os.environ)
            self.assertNotIn("TRANSFORMERS_OFFLINE", os.environ)

    def test_configure_environment_canonicalizes_explicit_cache_alias(self):
        # Production configure_environment normalizes the explicitly selected
        # cache root before handing it to the strict integrity verifier.
        # Keep this fixture portable: Windows TemporaryDirectory may already
        # use an 8.3 alias; the ".." component is an additional alias on all OSes.
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ, {}, clear=False):
            base = Path(d)
            (base / "alias").mkdir()
            explicit = base / "alias" / ".." / "selected-cache"
            os.environ["VIENEU_CACHE_DIR"] = str(explicit)
            configure_environment(base, prepare=False)
            expected = explicit.resolve()
            self.assertEqual(Path(os.environ["HF_HOME"]), expected)
            self.assertEqual(Path(os.environ["HF_HUB_CACHE"]), expected / "hub")
            self.assertEqual(Path(os.environ["HF_HUB_CACHE"]).resolve(), expected / "hub")


if __name__ == "__main__":
    unittest.main(verbosity=2)

