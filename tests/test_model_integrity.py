import hashlib,sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'payload'/'app'))
from vieneu_studio_backend import _verify_model_file

class ModelIntegrityTests(unittest.TestCase):
    def test_verified_then_tampered_or_missing(self):
        with tempfile.TemporaryDirectory(prefix='sv-model-integrity-') as d:
            p=Path(d).resolve();repo=p/'hub'/'models--official';repo.mkdir(parents=True)
            f=repo/'artifact';f.write_bytes(b'pinned')
            info={'size':6,'sha256':hashlib.sha256(b'pinned').hexdigest()}
            _verify_model_file(f,repo,info)
            f.write_bytes(b'edited')
            with self.assertRaises(RuntimeError): _verify_model_file(f,repo,info)
            with self.assertRaises(RuntimeError): _verify_model_file(repo/'missing',repo,info)
