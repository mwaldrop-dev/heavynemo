import subprocess,time
from playwright.sync_api import sync_playwright
s=subprocess.Popen(['python3','-m','http.server','8124','-d','page'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL);time.sleep(1)
with sync_playwright() as p:
    b=p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--no-sandbox'])
    for n,w,h,dk in(('d',1280,900,0),('m',390,844,1),('c',720,900,0)):
        q=b.new_page(viewport=dict(width=w,height=h),color_scheme='dark' if dk else 'light');er=[];q.on('pageerror',lambda e:er.append(str(e)));q.on('requestfailed',lambda e:er.append(e.url));q.goto('http://localhost:8124/');q.wait_for_selector('#roads button');q.click('#how-btn');q.wait_for_timeout(700)
        q.screenshot(path=f'how_{n}.png',full_page=True);o=q.evaluate('document.documentElement.scrollWidth-innerWidth')
        q.click('#s1');q.wait_for_timeout(400);print(n,'overflow',o,er,'| back:',q.is_visible('main'),q.is_visible('#how'),q.get_attribute('#svg','viewBox'))
    b.close()
s.kill()
