"""Disposable browser checks against the governed entry point, fictional data only.

Install requirements-browser.txt and an existing Chrome/Edge browser first.
Model inference is optional and explicit; there is no fixture fallback.
"""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--model', default='')
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--channel', choices=['chrome', 'msedge'], default='chrome')
    args = parser.parse_args()
    args.out = args.out.resolve()
    args.out.mkdir(parents=True, exist_ok=False)
    results = dict(synthetic_only=True, actual_model_requested=bool(args.model),
                   model=args.model or None, checks=[])
    with tempfile.TemporaryDirectory(prefix='mygrace-browser-') as tmp:
        base = Path(tmp)
        work = base / 'experimental_app'
        shutil.copytree(ROOT / 'apps/experimental_app', work)
        env = {**os.environ, 'PYTHONUTF8': '1', 'MYGRACE_MODEL': '',
               'TMP': str(base), 'TEMP': str(base), 'TMPDIR': str(base)}
        with (base / 'server.log').open('w+', encoding='utf-8') as log:
            server = subprocess.Popen(
                [sys.executable, 'secure_app.py', '--participant', 'SYN-BROWSER',
                 '--condition', 'H2', '--model', args.model, '--port', '0'],
                cwd=work, env=env, stdout=log, stderr=log,
            )
            try:
                deadline = time.monotonic() + 15
                while True:
                    if server.poll() is not None:
                        raise RuntimeError('Server exited before browser test')
                    log.seek(0)
                    text = log.read()
                    match = re.search(r'Synthetic-only: (http://127\.0\.0\.1:\d+)\s+Operator access code: (\S+)', text)
                    if match:
                        break
                    if time.monotonic() > deadline:
                        raise TimeoutError('Server readiness timeout')
                    time.sleep(0.1)
                url, secret = match.groups()
                with sync_playwright() as playwright:
                    browser = playwright.chromium.launch(channel=args.channel, headless=True)
                    try:
                        page = browser.new_page(viewport={'width': 1280, 'height': 900})
                        results['request_origins'] = []
                        page.on('request', lambda request: results['request_origins'].append(
                            {'method':request.method, 'origin':request.headers.get('origin')}))
                        page.set_default_timeout(10000)
                        def form(action):
                            return page.locator('form').filter(has=page.locator(f'input[name="action"][value="{action}"]'))
                        def click(action):
                            form(action).get_by_role('button').click(timeout=210000)
                        def check(name, condition):
                            if not condition:
                                raise AssertionError(name)
                            results['checks'].append(name)
                            print('PASS '+name, flush=True)
                        def generate():
                            print('Generating through browser...', flush=True)
                            with page.expect_navigation(wait_until='domcontentloaded', timeout=210000):
                                click('generate')
                            check('draft contains reviewable claims', form('review').count() > 0)
                        def row_form(index):
                            return form('review').filter(has=page.locator(f'input[name="i"][value="{index}"]'))
                        def decide(index, decision, text=None):
                            row = row_form(index)
                            if text is not None:
                                row.locator('textarea[name="text"]').fill(text)
                            row.locator('select[name="decision"]').select_option(decision)
                            row.get_by_role('button').click()
                        page.goto(url)
                        check('unauthenticated export denied', page.request.get(url+'/export').status == 403)
                        form('login').get_by_label('Kode akses operator').fill(secret)
                        click('login')
                        for purpose in ('participation', 'local_ai', 'research_metrics'):
                            consent = form('consent').filter(has=page.locator(f'input[name="purpose"][value="{purpose}"]'))
                            consent.locator('select[name="allowed"]').select_option('yes')
                            consent.get_by_role('button').click()
                        check('consent controls grant access to event entry', form('add').count() == 1)
                        events = [('Saya belajar melukis di rumah.', 'reported_fact')]
                        if not args.model:
                            events += [('Bagi saya, melukis adalah waktu untuk berefleksi.', 'personal_meaning'),
                                       ('Saya berencana berlatih lagi.', 'intention')]
                        for text, kind in events:
                            form('add').locator('textarea[name="text"]').fill(text)
                            form('add').locator('select[name="kind"]').select_option(kind)
                            click('add')
                        generate()
                        response = page.request.get(url+'/provenance')
                        check('authorized generation provenance available', response.status == 200)
                        provenance = response.json()
                        check('backend identity matches requested mode', provenance['actual_llm'] == bool(args.model))
                        results['manifest'] = provenance
                        page.screenshot(path=str(args.out/'draft-desktop.png'), full_page=True)
                        page.set_viewport_size({'width': 390, 'height': 844})
                        check('mobile page has no horizontal overflow', page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
                        page.screenshot(path=str(args.out/'draft-mobile.png'), full_page=True)
                        page.set_viewport_size({'width': 1280, 'height': 900})
                        indices = [int(value) for value in form('review').locator('input[name="i"]').evaluate_all('(nodes) => nodes.map(n => n.value)')]
                        valid = [index for index in indices if row_form(index).locator('textarea').count() == 1]
                        results['initial_claim_count'] = len(indices)
                        results['initial_quarantined_count'] = len(indices)-len(valid)
                        check('draft has a claim with valid source references', bool(valid))
                        selected = valid[0]
                        decide(selected, 'deferred')
                        click('approve')
                        check('deferred claim blocks approval', page.get_by_role('alert').count() > 0)
                        for index in indices:
                            row = row_form(index)
                            if row.locator('textarea').count() == 0 or index != selected:
                                decide(index, 'rejected')
                            else:
                                decide(index, 'accepted', 'Saya belajar melukis di rumah.')
                        click('approve')
                        check('private version approved after review', page.get_by_text('Versi privat disetujui.', exact=False).count() == 1)
                        correct = form('correct').filter(has=page.locator('input[name="event_id"][value="E1"]'))
                        correct.locator('textarea[name="text"]').fill('Saya belajar menggambar di rumah.')
                        correct.get_by_role('button').click()
                        check('source correction removes stale draft and approval',
                              form('review').count() == 0 and page.get_by_text('Versi privat disetujui.', exact=False).count() == 0)
                        check('stale provenance unavailable', page.request.get(url+'/provenance').status == 403)
                        generate()
                        accepted = False
                        for index in [int(value) for value in form('review').locator('input[name="i"]').evaluate_all('(nodes) => nodes.map(n => n.value)')]:
                            row = row_form(index)
                            text = row.locator('textarea')
                            # Synthetic operator checks the single corrected source; optional
                            # extra claims are rejected, not assumed semantically supported.
                            if not accepted and text.count():
                                decide(index, 'accepted', 'Saya belajar menggambar di rumah.')
                                accepted = True
                            else:
                                decide(index, 'rejected')
                        click('approve')
                        check('corrected version can be approved', page.get_by_text('Versi privat disetujui.', exact=False).count() == 1)
                        click('finish')
                        check('session can finish without optional survey answers', page.get_by_role('heading', name='Sesi ditutup').count() == 1)
                        export = page.request.get(url+'/export')
                        check('metrics export excludes narrative text', export.status == 200 and 'melukis' not in export.text() and 'menggambar' not in export.text())
                        click('withdraw')
                        check('withdrawal invalidates access', page.request.get(url+'/export').status == 403)
                        results['status'] = 'passed'
                    except Exception:
                        results['page_text_at_failure'] = page.locator('body').inner_text()
                        page.screenshot(path=str(args.out/'failure.png'), full_page=True)
                        raise
                    finally:
                        browser.close()
            except Exception as exc:
                results.update(status='failed', error=str(exc))
                raise
            finally:
                (args.out/'results.json').write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding='utf-8')
                if server.poll() is None:
                    server.terminate()
                server.wait(timeout=10)


if __name__ == '__main__':
    main()
