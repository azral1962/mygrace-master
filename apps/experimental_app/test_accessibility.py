"""Structural accessibility checks across all rendered secure_app / app pages."""
from html.parser import HTMLParser
import pathlib
import tempfile
import unittest

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

import app
from secure_app import Handler
from secure_study import VaultStudy
from vault import Vault


class _A11yHTMLParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.lang = None
        self.titles = 0
        self.main_count = 0
        self.skip_links = 0
        self.headings = []
        self.alerts = 0
        self.unlabeled = []
        self._label_depth = 0
        self._label_for_ids = set()
        self._controls = []

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if tag == 'html':
            self.lang = d.get('lang')
        elif tag == 'title':
            self.titles += 1
        elif tag == 'main' and d.get('id') == 'main':
            self.main_count += 1
        elif tag == 'a' and d.get('href') == '#main':
            self.skip_links += 1
        elif tag in ('h1', 'h2', 'h3', 'h4', 'h5', 'h6'):
            self.headings.append(int(tag[1]))
        elif tag == 'label':
            self._label_depth += 1
            if d.get('for'):
                self._label_for_ids.add(d['for'])
        elif tag in ('input', 'select', 'textarea'):
            if tag == 'input' and d.get('type') == 'hidden':
                return
            self._controls.append((tag, d.get('name', ''), d.get('id', ''), self._label_depth > 0))
        if d.get('role') == 'alert':
            self.alerts += 1

    def handle_endtag(self, tag):
        if tag == 'label' and self._label_depth > 0:
            self._label_depth -= 1

    def finalize(self):
        for tag, name, cid, wrapped in self._controls:
            if not wrapped and not (cid and cid in self._label_for_ids):
                self.unlabeled.append((tag, name))


class AccessibilityMarkupTests(unittest.TestCase):
    def _assert_accessible_shell(self, html_doc, *, expect_alert=False):
        parser = _A11yHTMLParser()
        parser.feed(html_doc)
        parser.finalize()
        self.assertEqual(parser.lang, 'id')
        self.assertEqual(parser.titles, 1)
        self.assertEqual(parser.main_count, 1)
        self.assertEqual(parser.skip_links, 1)
        self.assertEqual(parser.headings.count(1), 1)
        for prev, cur in zip(parser.headings, parser.headings[1:]):
            self.assertLessEqual(cur, prev + 1, f'Skipped heading level in {parser.headings}')
        self.assertEqual(parser.unlabeled, [], f'Unlabeled controls: {parser.unlabeled}')
        if expect_alert:
            self.assertGreaterEqual(parser.alerts, 1)

    def test_all_secure_app_states_have_accessible_markup(self):
        with tempfile.TemporaryDirectory() as tmp:
            v = Vault(pathlib.Path(tmp) / 'vault.db', AESGCM.generate_key(bit_length=256))
            try:
                class FakeServer:
                    durable = True
                    backup_dir = pathlib.Path(tmp) / 'backups'
                    session = VaultStudy(v, 'SYN-A11Y', 1, 'H2', 'X')

                h = Handler.__new__(Handler)
                h.server = FakeServer()

                # Login page shell
                login_html = app.shell(
                    'MyGRACE — Akses lokal sintetis',
                    '<h1>MyGRACE — akses lokal sintetis</h1>'
                    + app.form('login', '<label>Kode akses operator <input name="secret" type="password" required></label>' + app.button('Masuk')),
                )
                self._assert_accessible_shell(login_html)

                # Consent-only page
                self._assert_accessible_shell(h.render())
                self._assert_accessible_shell(h.render('Izin belum aktif.'), expect_alert=True)

                # Active session with draft & alert
                h.server.session.consent('participation', True)
                h.server.session.consent('local_ai', True)
                h.server.session.add('Saya belajar melukis.', 'reported_fact')
                h.server.session.generate()
                self._assert_accessible_shell(h.render())
                self._assert_accessible_shell(h.render('Selesaikan review semua klaim.'), expect_alert=True)

                # Withdrawn page
                h.server.session.withdraw()
                self._assert_accessible_shell(h.render())
            finally:
                v.close()


if __name__ == '__main__':
    unittest.main()
