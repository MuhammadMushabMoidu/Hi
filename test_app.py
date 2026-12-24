"""Offline fixtures. All portal requests are intercepted."""
import os
import unittest
from playwright.sync_api import sync_playwright
import app


class Portal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch(executable_path=os.environ["TEST_CHROME"]) if os.getenv("TEST_CHROME") else app.launch_browser(cls.pw)

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()

    def setUp(self):
        self.page = self.browser.new_page()
        self.page.set_default_timeout(5000)
        self.logged = True
        self.saved = False
        self.writes = 0
        self.persist = True
        self.page.route("**/*", self.fixture)

    def tearDown(self):
        self.page.context.close()

    def fixture(self, route):
        path = route.request.url
        if path == app.SITE+"/session":
            self.logged = True
            html = "<h1>Hello, Test</h1>"
        elif path == app.TARGET and not self.logged:
            html = '<script>location.replace("/login")</script>'
        elif path == app.SITE+"/login":
            html = '<form action="/session" method="post"><input type=email><input type=password><button>Sign in</button></form>'
        elif path in [app.TARGET,app.SITE+"/save"]:
            if path.endswith("/save"):
                self.writes += 1
                self.saved = self.persist
            html = "<h1>Attendance</h1><section><h2>Today</h2>"
            if self.saved or path.endswith("/save"):
                html += "<p>Came at <strong>9:25 AM</strong> (on time)</p><button>Check out</button>"
            else:
                html += '<form action="/save" method="post"><button>Check in</button></form>'
            html += "</section><h2>Leave</h2><p>Came at 8:01 AM</p>"
        else:
            return route.abort()
        route.fulfill(content_type="text/html",body=html)

    def submit(self):
        return app.submit(self.page,"test@example.invalid","fixture")

    def test_session(self):
        self.assertTrue(self.submit())
        self.assertEqual(self.writes,1)

    def test_expired(self):
        self.logged = False
        self.assertTrue(self.submit())
        self.assertEqual(self.writes,1)

    def test_already_recorded(self):
        self.saved = True
        self.assertTrue(self.submit())
        self.assertEqual(self.writes,0)

    def test_failed_save(self):
        self.persist = False
        self.assertFalse(self.submit())
        self.assertEqual(self.writes,1)

    def test_verify_does_not_click(self):
        self.assertEqual(app.submit(self.page,"test@example.invalid","fixture",read_only=True),"ready")
        self.assertEqual(self.writes,0)

    def test_ui(self):
        for ok in [True,False]:
            self.page.route("https://example.invalid/**",lambda route: route.fulfill(
                content_type="text/html",body=app.HOME) if route.request.method=="GET" else
                route.fulfill(json={"ok":ok}))
            self.page.goto("https://example.invalid/#local")
            self.page.get_by_role("button",name="Hi").click()
            self.page.get_by_role("button",name="OK" if ok else "NOT").wait_for()
            self.page.unroute("https://example.invalid/**")
