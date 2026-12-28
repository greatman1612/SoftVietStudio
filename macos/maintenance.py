#!/usr/bin/env python3
"""Explicit macOS maintenance. Only remove verified, unreferenced installer versions."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import time

PRODUCT = "vn.softviet.studio"
MARKER = ".softviet-owned.json"
VERSION_NAME = re.compile(r"(?P<release>\d+\.\d+\.\d+)-(?P<arch>arm64|x86_64)-[A-Za-z0-9]{8}\Z")
SUPPORTED_OWNER_RELEASES = {"2.5.1", "2.5.2", "2.5.3", "2.6.3"}  # Older unmarked directories are intentionally not inferred.
CURRENT_RELEASES = {"2.5.0-macos", "2.5.1-macos", "2.5.2-macos", "2.5.3-macos", "2.6.3-macos"}
MAX_SCAN_ENTRIES = 200_000
MAX_SCAN_SECONDS = 15
GIB = 1024 ** 3


class Unsafe(RuntimeError):
    pass


@dataclass(frozen=True)
class Entry:
    name: str
    eligible: bool
    reason: str
    identity: tuple[int, int] | None = None
    logical_bytes: int | None = None


def real_dir(path: Path) -> Path:
    if path.is_symlink() or not path.is_dir():
        raise Unsafe(f"Thư mục không hợp lệ/ symlink: {path}")
    return path.resolve(strict=True)


def safe_root(root: Path) -> tuple[Path, Path]:
    root = root.expanduser().absolute()
    # Refuse even a root link, not merely a linked versions directory.
    if root.is_symlink():
        raise Unsafe("Thư mục Studio là symlink.")
    root = real_dir(root)
    versions = root / "versions"
    if real_dir(versions) != versions:
        raise Unsafe("Thư mục versions không phải thư mục trực tiếp.")
    data = root / "data"
    if real_dir(data) != data:
        raise Unsafe("Thư mục dữ liệu không phải thư mục trực tiếp.")
    return root, versions


def owned_regular(path: Path) -> bool:
    try:
        st = path.lstat()
    except OSError:
        return False
    return stat.S_ISREG(st.st_mode) and (not hasattr(os, "getuid") or st.st_uid==os.getuid())


def read_line(path: Path) -> str:
    if not owned_regular(path):
        raise Unsafe(f"Tệp trạng thái không hợp lệ: {path.name}")
    with path.open("r", encoding="utf8") as f:
        text=f.read(4097)
    if len(text)>4096 or not text.endswith("\n") or "\n" in text[:-1] or "\r" in text:
        raise Unsafe(f"Tệp trạng thái không hợp lệ: {path.name}")
    return text[:-1]


def direct_version(raw: str, versions: Path) -> Path:
    p=Path(raw)
    if not p.is_absolute() or p.parent != versions or not VERSION_NAME.fullmatch(p.name):
        raise Unsafe("Đường dẫn phiên bản không hợp lệ.")
    if real_dir(p) != p:
        raise Unsafe("Phiên bản là symlink.")
    return p


def kokoro_reference(raw: str, versions: Path) -> Path:
    path=Path(raw)
    if not path.is_absolute() or path.name not in {"kokoro","kokoro-unavailable"}:
        raise Unsafe("Đường dẫn Kokoro không hợp lệ.")
    owner=direct_version(str(path.parent),versions)
    if path.is_symlink() or (path.exists() and real_dir(path) != path):
        raise Unsafe("Đường dẫn Kokoro là symlink hoặc không hợp lệ.")
    return owner


def identity(path: Path) -> tuple[int,int]:
    st=path.lstat()
    if not stat.S_ISDIR(st.st_mode) or (hasattr(os,"getuid") and st.st_uid!=os.getuid()):
        raise Unsafe("Thư mục không thuộc người dùng hiện tại.")
    return st.st_dev,st.st_ino


def verify_owned(path: Path) -> tuple[tuple[int,int],int]:
    ident=identity(path)
    match=VERSION_NAME.fullmatch(path.name)
    if not match or match["release"] not in SUPPORTED_OWNER_RELEASES:
        raise Unsafe("Phiên bản cũ/không có dấu nhận dạng bộ cài mới.")
    marker=path/MARKER
    if not owned_regular(marker):
        raise Unsafe("Không có dấu nhận dạng bộ cài đáng tin cậy.")
    if marker.stat().st_size > 4096:
        raise Unsafe("Dấu nhận dạng không hợp lệ.")
    try:
        data=json.loads(marker.read_text(encoding="utf8"))
    except (OSError,UnicodeError,ValueError) as e:
        raise Unsafe("Dấu nhận dạng không hợp lệ.") from e
    expected={"schema":1,"product":PRODUCT,"release":match["release"],
              "arch":match["arch"],"name":path.name,"verified":True}
    if data != expected:
        raise Unsafe("Dấu nhận dạng bộ cài không khớp.")
    if read_line(path/"version") != match["release"]+"-macos":
        raise Unsafe("Phiên bản không khớp dấu nhận dạng.")
    if not (path/"venv/bin/python").is_file() or not (path/"app/vieneu_studio.py").is_file():
        raise Unsafe("Bản cài không hoàn chỉnh.")
    expected_top={"app","venv","python","python.tar.gz","runtime.plist",
                  "kokoro","kokoro-unavailable","kokoro-path","version","maintenance.py",MARKER}
    if any(entry.name not in expected_top for entry in path.iterdir()):
        raise Unsafe("Có tệp cấp gốc không thuộc danh sách bộ cài; giữ lại.")
    # Do not traverse linked directories. Even internal symlinks (venv -> python)
    # must resolve into the candidate; external/dangling links make it uncertain.
    def scan_error(e): raise Unsafe(f"Không thể kiểm tra hết thư mục: {e}")
    # Sum regular file st_size during the existing safety pass. This is logical
    # bytes, not on-disk allocated blocks; no file content or symlink targets
    # are read for the estimate, and no linked directories are walked.
    logical_bytes=0
    scanned=0
    start=time.monotonic()
    for base,dirs,files in os.walk(path,followlinks=False,onerror=scan_error):
        for name in dirs+files:
            scanned+=1
            if scanned>MAX_SCAN_ENTRIES or (scanned%256==0 and time.monotonic()-start>MAX_SCAN_SECONDS):
                raise Unsafe("Vượt giới hạn kiểm tra dung lượng; giữ lại.")
            entry=Path(base)/name
            st=entry.lstat()
            if hasattr(os,"getuid") and st.st_uid!=os.getuid():
                raise Unsafe("Có tệp không thuộc người dùng hiện tại.")
            if stat.S_ISLNK(st.st_mode):
                try:
                    target=entry.resolve(strict=True)
                    target.relative_to(path)
                except (OSError,ValueError) as e:
                    raise Unsafe("Có liên kết ra ngoài hoặc không xác định.") from e
            elif stat.S_ISREG(st.st_mode):
                logical_bytes+=st.st_size
            elif not stat.S_ISDIR(st.st_mode):
                raise Unsafe("Có tệp hệ thống đặc biệt, không xóa.")
    return ident,logical_bytes


def in_use(path: Path) -> str | None:
    """Fail closed when process/open-file inspection is incomplete."""
    try:
        ps=subprocess.run(["/bin/ps","-axww","-o","command="],capture_output=True,
                          text=True,timeout=15,check=False)
        if ps.returncode or ps.stderr.strip() or not ps.stdout.strip():
            return "Không xác minh được tiến trình đang chạy."
        if str(path) in ps.stdout:
            return "Có tiến trình đang sử dụng phiên bản."
        lsof=subprocess.run(["/usr/sbin/lsof","-nP","+D",str(path)],
                            capture_output=True,text=True,timeout=45,check=False)
        if lsof.stdout.strip():
            return "Có tệp hoặc thư mục đang được tiến trình mở."
        # lsof exit 1 with no stdout/stderr means no matching open files.
        if lsof.returncode not in (0,1) or lsof.stderr.strip():
            return "Không xác minh được tệp đang mở."
    except (OSError,subprocess.SubprocessError,UnicodeError):
        return "Không xác minh được tiến trình/tệp đang mở."
    return None


def plan(root: Path, use_check=in_use, *, only: str | None=None) -> list[Entry]:
    root,versions=safe_root(root)
    protected: dict[str,str]={}
    # A missing/invalid current pointer means there is no trusted active state.
    # Never clean in this situation. An optional previous pointer may be absent.
    for role in ("current","previous"):
        ptr=root/role
        if role=="previous" and not ptr.exists() and not ptr.is_symlink():
            continue
        candidate=direct_version(read_line(ptr),versions)
        if read_line(candidate/"version") not in CURRENT_RELEASES:
            raise Unsafe(f"Không xác minh được phiên bản {role}.")
        protected[candidate.name]="Đang sử dụng" if role=="current" else "Bản dự phòng quay lại"
    candidates=sorted(versions.iterdir(), key=lambda p:p.name)
    # Cross-version references, including old versions, are preserved.
    # An uncertain pointer may mean a hidden dependency; do not clean anything.
    for candidate in candidates:
        if candidate.is_symlink() or not candidate.is_dir():
            continue  # These are never followed or deleted.
        pointer=candidate/"kokoro-path"
        if not pointer.exists() and not pointer.is_symlink():
            # Active/rollback must have declared their reference; partially staged
            # directories are unknown and conservatively never deleted.
            if candidate.name in protected:
                raise Unsafe("Thiếu thông tin Kokoro của phiên bản được bảo vệ.")
            continue
        try:
            target=kokoro_reference(read_line(pointer),versions)
        except (Unsafe,OSError,UnicodeError):
            raise Unsafe(f"Không xác minh được tham chiếu Kokoro của {candidate.name}.")
        if target != candidate:
            protected.setdefault(target.name,"Kokoro được phiên bản khác tham chiếu")
    out=[]
    for candidate in candidates:
        if only is not None and candidate.name != only:
            continue
        logical=None
        ident=None
        try:
            if candidate.is_symlink() or not candidate.is_dir():
                raise Unsafe("Không phải thư mục phiên bản trực tiếp.")
            ident,logical=verify_owned(candidate)
            if candidate.name in protected:
                raise Unsafe(protected[candidate.name])
            if not (candidate/"kokoro-path").is_file():
                raise Unsafe("Thiếu bản ghi Kokoro.")
            reason=use_check(candidate)
            if reason:
                raise Unsafe(reason)
            out.append(Entry(candidate.name,True,"Có thể dọn nếu người dùng xác nhận",ident,logical))
        except (Unsafe,OSError,UnicodeError) as e:
            reason=protected.get(candidate.name,str(e))
            out.append(Entry(candidate.name,False,reason,ident,logical))
    return out


@contextmanager
def setup_lock(root:Path):
    root,versions=safe_root(root)
    lock=root/".setup-lock"
    try:
        lock.mkdir(mode=0o700)
    except OSError as e:
        raise Unsafe("Đang có cài đặt/bảo trì, hoặc khóa chưa được xác minh. Không xóa.") from e
    try:
        yield root,versions
    finally:
        lock.rmdir()


def remove_verified(root:Path,name:str,*,use_check=in_use) -> tuple[int,int | None]:
    if not VERSION_NAME.fullmatch(name):
        raise Unsafe("Chỉ nhập tên phiên bản trong danh sách, không nhập đường dẫn.")
    with setup_lock(root) as (root,versions):
        row=next((e for e in plan(root,use_check,only=name) if e.name==name),None)
        if not row or not row.eligible:
            raise Unsafe("Phiên bản không đủ điều kiện xóa: "+(row.reason if row else name))
        candidate=versions/name
        # Check process/pointer state again just before the sole recursive removal.
        recheck=next((e for e in plan(root,use_check,only=name) if e.name==name),None)
        if not recheck or not recheck.eligible or recheck.identity!=row.identity:
            raise Unsafe("Trạng thái phiên bản đã đổi. Hãy kiểm tra lại.")
        if sys.platform not in ("darwin","linux") or not shutil.rmtree.avoids_symlink_attacks:
            raise Unsafe("Nền tảng không hỗ trợ xóa theo thư mục an toàn.")
        free_before=shutil.disk_usage(versions).free
        fd=os.open(versions,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        try:
            st=os.stat(name,dir_fd=fd,follow_symlinks=False)
            if not stat.S_ISDIR(st.st_mode) or (st.st_dev,st.st_ino)!=row.identity:
                raise Unsafe("Đường dẫn phiên bản thay đổi. Không xóa.")
            shutil.rmtree(name,dir_fd=fd)
        finally:
            os.close(fd)
        try:
            free_after=shutil.disk_usage(versions).free
        except OSError:
            free_after=None
        return free_before,free_after


def format_gib(value:int | None) -> str:
    # Small nonzero fixtures/versions must not visually become exactly 0.
    if value is None:
        return "Chưa xác minh được"
    if 0 < value/GIB < .005:
        return "< 0.01 GiB"
    return f"{value/GIB:,.2f} GiB"


def main():
    parser=argparse.ArgumentParser(description="Soft Việt Studio – Bảo trì phiên bản cũ")
    parser.add_argument("--root",type=Path,required=True,help=argparse.SUPPRESS)
    parser.add_argument("--delete",metavar="VERSION",help="Chọn đúng tên bản cũ trong danh sách để xác nhận xóa.")
    args=parser.parse_args()
    try:
        if args.delete:
            if not sys.stdin.isatty():
                raise Unsafe("Cần xác nhận trực tiếp trong Terminal; không hỗ trợ xóa tự động.")
            expected="XOA "+args.delete
            if input('Gõ nguyên văn "'+expected+'" để xóa riêng phiên bản này: ') != expected:
                print("Đã hủy; không xóa.")
                return 1
            before,after=remove_verified(args.root,args.delete)
            print("Đã xóa bản cũ "+args.delete+"; dữ liệu dùng chung được giữ nguyên.")
            print(f"Dung lượng trống thực tế trước: {format_gib(before)}")
            print(f"Dung lượng trống thực tế sau: {format_gib(after)}")
            if after is not None:
                print(f"Thay đổi dung lượng trống: {(after-before)/GIB:+,.2f} GiB (có thể chịu ảnh hưởng bởi tiến trình khác/APFS).")
        else:
            with setup_lock(args.root) as (root,_):
                for row in plan(root):
                    print(f"{'CÓ THỂ DỌN' if row.eligible else 'GIỮ LẠI'} | {row.name} | {format_gib(row.logical_bytes)} | {row.reason}")
                print(f"Dung lượng trống hiện tại: {format_gib(shutil.disk_usage(root/'versions').free)}")
            print("Dung lượng phiên bản là ước tính kích thước tệp logic, không bao gồm liên kết; không phải dung lượng chắc chắn thu hồi.")
            print("Chỉ liệt kê. Để dọn một phiên bản, chạy maintenance.command --delete TÊN_PHIÊN_BẢN; xác nhận trong Terminal.")
        return 0
    except (Unsafe,OSError,UnicodeError) as e:
        print("Bảo trì dừng an toàn: "+str(e),file=sys.stderr)
        return 2


if __name__=="__main__":
    raise SystemExit(main())
