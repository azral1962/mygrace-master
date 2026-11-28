import json,threading
from http.server import HTTPServer
from playwright.sync_api import sync_playwright
import app

def run():
 app.state=None; srv=HTTPServer(('127.0.0.1',0),app.Handler);th=threading.Thread(target=srv.serve_forever,daemon=True);th.start();url=f'http://127.0.0.1:{srv.server_port}'
 results=[]
 try:
  with sync_playwright() as p:
   b=p.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'])
   for width in (320,768,1280):
    page=b.new_page(viewport={'width':width,'height':900});page.goto(url);page.keyboard.press('Tab');assert page.locator(':focus').inner_text()=='Langsung ke isi';page.get_by_role('button',name='Mulai sesi sintetis').click();page.get_by_label('Pengalaman fiktif').fill('Saya belajar musik.');page.get_by_role('button',name='Tambah catatan').click();page.get_by_role('button',name='Buat draf kisah').click();assert page.locator('select[name=decision]').input_value()=='deferred';page.locator('select[name=decision]').select_option('accepted');page.get_by_role('button',name='Simpan keputusan').click();page.get_by_role('button',name='Setujui versi privat').click();assert 'Versi privat disetujui' in page.locator('body').inner_text();
    audit=page.evaluate('''()=>({overflow:document.documentElement.scrollWidth>innerWidth, unlabeled:[...document.querySelectorAll('input:not([type=hidden]),select,textarea')].filter(e=>!e.labels?.length).length,minButton:Math.min(...[...document.querySelectorAll('button')].map(e=>e.getBoundingClientRect().height))})''');assert not audit['overflow'];assert audit['minButton']>=48
    # decision selector is explicitly named in updated form
    assert audit['unlabeled']==0,audit
    if width==320:page.screenshot(path='mobile_preview.png',full_page=True)
    page.get_by_role('button',name='Hapus sesi dari memori / mulai ulang').click();results.append(dict(width=width,**audit,workflow='passed'));page.close()
   b.close()
 finally:srv.shutdown();srv.server_close();th.join()
 return results
if __name__=='__main__': print(json.dumps(run(),indent=2))
