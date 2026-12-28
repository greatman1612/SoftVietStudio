
from pathlib import Path
import tempfile,sys,unittest,json,time
from unittest.mock import patch,MagicMock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"payload/app"))
import vieneu_update as u
class UpdateTests(unittest.TestCase):
    def test_semver_numeric_and_strict(self):
        self.assertGreater(u.version_tuple("v2.10.0"),u.version_tuple("2.9.9"))
        for tag in ("2.6.3-beta","v02.6.3","2.6","https://elsewhere.test","v1.0.0/../../"):
            self.assertIsNone(u.version_tuple(tag))
    def test_stable_filter(self):
        d={"draft":False,"prerelease":False,"tag_name":"v2.7.0","html_url":"https://evil.example"}
        self.assertEqual(u.parse_release(d,"2.6.3")["status"],"available")
        self.assertEqual(u.release_url(d["tag_name"]),u.RELEASES_URL+"/tag/v2.7.0")
        self.assertEqual(u.parse_release(d,"2.7.0")["status"],"current")
        self.assertEqual(u.parse_release(d,"2.8.0")["status"],"ahead")
        for k in ("draft","prerelease"):
            self.assertEqual(u.parse_release({**d,k:True},"2.6.3")["status"],"unavailable")
    def test_network_only_public_endpoint_and_fail_closed(self):
        opener=MagicMock();resp=opener.open.return_value.__enter__.return_value
        resp.read.return_value=json.dumps({"draft":False,"prerelease":False,"tag_name":"v2.7.0"}).encode()
        self.assertEqual(u.check_release("2.6.3",opener)["status"],"available")
        req=opener.open.call_args.args[0]
        self.assertEqual(req.full_url,u.API_URL)
        self.assertEqual(opener.open.call_args.kwargs["timeout"],5)
        self.assertNotIn("Authorization",req.headers)
        self.assertNotIn("2.6.3",str(req.headers))
        resp.read.return_value=b"x"*(u.MAX_RESPONSE+1)
        self.assertEqual(u.check_release("2.6.3",opener)["status"],"unavailable")
        opener.open.side_effect=OSError("offline")
        self.assertEqual(u.check_release("2.6.3",opener)["status"],"unavailable")
    def test_settings_cache_and_disable(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);default=u.load_settings(p);self.assertTrue(default["auto"])
            settings=dict(auto=False,checked_at=time.time(),tag="v2.8.0",failed=False)
            self.assertTrue(u.save_settings(p,settings))
            restored=u.load_settings(p);self.assertFalse(restored["auto"])
            self.assertEqual(u.cached_result(restored,"2.6.3")["status"],"available")
            self.assertIsNone(u.cached_result(restored,"2.6.3",time.time()+u.CACHE_SECONDS+1))
            (p/"studio-updates.json").write_text("[]")
            self.assertTrue(u.load_settings(p)["auto"])
    def test_no_redirect(self):
        self.assertIsNone(u.NoRedirect().redirect_request(None,None,302,None,{}, "https://evil.example"))

