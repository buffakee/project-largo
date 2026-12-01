#!/usr/bin/python3
"""Render all preset samples privately; retain PNG evidence, never apply themes."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--package-root', type=Path, default=ROOT,
                        help='Test this installed/extracted payload instead of the working tree')
    args = parser.parse_args()
    source = args.package_root.resolve()
    sys.path.insert(0, str(source / 'src'))
    import preview
    from PIL import Image
    args.output.mkdir(parents=True, exist_ok=True)
    templates = source / 'assets/noctalia/templates'
    presets = {'Vanilla Gnome': None, 'Vanilla Gnome Dark': None,
               **{p.stem: p for p in sorted((templates.parent / 'palettes').glob('oma *.json'))}}
    results = []
    with tempfile.TemporaryDirectory(prefix='largo-preview-check-') as directory:
        home = Path(directory)
        state = home / 'state'
        state.mkdir()
        sentinel = state / 'gnome.json'
        sentinel.write_text('{"palette":"do not change"}')
        before = sentinel.read_bytes()
        e = SimpleNamespace(STATE=state, HOME=home, ROOT=source / 'src', presets=lambda: presets)
        for index, name in enumerate(presets):
            data = preview.draft(e, name)
            target = args.output / str(index)
            result = preview.Job(data, templates, target).run()
            if set(result) != {'gtk', 'qt'}:
                raise RuntimeError(name + ': ' + json.dumps(result))
            expected = data['definition']['dark']['mSurface'] if data['definition'] else None
            for toolkit in ('gtk', 'qt'):
                image = Image.open(target / result[toolkit]).convert('RGB')
                counts = Counter(image.getdata())
                if len(counts) < 30:
                    raise RuntimeError('Empty native sample: ' + name + '/' + toolkit)
                if expected:
                    rgb = tuple(bytes.fromhex(expected[1:]))
                    if counts[rgb] < image.width * image.height * .15:
                        raise RuntimeError('Native surface differs from palette: ' + name + '/' + toolkit)
            results.append(dict(preset=name, result=result))
            assert sentinel.read_bytes() == before
            print('PASS:', name, 'GTK4 + Qt6')
        # A draft edited in memory and rendered at 2x must work without registration.
        data = preview.draft(e, 'oma Largo')
        data['definition']['dark']['mSurface'] = '#193344'
        data['scale'] = 2
        target = args.output / 'unsaved-2x'
        result = preview.Job(data, templates, target).run()
        assert set(result) == {'gtk', 'qt'}, result
        assert Image.open(target / 'qt.png').size == (1040, 740)
        assert Image.open(target / 'gtk.png').width >= 1040
        assert sentinel.read_bytes() == before
        # An in-flight job must stop all workers, rather than complete a stale result.
        job = preview.Job(data, templates, home / 'cancelled')
        import threading
        import time
        outcome = []
        thread = threading.Thread(target=lambda: outcome.append(job.run()))
        thread.start()
        for _ in range(100):
            if job.process is not None:
                break
            time.sleep(.01)
        job.cancel()
        thread.join(5)
        assert not thread.is_alive() and outcome == [None]
        assert sentinel.read_bytes() == before
    (args.output / 'results.json').write_text(json.dumps(dict(presets=results, unsaved_scale2=True,
          cancellation=True, state_sha256=hashlib.sha256(before).hexdigest()), indent=2) + '\n')
    print('PASS: all presets, unsaved 2x draft, cancellation and isolated state')


if __name__ == '__main__':
    main()
