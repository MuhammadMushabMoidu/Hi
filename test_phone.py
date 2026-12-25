"""Offline browser flows using simulated extension storage and portal pages."""
from pathlib import Path
import os
import unittest
from playwright.sync_api import sync_playwright
import app

HOME = app.PAGES+'/Hi/'

class Phone(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch(executable_path=os.environ["TEST_CHROME"]) if os.getenv("TEST_CHROME") else app.launch_browser(cls.pw)

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()

    def setUp(self):
        self.data={}
        self.page=self.browser.new_page(viewport={'width':390,'height':844},has_touch=True)
        self.page.set_default_timeout(15000)
        self.page.expose_function('getVal',lambda k,d:self.data.get(k,d))
        self.page.expose_function('setVal',lambda k,v:self.data.update({k:v}))
        script=Path(__file__).with_name('Hi.user.js').read_text()
        self.page.add_init_script('window.GM={getValue:getVal,setValue:setVal};document.addEventListener("DOMContentLoaded",()=>{\n'+script+'\n})')
        self.saved=False
        self.login=False
        self.persist=True
        self.writes=0
        self.page.route("**/*",self.fixture)
        self.page.on('pageerror',lambda e: print('JS error',e))

    def tearDown(self):
        self.page.context.close()

    def fixture(self,route):
        url=route.request.url.split('?')[0].split('#')[0]
        if url==HOME:
            html=app.HOME
        elif url==app.TARGET and self.login:
            html="""<script>location.replace('/login'+location.hash)</script>"""
        elif url==app.SITE+'/login':
            html='<button onclick="location.assign(\'/staff\')">Sign in</button>'
        elif url==app.SITE+'/staff':
            self.login=False
            html='<h1>Hello, Test</h1>'
        elif url in (app.TARGET,app.SITE+'/save'):
            if url.endswith('/save'):
                self.writes+=1
                self.saved=self.persist
                return route.fulfill(content_type='text/html',body='<script>location.replace("/staff/attendance")</script>')
            html='<main><h1>Attendance</h1><section><h2>Today</h2>'
            if self.saved:
                html+='<p>Came at <strong>2:30 PM</strong> (late)</p><button>Check out</button>'
            else:
                html+='<form action="/save" method="post"><button>Check in</button></form>'
            html+='</section><h2>History</h2><p>Came at 9:13 AM</p></main>'
        else:
            return route.abort()
        route.fulfill(content_type='text/html',body=html)

    def tap(self):
        self.page.goto(HOME)
        self.page.get_by_role('button',name='Hi',exact=True).tap()

    def result(self,expected,writes):
        self.page.get_by_role('button',name=expected,exact=True).wait_for()
        self.assertEqual(self.page.url,HOME)
        self.assertEqual(self.writes,writes)

    def test_existing(self):
        self.saved=True
        self.tap()
        self.result("OK",0)

    def test_new(self):
        self.tap()
        self.result("OK",1)

    def test_expired(self):
        self.login=True
        self.tap()
        self.page.wait_for_function("sessionStorage.getItem('hi.ticket.v1') && location.pathname==='/login'")
        self.page.get_by_role("button",name="Sign in").tap()
        self.result("OK",1)

    def test_unconfirmed(self):
        self.persist=False
        self.tap()
        self.result("NOT",1)

    def test_status(self):
        for saved,expected in [(False,'NOT'),(True,'OK')]:
            self.saved=saved
            self.page.goto('about:blank')
            self.page.goto(HOME+'?status=1')
            self.page.get_by_role('button',name='Hi',exact=True).tap()
            self.page.get_by_role('button',name=expected,exact=True).wait_for()
            self.assertEqual(self.page.url,HOME+'?status=1')
            self.assertEqual(self.writes,0)

    def test_direct_visit(self):
        self.page.goto(app.TARGET)
        self.page.get_by_role('button',name="Check in").wait_for()
        self.assertEqual(self.writes,0)
