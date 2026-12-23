"""Update the two editable resources in the bundled Python distribution."""
import json
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

root = Path(__file__).resolve().parent
archive = root / 'payload.zip'
updated = archive.with_suffix('.tmp')
replacements = {
    'bridge.py': (root / 'bridge.py').read_bytes(),
    'lock.json': json.dumps(json.loads((root / 'dependencies.json').read_text('utf8'))).encode()
}
with ZipFile(archive) as source, ZipFile(updated, 'w', ZIP_DEFLATED) as target:
    for name in source.namelist():
        target.writestr(name, replacements[name] if name in replacements else source.read(name))
updated.replace(archive)

