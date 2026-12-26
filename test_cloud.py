"""No external requests. Use the cloud requirements for this suite."""
import secrets
import unittest
from unittest.mock import patch
import app

try:
    from cloud import create_app
except ModuleNotFoundError as exc:
    if exc.name != 'flask':
        raise
    create_app=None

ORIGIN='https://hi.example.invalid'
HEADERS={'Origin':ORIGIN,'X-Hi':'1'}

@unittest.skipUnless(create_app,'Install requirements-cloud.txt')
class Hosted(unittest.TestCase):
    def setUp(self):
        self.key=secrets.token_urlsafe(32)
        self.service=create_app(ORIGIN,self.key)
        self.client=self.service.test_client()
        self.owner=self.service.test_client()
        p=patch.multiple(app,email='user@example.invalid',password='fixture',create=True)
        p.start()
        self.addCleanup(p.stop)
        stub=patch.object(app,'run',return_value=True)
        self.run=stub.start()
        self.addCleanup(stub.stop)

    def post(self,path,data=None,client=None):
        return (client or self.client).post(path,base_url=ORIGIN,json=data or {},headers=HEADERS)

    def pair(self,live):
        result=self.post('/pair')
        self.assertIn('HttpOnly',result.headers['Set-Cookie'])
        self.assertIn('Secure',result.headers['Set-Cookie'])
        self.assertIn('SameSite=Strict',result.headers['Set-Cookie'])
        body=dict(code=result.json['code'],owner=self.key,allow=live)
        self.assertEqual(self.post('/claim').status_code,202)
        self.assertEqual(self.post('/approve',body,self.owner).status_code,200)
        self.assertEqual(self.post('/approve',body,self.owner).status_code,409)
        self.assertEqual(self.post('/claim',client=self.owner).status_code,401)
        self.assertEqual(self.post('/claim').status_code,200)
        self.assertEqual(self.post('/claim').status_code,401)
        self.run.assert_not_called()

    def test_no_credentials(self):
        self.assertEqual(self.post('/go').status_code,401)
        self.assertEqual(self.post('/status').status_code,401)
        self.assertEqual(self.post('/approve',{'owner':'wrong'},self.owner).status_code,403)
        self.assertEqual(self.client.get('/go',base_url=ORIGIN).status_code,405)
        self.assertIn(b'data-service="hi"',self.client.get('/',base_url=ORIGIN).data)
        self.run.assert_not_called()

    def test_read_only(self):
        self.pair(False)
        self.assertTrue(self.post('/go').json['ok'])
        self.run.assert_called_once_with(read_only=True)

    def test_live_and_status(self):
        self.pair(True)
        self.assertEqual(self.post('/status').status_code,200)
        self.run.assert_called_once_with(read_only=True)
        self.run.return_value=False
        self.assertEqual(self.post('/go').status_code,409)
        self.run.assert_called_with(read_only=False)

    def test_other_origin(self):
        self.pair(True)
        self.assertEqual(self.client.post('/go',base_url=ORIGIN,json={},headers={'Origin':'https://other.invalid','X-Hi':'1'}).status_code,403)
        self.run.assert_not_called()

    def test_missing_secret(self):
        with self.assertRaises(RuntimeError):
            create_app(ORIGIN,'')
        self.pair(True)
        app.password=''
        self.assertEqual(self.post('/go').status_code,503)
        self.run.assert_not_called()

    def test_expired_pair(self):
        with patch('cloud.time.monotonic',return_value=0):
            self.post('/pair')
        with patch('cloud.time.monotonic',return_value=301):
            self.assertEqual(self.post('/claim').status_code,401)

    def test_browser_pairing(self):
        import os
        from playwright.sync_api import sync_playwright
        def connect(route):
            req=route.request
            headers={k:v for k,v in req.all_headers().items() if k in ('cookie','origin','x-hi','content-type')}
            client=self.service.test_client(use_cookies=False)
            response=client.open(req.url[len(ORIGIN):],method=req.method,base_url=ORIGIN,
                                 data=req.post_data,headers=headers)
            route.fulfill(status=response.status_code,headers=dict(response.headers),body=response.data)
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=os.environ['TEST_CHROME']) if os.getenv('TEST_CHROME') else app.launch_browser(pw)
            remote=browser.new_page()
            owner=browser.new_page()
            for p in [remote,owner]:
                p.set_default_timeout(12000)
                p.route('**/*',connect)
            remote.goto(ORIGIN+'/')
            remote.get_by_role('button',name='Hi').click()
            remote.wait_for_url(ORIGIN+'/pair')
            remote.locator('#mine').fill('wrong')
            remote.locator('#connect').click()
            remote.get_by_text('Approval failed.',exact=False).wait_for()
            self.assertEqual(remote.locator('#mine').input_value(),'')
            remote.locator('#mine').fill(self.key)
            remote.locator('#connect').click()
            remote.get_by_text('Connected for status only.').wait_for()
            self.run.assert_not_called()
            remote.locator('#home').click()
            remote.get_by_role('button',name='Hi').click()
            remote.get_by_role('button',name='OK').wait_for()
            self.run.assert_called_once_with(read_only=True)
            self.run.reset_mock()
            remote.goto(ORIGIN+'/pair')
            remote.locator('#write').check()
            remote.locator('#mine').fill(self.key)
            remote.locator('#connect').click()
            remote.get_by_text('Connected. Tap Hi to check in.').wait_for()
            self.run.assert_not_called()
            remote.locator('#home').click()
            remote.get_by_role('button',name='Hi').click()
            remote.get_by_role('button',name='OK').wait_for()
            self.run.assert_called_once_with(read_only=False)
            self.run.reset_mock()
            remote.goto(ORIGIN+'/pair')
            remote.get_by_text('Get code').click()
            remote.wait_for_function('document.querySelector("output").textContent.length===12')
            code=remote.locator('output').inner_text()
            owner.goto(ORIGIN+'/approve')
            owner.locator('#code').fill(code)
            owner.locator('#secret').fill(self.key)
            owner.locator('#allow').check()
            owner.locator('#grant').click()
            remote.get_by_text('Test status only').click()
            remote.get_by_role('button',name='Hi').click()
            remote.get_by_role('button',name='OK').wait_for()
            self.run.assert_called_once_with(read_only=True)
            remote.goto(ORIGIN+'/')
            remote.get_by_role('button',name='Hi').click()
            remote.get_by_role('button',name='OK').wait_for()
            self.run.assert_called_with(read_only=False)
            browser.close()
