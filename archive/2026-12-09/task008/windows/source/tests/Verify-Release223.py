"""Verify the 2.23 staged release; --installed additionally verifies registration/payload."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import zipfile

if not __debug__:
    raise RuntimeError('Release verification requires Python assertions enabled; do not use -O or PYTHONOPTIMIZE.')

ROOT = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser()
parser.add_argument('--installed', action='store_true')
args = parser.parse_args()

def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

subprocess.run([sys.executable, str(ROOT / 'tests/verify_package.py')], check=True,
               capture_output=True, text=True)
result = json.loads((ROOT / 'evidence/package-verification.json').read_text(encoding='utf-8-sig'))
assert result['version'] == '2.23.0.0'
payload = {p.relative_to(ROOT / 'package').as_posix(): p for p in (ROOT / 'package').rglob('*') if p.is_file()}
msix = ROOT / 'TyUwpBrowser-2.23.0-x64.msix'
with zipfile.ZipFile(msix) as archive:
    names = archive.namelist()
    assert len(names) == len(set(n.casefold() for n in names))
    assert archive.testzip() is None
    assert set(names) == set(payload) | {'AppxBlockMap.xml', '[Content_Types].xml'}
    for name, path in payload.items():
        assert hashlib.sha256(archive.read(name)).hexdigest() == sha(path), name
result.update(payload_files=len(payload), msix_sha256=sha(msix), installed_verified=False,
              scope='Staged MSIX CRC, exact payload hashes, build receipt and UWP/package checks. No user data or playback.')
if args.installed:
    pkg = json.loads(subprocess.check_output(['powershell.exe', '-NoProfile', '-Command',
        'Get-AppxPackage -Name Ty.HDR.UwpBrowser | Select-Object Version,InstallLocation,Status | ConvertTo-Json'], text=True))
    assert pkg['Version'] == '2.23.0.0' and pkg['Status'] == 0, pkg
    install = Path(pkg['InstallLocation'])
    assert {p.relative_to(install).as_posix() for p in install.rglob('*') if p.is_file()} == set(payload)
    for name, path in payload.items():
        assert sha(install / name) == sha(path), name
    result.update(installed_verified=True, installed_path=str(install), installed_status='Ok',
                  scope='Staged and installed payload hashes, registration, build receipt and package checks. No user data, commercial playback or physical HDR verification.')
out = ROOT / 'evidence/release-2.23/package-verification.json'
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8')
print(json.dumps(result, indent=2))
