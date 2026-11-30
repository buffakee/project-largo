"""GDM mode parity without desktop settings writes or privileged operations."""
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import gdm_admin
import gdm_client
from integrations import VANILLA


class GDMMode(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.home = Path(self.temporary.name)
        self.context = SimpleNamespace(home=self.home)
        self.definition = self.home / '.config/noctalia/palettes/oma Fixture.json'
        self.definition.parent.mkdir(parents=True)
        self.definition.write_text('{}')
        self.tokens = dict.fromkeys(gdm_admin.KEYS, '#202030')
        self.tokens.update(surface='#f4c4c1', on_surface='#292132')
        self.light = self.home / 'light wallpaper.png'
        self.dark = self.home / 'dark wallpaper.png'
        Image.new('RGB', (2, 2), (100, 150, 200)).save(self.light)
        Image.new('RGB', (2, 2), (200, 100, 50)).save(self.dark)
        self.settings = Mock()
        self.uris = {'picture-uri': self.light.as_uri(), 'picture-uri-dark': self.dark.as_uri()}
        self.settings.get_string.side_effect = self.uris.get
        repository = SimpleNamespace(Gio=SimpleNamespace(Settings=SimpleNamespace(new=lambda schema: self.settings)))
        self.gi = patch.dict(sys.modules, {'gi.repository': repository})
        self.gi.start()
        self.addCleanup(self.gi.stop)

    def request(self):
        return gdm_client.request(self.context, 'oma Fixture', {'tokens': self.tokens})

    def test_light_uri_and_surface_wash(self):
        self.definition.write_text('{"_mode":"light"}')
        data, image = self.request()
        self.assertTrue(data['light'])
        self.assertEqual(data['tokens'], self.tokens)
        self.assertEqual(data['wallpaper'], hashlib.sha256(image).hexdigest())
        with Image.open(io.BytesIO(image)) as result:
            self.assertEqual(result.getpixel((0, 0)), (215, 186, 194))
        self.settings.get_string.assert_called_once_with('picture-uri')
        gdm_admin.validate(data)

    def test_default_and_explicit_dark_keep_dimming(self):
        for definition in ({}, {'_mode': 'dark'}):
            self.definition.write_text(json.dumps(definition))
            data, image = self.request()
            self.assertFalse(data['light'])
            with Image.open(io.BytesIO(image)) as result:
                self.assertEqual(result.getpixel((0, 0)), (90, 45, 22))

    def test_dark_uri_falls_back_to_light_uri(self):
        self.uris['picture-uri-dark'] = ''
        _, image = self.request()
        with Image.open(io.BytesIO(image)) as result:
            self.assertEqual(result.getpixel((0, 0)), (45, 67, 90))

    def test_light_does_not_fall_back_to_dark_or_remote_uri(self):
        self.definition.write_text('{"_mode":"light"}')
        for uri in ('', 'https://example.invalid/image.png', 'file://remote/image.png'):
            self.uris['picture-uri'] = uri
            data, image = self.request()
            self.assertIsNone(image)
            self.assertNotIn('wallpaper', data)

    def test_invalid_modes_rejected_before_settings_access(self):
        for mode in ('auto', '', None, True, [], {}):
            self.definition.write_text(json.dumps({'_mode': mode}))
            with self.assertRaises(ValueError):
                self.request()
        self.settings.get_string.assert_not_called()

    def test_cached_tokens_still_carry_definition_mode(self):
        self.definition.write_text('{"_mode":"light"}')
        path = self.home / '.local/state/project-largo/rendered/tokens.json'
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps(self.tokens))
        data, _ = gdm_client.request(self.context, 'oma Fixture', {})
        self.assertTrue(data['light'])
        self.assertEqual(data['tokens'], self.tokens)

    def test_vanilla_needs_neither_tokens_nor_wallpaper(self):
        for index, palette in enumerate(VANILLA):
            data, image = gdm_client.request(self.context, palette, {})
            self.assertEqual(data['light'], index == 0)
            self.assertTrue(data['vanilla'])
            self.assertNotIn('tokens', data)
            self.assertIsNone(image)
        self.settings.get_string.assert_not_called()

    def render(self, request, version='50.6'):
        def command(*args):
            if args[0] == '/usr/bin/gnome-shell':
                return 'GNOME Shell ' + version
            self.assertEqual(args[:3], ('/usr/bin/gresource', 'extract', gdm_admin.RESOURCE))
            return ('/* dark */ .sample { background: #222226; color: #eeeeee; }'
                    if args[-1].endswith('-dark.css') else '/* light stock */')
        with patch.object(gdm_admin, 'command', side_effect=command):
            gdm_admin.render(request, self.home)
        return [(self.home / f'gnome-shell-{variant}.css').read_text() for variant in ('dark', 'light')]

    def test_custom_both_slots_use_semantic_surface_and_ink(self):
        for light in (True, False):
            result = self.render(dict(version=1, vanilla=False, light=light,
                                      palette='oma Fixture', tokens=self.tokens))
            self.assertEqual(result[0], result[1])
            self.assertIn('background: #f4c4c1; color: #292132;', result[0])
            self.assertEqual(json.loads((self.home / 'status.json').read_text())['light'], light)

    def test_vanilla_exact_stock_and_unknown_major_fallback(self):
        for light in (True, False):
            result = self.render(dict(version=1, vanilla=True, light=light, palette='Vanilla'))
            self.assertEqual(result[0], result[1])
            self.assertNotIn('Project Largo', result[0])
            self.assertEqual(result[0], '/* light stock */' if light else
                             '/* dark */ .sample { background: #222226; color: #eeeeee; }')
        result = self.render(dict(version=1, vanilla=False, light=True,
                                  palette='oma Fixture', tokens=self.tokens), version='51.0')
        self.assertIn('/* dark */', result[0])
        self.assertEqual(result[1], '/* light stock */')

    def test_root_validation_rejects_malformed_data(self):
        valid = dict(version=1, vanilla=False, light=True, palette='oma Fixture', tokens=self.tokens)
        for change in ({'light': 'light'}, {'light': 1}, {'tokens': []},
                       {'tokens': {**self.tokens, 'surface': None}},
                       {'tokens': {**self.tokens, 'surface': 'red; color: black'}},
                       {'wallpaper': '../image'}, {'wallpaper': None}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                gdm_admin.validate({**valid, **change})
        with self.assertRaises(ValueError):
            gdm_admin.validate([])


if __name__ == '__main__':
    unittest.main()
