import subprocess,time
from playwright.sync_api import sync_playwright
s=subprocess.Popen(['python3','-m','http.server','8123','-d','page'],stderr=subprocess.DEVNULL);time.sleep(1)
with sync_playwright() as p:
    b=p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--no-sandbox'])
    for n,w,h,dk in(('d',1440,900,0),('m',390,844,1),('c',720,900,0)):
        q=b.new_page(viewport=dict(width=w,height=h),color_scheme='dark' if dk else 'light');er=[];q.on('pageerror',lambda e:er.append(str(e)));q.goto('http://localhost:8123/',wait_until='load');q.wait_for_selector('#roads button');q.wait_for_timeout(1200)
        q.screenshot(path=f'shot_{n}1.png',full_page=n!='d')
        if n=='d':
            q.evaluate("[...document.querySelectorAll('#roads button')].find(b=>b.textContent.includes('County Road 459')).click()");q.evaluate("document.querySelector('polygon[data-i=\"156\"]').dispatchEvent(new MouseEvent('click',{bubbles:true}))");q.wait_for_timeout(700);q.screenshot(path='shot_d2.png');print(q.inner_text('#detail'))
            q.click('#to-gone');q.reload();q.wait_for_selector('#roads button');print('kept |',q.inner_text('#brief'))
            q.click('#s1');q.wait_for_timeout(900);q.screenshot(path='shot_d3.png');print(q.inner_text('#brief'),'|',q.inner_text('#acc'))
        print(n,'overflow',q.evaluate('document.documentElement.scrollWidth-innerWidth'),er)
    b.close()
s.kill()
