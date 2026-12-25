import unittest
from unittest.mock import MagicMock, patch
import app


class Decisions(unittest.TestCase):
    def test_times(self):
        for time in ["9:25 AM","09:25 am","12:00 PM","5:01\u202fPM"]:
            with self.subTest(time=time):
                self.assertEqual(app.classify("Today\nCame at "+time+" (on time)\nCheck out",0),"saved")

    def test_unknown(self):
        for card,n in [("History\nCame at 9:15 AM",0),("Today\nCame at 25:00 PM",0),
                       ("Today\nCheck out",1),("Today\nCheck in",2),("Today\nCame at 9:15 AM",1),
                       ("Today\nLeave\nCame at 7:00 AM",0),("Today\nStart break",1),
                       ("Today\nCame at 9:15 AM\nCame at 8:01 AM",0)]:
            with self.subTest(card=card):
                self.assertEqual(app.classify(card,n),"unknown")

    def test_ready(self):
        self.assertEqual(app.classify("Today\nCheck in",1),"ready")

    def test_offsite(self):
        with self.assertRaises(app.PortalError):
            app.trusted(MagicMock(url=app.SITE+".example.invalid/login"))

    def test_login_or_direct(self):
        for logged in (False,True):
            with self.subTest(logged=logged):
                page=MagicMock(url=app.TARGET if logged else app.SITE+"/login")
                secret=page.locator.return_value
                secret.count.side_effect=[0,0] if logged else [1,1,0]
                page.get_by_text.return_value.filter.return_value.count.return_value=1
                def redirect(*args,**kwargs):
                    page.url=app.SITE+"/staff/dashboard"
                page.wait_for_url.side_effect=redirect
                def navigate(*args,**kwargs):
                    if page.url.endswith("dashboard"):
                        page.url=app.TARGET
                    return MagicMock(status=200,ok=True)
                page.goto.side_effect=navigate
                app.open_portal(page,"test@example.invalid","fixture")
                self.assertEqual(page.get_by_role.return_value.click.call_count,int(not logged))
                self.assertEqual(page.goto.call_count,1 if logged else 2)

    def scenario(self, status, after, read_only=False):
        page=MagicMock()
        button=MagicMock()
        calls=[(status,button),(status,button), (after,button)] if status=="ready" else [(status,button),(after,button)]
        with patch.object(app,"open_portal"),patch.object(app,"inspect_card",side_effect=calls):
            result=app.submit(page,"","",read_only=read_only)
        return result,sum(not call.kwargs.get("trial") for call in button.click.call_args_list)

    def test_already_saved(self):
        self.assertEqual(self.scenario("saved","saved"),(True,0))

    def test_new(self):
        self.assertEqual(self.scenario("ready","saved"),(True,1))

    def test_failed_save(self):
        self.assertEqual(self.scenario("ready","ready"),(False,1))

    def test_unknown_state(self):
        self.assertEqual(self.scenario("unknown","unknown"),(False,0))

    def test_no_resubmit(self):
        self.assertEqual(self.scenario("ready","saved",True),("ready",0))

    def test_status_only(self):
        with patch.multiple(app,email="example",password="fixture",pending=None,state=None,last=0,status_only=True,create=True),patch.object(app,"sync_playwright"),patch.object(app,"submit") as submit:
            for status in ("saved","ready","unknown"):
                app.last=0
                submit.return_value=status
                self.assertEqual(app.run(),status=="saved")
                self.assertTrue(submit.call_args.kwargs["read_only"])

    def test_next_morning(self):
        yesterday = app.local_day()
        today = yesterday + app.timedelta(days=1)
        old_state = {"cookies":[],"origins":[{"origin":app.SITE,"localStorage":[{"name":"today","value":"saved"}]}]}
        with patch.multiple(app,email="example",password="fixture",pending=yesterday,state=old_state,
                            last=app.time.monotonic(),session_day=yesterday,create=True), \
             patch.object(app,"sync_playwright") as pw, patch.object(app,"local_day",return_value=today), \
             patch.object(app,"submit",return_value=False) as submit:
            self.assertFalse(app.run())
            self.assertFalse(submit.call_args.kwargs["read_only"])
            browser=pw.return_value.__enter__.return_value.chromium.launch.return_value
            self.assertEqual(browser.new_context.call_args.kwargs["storage_state"]["origins"],[])
            self.assertIsNone(app.pending)

    def test_midnight_during_check(self):
        day = app.local_day()
        def crossed(*args,**kwargs):
            kwargs["before_click"]()
            self.fail("Day change should interrupt submission")
        with patch.multiple(app,email="example",password="fixture",pending=None,state=None,last=0,session_day=day,create=True), \
             patch.object(app,"sync_playwright"),patch.object(app,"submit",side_effect=crossed), \
             patch.object(app,"local_day",side_effect=[day,day+app.timedelta(days=1)]):
            self.assertFalse(app.run())
            self.assertIsNone(app.pending)

    def test_afternoon_arrival(self):
        self.assertEqual(app.classify("Today\nCame at 2:30 PM (late)\nCheck out",0),"saved")
        self.assertEqual(app.classify("Today\nCheck in",1),"ready")

    def test_concurrent(self):
        with app.lock:
            self.assertFalse(app.run())

    def test_lost_response(self):
        def failed(*args,**kwargs):
            kwargs["before_click"]()
            raise app.PortalError("fixture-timeout")
        with patch.multiple(app,email="example",password="fixture",pending=None,state=None,last=0,create=True),patch.object(app,"sync_playwright"),patch.object(app,"submit",side_effect=failed) as submit:
            self.assertFalse(app.run())
            app.last=0
            submit.side_effect=None
            submit.return_value="ready"
            self.assertFalse(app.run())
            self.assertTrue(submit.call_args.kwargs["read_only"])
            app.last=0
            submit.return_value="saved"
            self.assertTrue(app.run())
            self.assertTrue(submit.call_args.kwargs["read_only"])

    def test_private_access(self):
        with patch.object(app,"origin","https://example.invalid",create=True), patch.object(app,"key","fixture",create=True), patch.object(app,"run",return_value=True) as run:
            req = MagicMock(path="/go",headers={"Origin":app.origin})
            app.Handler.do_POST(req)
            req.reply.assert_called_with(403)
            run.assert_not_called()
            req.headers["Authorization"] = "Bearer fixture"
            app.Handler.do_POST(req)
            req.reply.assert_called_with(200,b'{"ok":true}')
