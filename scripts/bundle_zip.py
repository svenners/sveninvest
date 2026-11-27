import os
import zipfile
import time
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DEST_ZIP = BASE_DIR.parent / "sveninvest.zip"

exclude_dirs = {'.venv', '__pycache__', '.pytest_cache', '.git'}
exclude_files = {'sveninvest_test.db', '.DS_Store', 'sveninvest.zip'}

if DEST_ZIP.exists():
    DEST_ZIP.unlink()

count = 0
with zipfile.ZipFile(DEST_ZIP, 'w', compression=zipfile.ZIP_DEFLATED) as z:
    for root, dirs, files in os.walk(BASE_DIR):
        dirs[:] = [d for d in dirs if d not in exclude_dirs]
        for d in dirs:
            full_d = os.path.join(root, d)
            rel_d = os.path.relpath(full_d, BASE_DIR).replace('\\', '/') + '/'
            zinfo = zipfile.ZipInfo(rel_d)
            zinfo.date_time = time.localtime(os.path.getmtime(full_d))[:6]
            zinfo.external_attr = (0o755 << 16) | 0x10
            z.writestr(zinfo, '')

        for f in files:
            if f in exclude_files or f.endswith('.pyc'):
                continue
            full_f = os.path.join(root, f)
            rel_f = os.path.relpath(full_f, BASE_DIR).replace('\\', '/')
            zinfo = zipfile.ZipInfo(rel_f)
            zinfo.date_time = time.localtime(os.path.getmtime(full_f))[:6]
            zinfo.compress_type = zipfile.ZIP_DEFLATED
            zinfo.external_attr = 0o644 << 16
            with open(full_f, 'rb') as fp:
                z.writestr(zinfo, fp.read())
            count += 1

size_kb = DEST_ZIP.stat().st_size / 1024
print(f"Created {DEST_ZIP.name} ({count} files, {size_kb:.1f} KB)")
