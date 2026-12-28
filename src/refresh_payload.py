"""Update the two editable resources in the bundled Python distribution."""
import json
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

root = Path(__file__).resolve().parent
archive = root / 'payload.zip'
updated = archive.with_suffix('.tmp')
replacements = {
    'cad_3d.py': (root / 'cad_3d.py').read_bytes(),
    'bridge.py': (root / 'bridge.py').read_bytes(),
    'lock.json': json.dumps(json.loads((root / 'dependencies.json').read_text('utf8'))).encode()
}
with ZipFile(archive) as source, ZipFile(updated, 'w', ZIP_DEFLATED) as target:
    # Include pinned tools in searches while preserving permission filters.
    path='pro/discovery/transform.py'
    raw=source.read(path)
    raw=raw.replace(b'visible = await transform._get_visible_tools(ctx)',b'visible = await transform.get_tool_catalog(ctx)')
    raw=raw.replace(b'[a-z0-9]+', '[a-z0-9а-яё]+'.encode())
    raw=raw.replace(b'[A-Za-z0-9]+', '[A-Za-z0-9А-Яа-яЁё]+'.encode())
    raw=raw.replace(b'in English or as an AutoCAD command',b'in English, Russian or as an AutoCAD command')
    assert b'visible = await transform.get_tool_catalog(ctx)' in raw
    replacements[path]=raw
    for name in set(replacements)-set(source.namelist()):target.writestr(name,replacements[name])
    for name in source.namelist():
        target.writestr(name, replacements[name] if name in replacements else source.read(name))
updated.replace(archive)

