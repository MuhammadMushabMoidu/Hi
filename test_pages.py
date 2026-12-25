"""Exercise Pages against a loopback service. The portal itself is never called."""
import os
import threading
import unittest
from urllib.parse import urlencode
from unittest.mock import patch
from playwright.sync_api import sync_playwright
import app


class Bridge(unittest.TestCase):
    def test_private_pairing(self):
        with app.ThreadingHTTPServer(("127.0.0.1",0),app.Handler) as server:
            origin="http://127.0.0.1:"+str(server.server_port)
            thread=threading.Thread(target=server.serve_forever,daemon=True)
            thread.start()
            self.addCleanup(server.shutdown)
            with patch.multiple(app,origin=origin,key="x"*40,pages_enabled=True,create=True),patch.object(app,"run",return_value=True) as run,sync_playwright() as pw:
                browser=pw.chromium.launch(executable_path=os.environ["TEST_CHROME"]) if os.getenv("TEST_CHROME") else app.launch_browser(pw)
                page=browser.new_page()
                page.context.grant_permissions(["local-network-access"],origin=app.PAGES)
                page.set_default_timeout(5000)
                page.route(app.PAGES+"/**",lambda r:r.fulfill(content_type="text/html",body=app.HOME))
                url=app.PAGES+"/Hi/"
                for key,expected in [("", "NOT"),("y"*40,"NOT"),("x"*40,"OK")]:
                    fragment="#"+urlencode({"server":origin,"key":key}) if key else ""
                    page.goto(url+fragment)
                    page.wait_for_url(url)
                    page.get_by_role("button",name="Hi").click()
                    page.get_by_role("button",name=expected).wait_for()
                self.assertEqual(run.call_count,1)
                page.reload()
                page.get_by_role("button",name="Hi").click()
                page.get_by_role("button",name="OK").wait_for()
                self.assertEqual(run.call_count,2)
                for suffix in ['?status=1','?status=1&via=message']:
                    page.goto(url+suffix)
                    page.get_by_role('button',name='Hi').click()
                    page.get_by_role('button',name='NOT').wait_for()
                    page.get_by_text('No Safari connection.',exact=False).wait_for()
                self.assertEqual(run.call_count,2)
                page.route(app.SITE+'/**',lambda r:r.fulfill(content_type='text/html',body='<h1>Today</h1>'))
                page.goto(url+'?remote=1')
                page.get_by_role('button',name='Hi').click()
                page.wait_for_url(app.TARGET)
                self.assertEqual(run.call_count,2)
                browser.close()
