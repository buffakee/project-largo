"""ASAR adaptation derived from the inspected local 1.19.4 build.py.

No application execution, downloads or package modifications. Only explicit
`stage` creates a NEW output directory; verification is read-only.
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import shutil
import struct

ROOT = Path(__file__).resolve().parent
SOURCE_HASHES = {
    'resources/app.asar': '509f014589de510a6262ac1fa0615e81fcdf877b824ec446be446f6210090650',
    'ai.opencode.desktop': '008c5cf72df686019c818d2cb0570df8137b49aa5dae64dcf017ea2656c5b7ac',
}
HOOK_HASHES = {
    'main-hook.js': 'f9f2d51009d83299ef5b7a14753e0959d2b50b45760eeb55e9ca1c9467425d98',
    'preload-hook.js': '306bf4c9e80c9a1f5d3d82102aa6a2fd05ba57ecdd6c05d67205269499d048ec',
    'renderer-hook.js': '642e5fd19db49d6d50409d178de5375a547cac329c424b1a9f9c683f533806e2',
}


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


class Archive:
    def __init__(self, raw):
        require(len(raw) >= 16, 'Truncated ASAR')
        size, header, payload, length = struct.unpack('<4I', raw[:16])
        self.base = 8 + header
        require(size == 4 and payload + 4 == header and 0 < length <= payload - 4
                and self.base <= len(raw), 'Invalid ASAR header')
        self.raw = raw
        self.tree = json.loads(raw[16:16 + length])
        # Validate every packed range before any reconstruction.
        for name, info in self.entries():
            if 'offset' in info:
                start, count = int(info['offset']), info['size']
                require(isinstance(count, int) and start >= 0 and count >= 0
                        and self.base + start + count <= len(raw), 'Invalid ASAR entry: ' + name)

    def entries(self, tree=None, prefix=''):
        for name, info in (self.tree if tree is None else tree)['files'].items():
            require(name not in ('', '.', '..') and '/' not in name and '\\' not in name,
                    'Invalid ASAR name')
            if 'files' in info:
                yield from self.entries(info, prefix + name + '/')
            else:
                yield prefix + name, info

    def get(self, path):
        info = dict(self.entries())[path]
        start = self.base + int(info['offset'])
        return self.raw[start:start + info['size']]

    def encode(self, replacements):
        # Original algorithm, with a copy so repeated checks are deterministic.
        tree, blobs, offset = copy.deepcopy(self.tree), [], 0
        require(set(replacements) <= dict(self.entries()).keys(), 'Unknown replacement')
        for name, info in self.entries(tree):
            if 'offset' not in info:
                continue
            data = replacements.get(name, self.get(name))
            info.update(offset=str(offset), size=len(data))
            if name in replacements and 'integrity' in info:
                block = info['integrity']['blockSize']
                require(isinstance(block, int) and block > 0, 'Invalid integrity block size')
                info['integrity'] = dict(algorithm='SHA256', hash=hashlib.sha256(data).hexdigest(),
                    blockSize=block, blocks=[hashlib.sha256(data[i:i + block]).hexdigest()
                                            for i in range(0, len(data), block)])
            blobs.append(data)
            offset += len(data)
        header = json.dumps(tree, separators=(',', ':'), ensure_ascii=False).encode()
        payload = struct.pack('<I', len(header)) + header
        payload += b'\0' * (-len(payload) % 4)
        packed = struct.pack('<I', len(payload)) + payload
        return struct.pack('<II', 4, len(packed)) + packed + b''.join(blobs)


def verify_source(source):
    for relative, expected in SOURCE_HASHES.items():
        require(digest(source / relative) == expected, 'Unreviewed OpenCode payload: ' + relative)
    for name, expected in HOOK_HASHES.items():
        require(digest(ROOT / name) == expected, 'Changed hook: ' + name)


def adapted(source):
    verify_source(source)
    archive = Archive((source / 'resources/app.asar').read_bytes())
    require(json.loads(archive.get('package.json'))['version'] == '1.19.4', 'Unreviewed version')
    assets = [name for name, _ in archive.entries()
              if name.startswith('out/renderer/assets/main-') and name.endswith('.js')]
    require(len(assets) == 1, 'Ambiguous renderer')
    mapping = {'out/main/index.js': 'main-hook.js', 'out/preload/index.js': 'preload-hook.js',
               assets[0]: 'renderer-hook.js'}
    replacements = {}
    for name, hook in mapping.items():
        original = archive.get(name)
        require(b'project-largo-desktop' not in original, 'Already adapted')
        replacements[name] = original + b'\n' + (ROOT / hook).read_bytes()
    require(all(token in archive.get(assets[0]) for token in
                (b'function resolveThemeVariant(', b'function resolveThemeVariantV2(')),
            'Native token generators unavailable')
    encoded = archive.encode(replacements)
    verify = Archive(encoded)
    for name, info in archive.entries():
        if 'offset' in info:
            require(verify.get(name) == replacements.get(name, archive.get(name)), 'ASAR round-trip failed')
    return encoded


def verify_runtime(source, runtime):
    expected = adapted(source)
    require((runtime / 'resources/app.asar').read_bytes() == expected, 'Runtime ASAR mismatch')
    require(digest(runtime / 'ai.opencode.desktop') == SOURCE_HASHES['ai.opencode.desktop'],
            'Runtime executable mismatch')
    # The original recipe links support files, so package upgrades must invalidate this check.
    for item in source.iterdir():
        children = [p for p in item.iterdir() if p.name != 'app.asar'] if item.name == 'resources' else [item]
        for child in children:
            if child.name == 'ai.opencode.desktop':
                continue
            target = runtime / child.relative_to(source)
            require(target.is_symlink() and target.resolve() == child.resolve(),
                    'Runtime support link mismatch: ' + str(target))


def stage(source, output):
    source = source.resolve()
    encoded = adapted(source)
    require(not output.exists() and not output.is_symlink(), 'Output must be new')
    require(source not in output.resolve().parents, 'Output must be outside the source installation')
    output.mkdir()  # Parent must already exist; never merge or overwrite.
    for path in source.iterdir():
        if path.name == 'resources':
            (output / 'resources').mkdir()
            for child in path.iterdir():
                if child.name != 'app.asar':
                    (output / 'resources' / child.name).symlink_to(child)
        elif path.name == 'ai.opencode.desktop':
            shutil.copy2(path, output / path.name)
        else:
            (output / path.name).symlink_to(path)
    (output / 'resources/app.asar').write_bytes(encoded)
    verify_runtime(source, output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('stage', 'verify'))
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--runtime', type=Path, required=True)
    args = parser.parse_args()
    try:
        (stage if args.action == 'stage' else verify_runtime)(args.source, args.runtime)
    except (OSError, ValueError, KeyError, TypeError, struct.error) as error:
        parser.exit(2, str(error) + '\n')
    print('Payload verified; launcher selection and live palette behavior still require validation.')


if __name__ == '__main__':
    main()
