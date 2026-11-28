import json
from playwright.sync_api import sync_playwright
import app
from study import Study
app.state=Study('SYN-001',1,'H2','X');app.state.add('Saya belajar musik.', 'reported_fact','2020-01-01');app.state.generate()
results=[]
with sync_playwright() as p:
 b=p.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'])
 for width in (320,768,1280):
  page=b.new_page(viewport={'width':width,'height':900});page.set_content(app.page());page.keyboard.press('Tab');audit=page.evaluate('''()=>({overflow:document.documentElement.scrollWidth>innerWidth,unlabeled:[...document.querySelectorAll('input:not([type=hidden]),select,textarea')].filter(e=>!e.labels?.length).length,minButton:Math.min(...[...document.querySelectorAll('button')].map(e=>e.getBoundingClientRect().height)),firstFocus:document.activeElement.textContent.trim()})''');results.append(dict(width=width,**audit));assert not audit['overflow'] and audit['unlabeled']==0 and audit['minButton']>=48 and audit['firstFocus']=='Langsung ke isi',audit
  if width==320:page.screenshot(path='mobile_preview.png',full_page=True)
  page.close()
 b.close()
print(json.dumps(results,indent=2))
