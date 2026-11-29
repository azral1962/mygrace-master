"""Automated WCAG 2.1 AA & older-adult ergonomics pre-assessment for secure_app.py.

Exercises login, consent-only, active draft review (with quarantined and editable
claims), and error-alert states across 320px, 390px, and 1280px viewports in
headless Chrome. Automated checks verify structural, contrast, touch-target,
and keyboard prerequisites; live usability and screen-reader testing with older
adults (60+) remains required before human study recruitment.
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

AUDIT_JS = r'''() => {
  function parseColor(str) {
    const m = str.match(/rgba?\((\d+),\s*(\d+),\s*(\d+)/);
    return m ? [Number(m[1]), Number(m[2]), Number(m[3])] : null;
  }
  function lum([r, g, b]) {
    const a = [r, g, b].map(v => {
      v /= 255;
      return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4);
    });
    return 0.2126 * a[0] + 0.7152 * a[1] + 0.0722 * a[2];
  }
  function contrast(fg, bg) {
    const l1 = lum(fg), l2 = lum(bg);
    return (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
  }
  function effectiveBg(el) {
    let cur = el;
    while (cur && cur !== document.documentElement) {
      const bg = getComputedStyle(cur).backgroundColor;
      if (bg && bg !== 'rgba(0, 0, 0, 0)' && bg !== 'transparent') {
        const parsed = parseColor(bg);
        if (parsed) return parsed;
      }
      cur = cur.parentElement;
    }
    return [255, 255, 255];
  }

  const bodyStyle = getComputedStyle(document.body);
  const bodyFontPx = parseFloat(bodyStyle.fontSize);
  const bodyLineHeight = parseFloat(bodyStyle.lineHeight) / bodyFontPx;
  const controls = [...document.querySelectorAll('input:not([type=hidden]), select, textarea')];
  const unlabeled = controls.filter(e => !e.labels || e.labels.length === 0).length;
  const buttons = [...document.querySelectorAll('button')];
  const minButtonHeight = buttons.length ? Math.min(...buttons.map(b => b.getBoundingClientRect().height)) : 0;
  const minControlHeight = controls.length ? Math.min(...controls.map(c => c.getBoundingClientRect().height)) : 48;
  const headings = [...document.querySelectorAll('h1, h2, h3, h4, h5, h6')].map(h => Number(h.tagName[1]));
  let skippedHeading = false;
  for (let i = 1; i < headings.length; i++) {
    if (headings[i] > headings[i - 1] + 1) skippedHeading = true;
  }

  const contrastSamples = [];
  for (const sel of ['body', 'h1', 'button', '.notice', '.alert']) {
    const el = document.querySelector(sel);
    if (!el) continue;
    const fg = parseColor(getComputedStyle(el).color);
    const bg = effectiveBg(el);
    if (fg && bg) {
      contrastSamples.push({ selector: sel, ratio: Number(contrast(fg, bg).toFixed(2)) });
    }
  }
  const minContrast = contrastSamples.length ? Math.min(...contrastSamples.map(s => s.ratio)) : 0;

  return {
    lang: document.documentElement.lang,
    title: document.title,
    hasMainLandmark: document.querySelectorAll('main#main').length === 1,
    hasSkipLink: Boolean(document.querySelector('a.skip[href="#main"]')),
    h1Count: document.querySelectorAll('h1').length,
    skippedHeading,
    overflow: document.documentElement.scrollWidth > window.innerWidth,
    bodyFontPx: Number(bodyFontPx.toFixed(1)),
    bodyLineHeight: Number(bodyLineHeight.toFixed(2)),
    unlabeledControls: unlabeled,
    minButtonHeight: Number(minButtonHeight.toFixed(1)),
    minControlHeight: Number(minControlHeight.toFixed(1)),
    contrastSamples,
    minContrast,
    alertCount: document.querySelectorAll('[role="alert"]').length,
  };
}'''


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--channel', choices=['chrome', 'msedge'], default='chrome')
    args = parser.parse_args()
    args.out = args.out.resolve()
    args.out.mkdir(parents=True, exist_ok=False)

    report = {
        'synthetic_only': True,
        'scope': 'automated structural/contrast/keyboard pre-assessment; does not replace live 60+ user & screen-reader testing',
        'states': {},
        'status': 'failed',
    }
    with tempfile.TemporaryDirectory(prefix='mygrace-a11y-') as tmp:
        base = Path(tmp)
        work = base / 'experimental_app'
        shutil.copytree(ROOT / 'apps/experimental_app', work)
        env = {**os.environ, 'PYTHONUTF8': '1', 'MYGRACE_MODEL': '',
               'TMP': str(base), 'TEMP': str(base), 'TMPDIR': str(base)}
        with (base / 'server.log').open('w+', encoding='utf-8') as log:
            server = subprocess.Popen(
                [sys.executable, 'secure_app.py', '--participant', 'SYN-A11Y',
                 '--condition', 'H2', '--port', '0'],
                cwd=work, env=env, stdout=log, stderr=log,
            )
            try:
                deadline = time.monotonic() + 15
                while True:
                    if server.poll() is not None:
                        raise RuntimeError('Server exited early during accessibility audit')
                    log.seek(0)
                    match = re.search(r'Synthetic-only: (http://127\.0\.0\.1:\d+)\s+Operator access code: (\S+)', log.read())
                    if match:
                        break
                    if time.monotonic() > deadline:
                        raise TimeoutError('Server readiness timeout')
                    time.sleep(0.1)
                url, secret = match.groups()
                with sync_playwright() as pw:
                    browser = pw.chromium.launch(channel=args.channel, headless=True)
                    try:
                        page = browser.new_page(viewport={'width': 1280, 'height': 900})
                        page.set_default_timeout(10000)

                        def form(action):
                            return page.locator('form').filter(has=page.locator(f'input[name="action"][value="{action}"]'))

                        def audit_state(name, expect_alert=False):
                            state_res = {}
                            for width in (320, 390, 1280):
                                page.set_viewport_size({'width': width, 'height': 900})
                                data = page.evaluate(AUDIT_JS)
                                # Reset sequential focus to top of body, then verify first Tab hits skip link
                                page.evaluate('document.body.setAttribute("tabindex", "-1"); document.body.focus();')
                                page.keyboard.press('Tab')
                                first_focus = page.evaluate('document.activeElement ? document.activeElement.textContent.trim() : ""')
                                page.evaluate('document.body.removeAttribute("tabindex");')
                                data['firstTabFocus'] = first_focus
                                state_res[str(width)] = data

                                assert data['lang'] == 'id', f'{name}@{width}: missing lang=id'
                                assert data['title'], f'{name}@{width}: missing title'
                                assert data['hasMainLandmark'], f'{name}@{width}: missing main landmark'
                                assert data['hasSkipLink'], f'{name}@{width}: missing skip link'
                                assert data['h1Count'] == 1, f'{name}@{width}: expected 1 h1, got {data["h1Count"]}'
                                assert not data['skippedHeading'], f'{name}@{width}: skipped heading level'
                                assert not data['overflow'], f'{name}@{width}: horizontal overflow'
                                assert data['bodyFontPx'] >= 18.0, f'{name}@{width}: font too small ({data["bodyFontPx"]})'
                                assert data['bodyLineHeight'] >= 1.5, f'{name}@{width}: line-height too tight'
                                assert data['unlabeledControls'] == 0, f'{name}@{width}: {data["unlabeledControls"]} unlabeled controls'
                                assert data['minButtonHeight'] >= 48.0, f'{name}@{width}: button < 48px ({data["minButtonHeight"]})'
                                assert data['minControlHeight'] >= 48.0, f'{name}@{width}: control < 48px ({data["minControlHeight"]})'
                                assert data['minContrast'] >= 4.5, f'{name}@{width}: contrast < 4.5 ({data["contrastSamples"]})'
                                assert first_focus == 'Langsung ke isi', f'{name}@{width}: first tab was {first_focus!r}'
                                if expect_alert:
                                    assert data['alertCount'] >= 1, f'{name}@{width}: expected role=alert'
                            report['states'][name] = state_res
                            print(f'PASS a11y {name} (320/390/1280px)', flush=True)

                        # 1. Login page
                        page.goto(url)
                        audit_state('login')

                        # 2. Consent-only page
                        form('login').get_by_label('Kode akses operator').fill(secret)
                        form('login').get_by_role('button').click()
                        audit_state('consent_only')

                        # 3. Grant consents, add event, generate draft
                        for purpose in ('participation', 'local_ai', 'research_metrics'):
                            c = form('consent').filter(has=page.locator(f'input[name="purpose"][value="{purpose}"]'))
                            c.locator('select[name="allowed"]').select_option('yes')
                            c.get_by_role('button').click()
                        form('add').locator('textarea[name="text"]').fill('Saya mulai belajar melukis di rumah.')
                        form('add').locator('select[name="kind"]').select_option('reported_fact')
                        form('add').get_by_role('button').click()
                        form('generate').get_by_role('button').click()
                        audit_state('draft_review')

                        # 4. Trigger alert state (approve before review)
                        form('approve').get_by_role('button').click()
                        audit_state('error_alert', expect_alert=True)

                        report['status'] = 'passed'
                    finally:
                        browser.close()
            except Exception as exc:
                report['error'] = str(exc)
                raise
            finally:
                (args.out / 'a11y_results.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
                if server.poll() is None:
                    server.terminate()
                server.wait(timeout=10)


if __name__ == '__main__':
    main()
