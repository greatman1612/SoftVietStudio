"""Release lock integrity and Windows wheel compatibility, no network required."""
import json
from pathlib import Path, PurePosixPath
import re
import unittest
from urllib.parse import urlsplit, unquote

from packaging.tags import sys_tags
from packaging.utils import canonicalize_name, parse_wheel_filename

APP=Path(__file__).resolve().parents[1]/"payload/app"


class ReleaseLocks(unittest.TestCase):
    def lock(self, kind):
        packages = {}
        for line in (APP/f"requirements-{kind}.lock.txt").read_text(encoding="utf8").splitlines():
            if not line or line.startswith("#"):
                continue
            match = re.fullmatch(r"([a-z0-9_.-]+) @ (https://\S+) --hash=sha256:([0-9a-f]{64})",line)
            self.assertIsNotNone(match, f"Unpinned or unexpected wheel declaration: {line}")
            name, url, digest = match.groups()
            parsed = urlsplit(url)
            self.assertIn(parsed.netloc, ("files.pythonhosted.org","download-r2.pytorch.org","download.pytorch.org"))
            self.assertFalse(parsed.query or parsed.fragment or parsed.username)
            filename=unquote(PurePosixPath(parsed.path).name)
            wheel_name,version,_,tags = parse_wheel_filename(filename)
            self.assertEqual(wheel_name,canonicalize_name(name))
            self.assertNotIn(canonicalize_name(name),packages)
            self.assertTrue(any(t.platform in ("any","win_amd64") for t in tags))
            import sys
            if sys.platform == "win32" and sys.version_info[:2]==(3,13):
                self.assertTrue(tags.intersection(set(sys_tags())),f"Incompatible Python 3.13 x64 wheel: {filename}")
            packages[canonicalize_name(name)]={"version":str(version),"digest":digest,"url":url}
        self.assertGreater(len(packages),50)
        return packages

    def test_locked_cpu_gpu_and_sdk_match(self):
        cpu=self.lock("cpu")
        gpu=self.lock("gpu")
        for name in ("torch","torchaudio"):
            self.assertNotIn(name,cpu)
            self.assertIn(name,gpu)
            self.assertIn("+cu128",gpu[name]["version"])
        for name in ("vieneu","tokenizers","numpy","onnxruntime","scipy","soundfile"):
            self.assertIn(name,cpu)
            self.assertEqual(cpu[name],gpu[name])
        self.assertEqual(cpu["tokenizers"]["version"],"0.22.2")
        manifest=json.loads((APP/"vieneu-model-lock.json").read_text(encoding="utf8"))
        self.assertEqual(cpu["vieneu"]["version"],manifest["sdk_version"])

    def test_model_revision_and_artifact_hashes(self):
        manifest=json.loads((APP/"vieneu-model-lock.json").read_text(encoding="utf8"))
        self.assertEqual(manifest["schema"],1)
        self.assertEqual(set(manifest["repositories"]),{"vieneu","moss_cpu","moss_gpu"})
        for key, repo in manifest["repositories"].items():
            with self.subTest(repo=key):
                self.assertRegex(repo["revision"],r"^[a-f0-9]{40}$")
                self.assertTrue(repo["metadata"].startswith("https://huggingface.co/"))
                self.assertIn(repo["revision"],repo["metadata"])
                self.assertTrue(repo["files"])
                for filename, artifact in repo["files"].items():
                    p=PurePosixPath(filename)
                    self.assertFalse(p.is_absolute() or ".." in p.parts or "\\" in filename)
                    self.assertIn(artifact["backend"],("cpu","gpu","common"))
                    self.assertRegex(artifact["sha256"],r"^[0-9a-f]{64}$")
                    self.assertIsInstance(artifact["size"],int)
                    self.assertGreater(artifact["size"],0)
                    if artifact.get("official_lfs_sha256"):
                        self.assertEqual(artifact["official_lfs_sha256"],artifact["sha256"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
