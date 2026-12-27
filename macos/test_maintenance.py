"""Portable offline fixtures. Actual anchored removal is exercised on macOS/Linux."""
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parent))
import maintenance as m


def safe(_):
    return None


class MaintenanceFixtures(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix="softviet-maintenance-")
        self.root=Path(self.temp.name).resolve()
        self.versions=self.root/"versions"
        self.versions.mkdir()
        data=self.root/"data"
        data.mkdir()
        self.private=data/"user-history.wav"
        self.private.write_bytes(b"private fixture")
        self.current=self.new("CURRENT1","2.5.3")
        self.previous=self.new("PREVIOUS")
        self.owner=self.new("KOKORO01")
        self.old=self.new("OLDTEST1")
        self.running=self.new("RUNNING1")
        self.uncertain=self.new("UNKNOWN1")
        self.legacy=self.new("LEGACY01","2.5.0",marker=False)
        self.foreign=self.versions/"user-not-a-version"
        self.foreign.mkdir()
        self.ptr(self.root/"current",self.current)
        self.ptr(self.root/"previous",self.previous)
        self.ptr(self.current/"kokoro-path",self.owner/"kokoro")
        (self.owner/"kokoro").mkdir()
        self.original=self.private.read_bytes()

    def tearDown(self):
        self.temp.cleanup()

    @staticmethod
    def ptr(file,path):
        file.write_text(str(path)+"\n",encoding="utf8")

    def new(self,suffix,release="2.5.1",marker=True):
        path=self.versions/f"{release}-arm64-{suffix}"
        path.mkdir()
        (path/"app").mkdir()
        (path/"venv/bin").mkdir(parents=True)
        (path/"app/vieneu_studio.py").write_text("# fixture")
        (path/"venv/bin/python").write_text("# fixture")
        (path/"version").write_text(release+"-macos\n",encoding="utf8")
        self.ptr(path/"kokoro-path",path/"kokoro-unavailable")
        if marker:
            (path/m.MARKER).write_text(json.dumps(
                {"schema":1,"product":m.PRODUCT,"release":release,"arch":"arm64",
                 "name":path.name,"verified":True})+"\n",encoding="utf8")
        return path

    def rows(self,fn=safe):
        return {r.name:r for r in m.plan(self.root,fn)}

    def test_current_previous_reference_running_uncertain_and_legacy_preserved(self):
        def check(p):
            return {self.running.name:"running",self.uncertain.name:"inspection uncertain"}.get(p.name)
        rows=self.rows(check)
        for p in (self.current,self.previous,self.owner,self.running,self.uncertain,self.legacy,self.foreign):
            self.assertFalse(rows[p.name].eligible,p.name)
        self.assertTrue(rows[self.old.name].eligible)
        self.assertEqual(self.private.read_bytes(),self.original)

    def test_mixed_release_ownership_preserves_rollback(self):
        newer_retired=self.new("RETIRE52","2.5.2")
        retired3=self.new("RETIRE53","2.5.3")
        unknown=self.new("UNKNOWN4","2.5.4")
        rows=self.rows()
        self.assertFalse(rows[self.current.name].eligible)
        self.assertFalse(rows[self.previous.name].eligible)
        self.assertFalse(rows[self.owner.name].eligible)
        self.assertTrue(rows[self.old.name].eligible)  # valid retired 2.5.1
        self.assertTrue(rows[newer_retired.name].eligible)
        self.assertTrue(rows[retired3.name].eligible)
        self.assertFalse(rows[unknown.name].eligible)
        self.assertFalse(rows[self.legacy.name].eligible)
        self.ptr(self.root/"current",self.previous)  # user chooses retained 2.5.1
        self.ptr(self.root/"previous",self.current)
        self.assertFalse(self.rows()[self.previous.name].eligible)
        self.assertFalse(self.rows()[self.current.name].eligible)
        self.assertEqual(self.private.read_bytes(),self.original)

    def test_missing_or_linked_pointer_fail_closed(self):
        (self.root/"current").unlink()
        with self.assertRaises(m.Unsafe):
            self.rows()
        self.ptr(self.root/"current",self.current)
        self.ptr(self.current/"kokoro-path",self.root/"data")
        with self.assertRaises(m.Unsafe):
            self.rows()
        self.assertEqual(self.private.read_bytes(),self.original)

    def test_tampered_marker_and_unverified_install(self):
        (self.old/m.MARKER).write_text("{}")
        self.assertFalse(self.rows()[self.old.name].eligible)
        (self.running/"version").write_text("2.5.0-macos\n")
        self.assertFalse(self.rows()[self.running.name].eligible)
        (self.uncertain/"kokoro-path").unlink()
        self.assertFalse(self.rows()[self.uncertain.name].eligible)

    def test_unexpected_top_level_file_keeps_version(self):
        personal=self.old/"personal.wav"
        personal.write_bytes(b"private fixture")
        self.assertFalse(self.rows()[self.old.name].eligible)
        self.assertEqual(personal.read_bytes(),b"private fixture")

    def test_cross_reference_from_retired_version_preserves_dependency(self):
        self.ptr(self.legacy/"kokoro-path",self.old/"kokoro")
        (self.old/"kokoro").mkdir()
        self.assertFalse(self.rows()[self.old.name].eligible)

    def test_lock_blocks_maintenance_and_path_traversal(self):
        with m.setup_lock(self.root):
            with self.assertRaises(m.Unsafe):
                m.remove_verified(self.root,self.old.name,use_check=safe)
        for path in ("../data",str(self.old),self.current.name):
            with self.assertRaises(m.Unsafe):
                m.remove_verified(self.root,path,use_check=safe)
        self.assertEqual(self.private.read_bytes(),self.original)

    def test_external_symlink_preserved_and_not_followed(self):
        try:
            (self.old/"app/external").symlink_to(self.private)
            linked=self.versions/"2.5.1-arm64-LINKTEST"
            linked.symlink_to(self.private.parent,target_is_directory=True)
        except (OSError,NotImplementedError):
            self.skipTest("Symlinks unavailable on this Windows host")
        rows=self.rows()
        self.assertFalse(rows[self.old.name].eligible)
        self.assertFalse(rows[linked.name].eligible)
        self.assertEqual(self.private.read_bytes(),self.original)

    @unittest.skipUnless(sys.platform in ("darwin","linux") and shutil.rmtree.avoids_symlink_attacks,
                         "Anchored recursive removal supported only on Unix")
    def test_exact_removal_and_all_protected_files_preserved(self):
        before,after=m.remove_verified(self.root,self.old.name,use_check=safe)
        self.assertGreaterEqual(before,0)
        self.assertIsNotNone(after)
        self.assertGreaterEqual(after,0)
        self.assertFalse(self.old.exists())
        for p in (self.current,self.previous,self.owner,self.legacy,self.foreign,self.running,self.uncertain):
            self.assertTrue(p.exists())
        self.assertEqual(self.private.read_bytes(),self.original)

    def test_logical_bytes_include_verified_protected_versions_no_file_reads(self):
        payload=self.old/"app/fixture.bin"
        payload.write_bytes(b"x"*4096)
        expected=sum(f.stat().st_size for f in self.old.rglob("*") if f.is_file())
        original_open=Path.open
        def guarded_open(path,*args,**kwargs):
            if path.name=="fixture.bin":
                raise AssertionError("Contents must not be opened to estimate bytes")
            return original_open(path,*args,**kwargs)
        with patch.object(Path,"open",guarded_open):
            rows=self.rows()
        self.assertEqual(rows[self.old.name].logical_bytes,expected)
        self.assertIsNotNone(rows[self.current.name].logical_bytes)
        self.assertFalse(rows[self.current.name].eligible)
        self.assertIsNone(rows[self.legacy.name].logical_bytes)
        self.assertEqual(m.format_gib(m.GIB),"1.00 GiB")
        self.assertEqual(m.format_gib(4096),"< 0.01 GiB")
        self.assertIn("Chưa",m.format_gib(None))

    def test_internal_symlink_not_counted_and_scan_budget_fails_closed(self):
        expected=self.rows()[self.old.name].logical_bytes
        try:
            (self.old/"app/internal").symlink_to(self.old/"app/vieneu_studio.py")
        except (OSError,NotImplementedError):
            self.skipTest("Symlinks unavailable")
        self.assertEqual(self.rows()[self.old.name].logical_bytes,expected)
        with patch("maintenance.MAX_SCAN_ENTRIES",1):
            rows=self.rows()
            self.assertFalse(rows[self.old.name].eligible)
            self.assertIsNone(rows[self.old.name].logical_bytes)

    def test_targeted_recheck_only_scans_selected_version(self):
        with patch("maintenance.verify_owned",wraps=m.verify_owned) as verified:
            rows=m.plan(self.root,safe,only=self.old.name)
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0].name,self.old.name)
        verified.assert_called_once_with(self.old)
        self.ptr(self.legacy/"kokoro-path",self.old/"kokoro")
        (self.old/"kokoro").mkdir()
        self.assertFalse(m.plan(self.root,safe,only=self.old.name)[0].eligible)

    def test_process_uncertainty_and_running_fail_closed(self):
        import subprocess
        with patch("maintenance.subprocess.run",side_effect=OSError("ps unavailable")):
            self.assertIsNotNone(m.in_use(self.old))
        running=subprocess.CompletedProcess([],0,stdout="python "+str(self.old),stderr="")
        with patch("maintenance.subprocess.run",return_value=running):
            self.assertIsNotNone(m.in_use(self.old))
        with patch("maintenance.subprocess.run",side_effect=[
            subprocess.CompletedProcess([],0,stdout="python elsewhere",stderr=""),
            subprocess.CompletedProcess([],1,stdout="",stderr="permission denied")]):
            self.assertIsNotNone(m.in_use(self.old))
        with patch("maintenance.subprocess.run",side_effect=[
            subprocess.CompletedProcess([],0,stdout="python elsewhere",stderr=""),
            subprocess.CompletedProcess([],1,stdout="",stderr="")]):
            self.assertIsNone(m.in_use(self.old))

if __name__=="__main__":
    unittest.main(verbosity=2)
