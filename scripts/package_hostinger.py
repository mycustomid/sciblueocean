"""Builds the site and the PHP backend into one archive: python scripts/package_hostinger.py

The database and settings live on the host in sbo-private/ (outside the web
root); they are never part of the archive and survive every deployment.
"""
import pathlib
import shutil
import subprocess
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / 'sbo-hostinger.zip'
FORBIDDEN = ('.env', '.sqlite3', '.key', 'config.php', 'proxy_secret.php', 'api_proxy.php')

subprocess.run([shutil.which('npm'), 'run', 'build'], cwd=ROOT, check=True)
files = {p.relative_to(ROOT / 'dist').as_posix(): p for p in sorted((ROOT / 'dist').rglob('*')) if p.is_file()}
backend = ROOT / 'php-server'
for path in [backend / 'api.php', *sorted((backend / 'api_app').glob('*.php'))]:
    files[path.relative_to(backend).as_posix()] = path
for name in files:
    if name.endswith(FORBIDDEN) or name.startswith(('test-pay', 'studio/print-hub', 'studio/companies')):
        raise SystemExit(f'Refusing to publish {name}')
with zipfile.ZipFile(ARCHIVE, 'w', zipfile.ZIP_DEFLATED) as archive:
    for name, path in files.items():
        archive.write(path, name)
print(f'{ARCHIVE.name}: {len(files)} files, {ARCHIVE.stat().st_size} bytes, backend files {sum(n.startswith("api") for n in files)}')
