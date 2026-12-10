"""Disposable Edge profile, owned routed assets only; no user or streaming account."""
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parent.parent
checks=[]
def require(name,value):
    checks.append({'name':name,'passed':bool(value)})
    assert value,name

with sync_playwright() as p:
    browser=p.chromium.launch(channel='msedge',headless=True,args=['--disable-gpu','--no-first-run','--autoplay-policy=no-user-gesture-required'])
    context=browser.new_context(service_workers='block')
    requests=[]
    def route(r):
        url=r.request.url
        requests.append(url)
        if url=='http://ty-watch-owned.test/':
            r.fulfill(body='<video id="PRIVATE_SENTINEL" muted autoplay loop src="/Test-SDR.mp4"></video>',content_type='text/html')
        elif url=='http://ty-watch-owned.test/Test-SDR.mp4':
            r.fulfill(path=str(ROOT/'package/Test-SDR.mp4'),content_type='video/mp4')
        else:r.abort()
    context.route('**/*',route)
    page=context.new_page()
    page.goto('http://ty-watch-owned.test/')
    page.wait_for_function('document.querySelector("video").currentTime>0.15')
    script=(ROOT/'package/PlaybackWatch.js').read_text()
    page.evaluate(script)
    first=page.evaluate('__tyPlaybackWatch.start({durationMs:4000})')
    require('Observer starts on a playing owned SDR file',first['ok'] and first['running'] and len(first['videos'])==1)
    page.wait_for_timeout(1100)
    second=page.evaluate('__tyPlaybackWatch.sample()')
    require('Real video timeline advances during passive watch',second['videos'][0]['time']>first['videos'][0]['time'])
    require('Decoded frame count advances during passive watch',second['videos'][0]['frames']>first['videos'][0]['frames'])
    require('Observation keeps video playing',second['videos'][0]['paused'] is False)
    page.evaluate('document.querySelector("video").dispatchEvent(new Event("waitingforkey"))')
    observed=page.evaluate('__tyPlaybackWatch.sample()')
    require('Synthetic key-wait event is recorded',any(x['type']=='waitingforkey' for x in observed['events']))
    stopped=page.evaluate('__tyPlaybackWatch.stop("manual")')
    require('Manual stop completes',not stopped['running'] and stopped['reason']=='manual')
    page.evaluate('document.querySelector("video").dispatchEvent(new Event("stalled"))')
    require('Stopped watch retains snapshot without new events',page.evaluate('__tyPlaybackWatch.sample()')==stopped)
    require('No DOM ID or source URL in reports','PRIVATE_SENTINEL' not in json.dumps(observed) and 'Test-SDR' not in json.dumps(observed))
    page.evaluate('__tyPlaybackWatch.start({durationMs:1000})')
    page.wait_for_timeout(1250)
    expired=page.evaluate('__tyPlaybackWatch.report()')
    require('Watch expires without host polling',not expired['running'] and expired['reason']=='timeout')
    page.evaluate('__tyPlaybackWatch.start({durationMs:10000})')
    page.evaluate('location.hash="different"')
    page.wait_for_timeout(50)
    changed=page.evaluate('__tyPlaybackWatch.report()')
    require('Same-document navigation stops the watch',not changed['running'] and changed['reason']=='navigation')
    require('All page requests used owned local fixtures',all(x.startswith('http://ty-watch-owned.test/') for x in requests))
    context.close();browser.close()
report={'passed':True,'checks':checks,'scope':'Isolated Edge DOM and actual owned SDR decode with software rendering; synthetic key-wait event, not protected playback or HDR.'}
out=ROOT/'evidence/release-2.23/playback-watch-browser.json';out.parent.mkdir(parents=True,exist_ok=True)
out.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
print(json.dumps(report,indent=2))
