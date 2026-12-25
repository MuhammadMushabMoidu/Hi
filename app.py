import sys
from datetime import datetime, timezone, timedelta
from playwright.sync_api import TimeoutError as PlaywrightTimeout
import getpass
import os
import re
import secrets
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

PAGES = "https://muhammadmushabmoidu.github.io"
pages_enabled = False
status_only = False
SITE = "https://app.grovexmarketing.com"
TARGET = SITE + "/staff/attendance"
ARRIVAL = re.compile(r"\bCame at\s+(?:0?[1-9]|1[012]):[0-5]\d\s*[AP]M\b", re.I)
CHECK = re.compile(r"^check[ -]?in$", re.I)
HOME = Path(__file__).with_name("index.html").read_bytes()
lock = threading.Lock()
state = None
last = 0


class PortalError(Exception):
    """Only fixed diagnostic codes should reach the console."""


def trusted(page):
    url = urlsplit(page.url)
    if f"{url.scheme}://{url.netloc}" != SITE:
        raise PortalError("unexpected-origin")
    return url.path.rstrip("/")


def visit(page):
    response = page.goto(TARGET, wait_until="domcontentloaded")
    trusted(page)
    if response and response.status == 401 and trusted(page) == "/staff/attendance":
        response = page.goto(SITE+"/login",wait_until="domcontentloaded")
        trusted(page)
    if not response or not response.ok:
        raise PortalError("portal-unavailable")


def open_portal(page, email, password):
    visit(page)
    secret = page.locator('input[type=password]:visible')
    title = page.get_by_text("Attendance", exact=True).filter(visible=True)
    marker = page.get_by_text("Today", exact=True).filter(visible=True)
    secret.or_(marker).first.wait_for()
    path = trusted(page)
    if secret.count():
        if path != "/login":
            raise PortalError("unexpected-login-page")
        field = page.locator('input:is([type=email],[name=email],[autocomplete=username],[name=username]):visible')
        if not field.count():
            field = page.get_by_label("Email", exact=True)
        field.fill(email)
        if trusted(page) != "/login":
            raise PortalError("login-changed")
        secret.fill(password)
        page.get_by_role("button",name="Sign in",exact=True).click()
        # Allow both direct return to attendance and a dashboard landing.
        page.wait_for_url(lambda url: url.startswith(SITE+"/") and urlsplit(url).path.rstrip("/") not in ("/login","/api/auth"),wait_until="domcontentloaded")
        if trusted(page) != "/staff/attendance":
            visit(page)
        marker.wait_for()
    title.first.wait_for()
    if trusted(page) != "/staff/attendance" or marker.count() != 1 or secret.count():
        raise PortalError("unexpected-screen")
    # Select the closest ancestor containing an action or a saved time.
    # Reject wider containers that include another section.
    return marker.locator(
        'xpath=ancestor::*[.//button or contains(., "Came at")][1]'
    )


BOUNDARY = re.compile(r"(?im)^\s*(?:Leave|History|Recent attendance|Yesterday|Attendance history|This month)\s*$")
CONFLICT = re.compile(r"\b(?:check[ -]?out|start break|end break|resume work|left at|checked out|on leave)\b",re.I)


def classify(text, buttons):
    text = text.replace("\u00a0"," ").replace("\u202f"," ")
    if BOUNDARY.search(text) or not re.match(r"^\s*Today\s*\n",text,re.I):
        return "unknown"
    times = ARRIVAL.findall(text)
    if len(times) == 1 and not buttons and not re.search(r"(?im)^\s*check[ -]?in\s*$",text):
        return "saved"
    if (buttons == 1 and not re.search(r"Came at\s*\d",text,re.I)
            and not CONFLICT.search(text)):
        return "ready"
    return "unknown"


def inspect_card(page, card):
    check = card.get_by_role("button", name=CHECK)
    check.or_(card.get_by_text(re.compile("Came at",re.I))).first.wait_for()
    if trusted(page) != "/staff/attendance" or card.count() != 1:
        raise PortalError("unexpected-card")
    return classify(card.inner_text(),check.count()), check


def submit(page, email, password, *, read_only=False, before_click=None):
    card = open_portal(page, email, password)
    status, check = inspect_card(page,card)
    if read_only:
        return status
    if status == "ready":
        if not check.is_enabled():
            raise PortalError("disabled")
        check.click(trial=True)
        if inspect_card(page,card)[0] != "ready":
            raise PortalError("state-changed")
        if before_click:
            before_click()
        check.click(timeout=4000)
        try:
            card.get_by_text(re.compile("Came at",re.I)).first.wait_for(timeout=8000)
        except PlaywrightTimeout:
            pass  # A save can succeed even if the original view never updates.
    elif status != "saved":
        return False
    # Only read after the single allowed click, including after a login redirect.
    fresh = open_portal(page,email,password)
    return inspect_card(page,fresh)[0] == "saved"


pending = None
session_day = None


def local_day():
    return datetime.now(timezone(timedelta(hours=5, minutes=30))).date()


def launch_browser(pw):
    explicit = os.getenv("BROWSER_CHANNEL")
    channels = [explicit] if explicit else [None,"msedge","chrome"]
    for channel in channels:
        try:
            browser = pw.chromium.launch(channel=channel, timeout=15000)
        except Exception:
            continue
        if channel:
            os.environ["BROWSER_CHANNEL"] = channel
        return browser
    raise PortalError("browser-unavailable")


def run(diagnostic=False, *, read_only=False):
    global state, last, pending, session_day
    if not lock.acquire(blocking=False):
        return False
    try:
        day = local_day()
        if session_day != day:
            # Preserve login cookies but never restore yesterday's client-side data.
            if state:
                state = {"cookies": state.get("cookies", []), "origins": []}
            session_day = day
            if pending != day:
                pending = None
            last = 0
        if last and time.monotonic()-last < 5:
            return False
        last = time.monotonic()

        def mark_attempt():
            global pending
            if day != local_day():
                raise PortalError("day-changed")
            pending = day

        with sync_playwright() as pw:
            browser = launch_browser(pw)
            try:
                ctx = browser.new_context(storage_state=state, service_workers="block",
                                          timezone_id="Asia/Kolkata")
                ctx.set_default_timeout(9000)

                def guard(route):
                    req = route.request
                    if req.is_navigation_request() and not req.url.startswith(SITE+"/"):
                        return route.abort()
                    if req.method not in ("GET","HEAD","OPTIONS") and not req.url.startswith(SITE+"/"):
                        return route.abort()
                    route.continue_()

                ctx.route("**/*", guard)
                page = ctx.new_page()
                try:
                    result = submit(page,email,password,read_only=diagnostic or status_only or read_only or pending == day,
                                    before_click=mark_attempt)
                finally:
                    state = ctx.storage_state(indexed_db=True)
                if diagnostic:
                    print("Read-only status:",result)
                    return result in ("ready","saved")
                if status_only or read_only:
                    print("Read-only status:",result,flush=True)
                    return local_day() == day and result == "saved"
                if local_day() == day and (result is True or result == "saved"):
                    pending = None
                    return True
                print("Unconfirmed. Check today's portal record before restarting.")
                return False
            finally:
                browser.close()
    except Exception as exc:
        print("Could not verify:", str(exc) if isinstance(exc,PortalError) else type(exc).__name__)
        return False
    finally:
        lock.release()


class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def reply(self,status,data=b"",mime="application/json"):
        self.send_response(status)
        if pages_enabled and self.headers.get("Origin") == PAGES and self.path == "/go":
            self.send_header("Access-Control-Allow-Origin",PAGES)
            self.send_header("Vary","Origin")
            self.send_header("Access-Control-Allow-Methods","POST")
            self.send_header("Access-Control-Allow-Headers","Authorization")
            self.send_header("Access-Control-Allow-Private-Network","true")
        self.send_header("Content-Type",mime)
        self.send_header("Content-Length",str(len(data)))
        self.send_header("Cache-Control","no-store")
        self.send_header("Referrer-Policy","no-referrer")
        self.send_header("Content-Security-Policy","default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/":
            return self.reply(200, HOME, "text/html; charset=utf-8")
        self.reply(404)

    def do_OPTIONS(self):
        if (pages_enabled and self.path == "/go" and self.headers.get("Origin") == PAGES
                and self.headers.get("Access-Control-Request-Method") == "POST"):
            return self.reply(204)
        return self.reply(403)

    def do_POST(self):
        allowed = (origin,PAGES) if pages_enabled else (origin,)
        if (self.path != "/go" or self.headers.get("Origin") not in allowed or
            not secrets.compare_digest(self.headers.get("Authorization","").encode(),("Bearer "+key).encode())):
            print("Access denied. Reopen the newest complete private link.",flush=True)
            return self.reply(403)
        if run():
            return self.reply(200,b'{"ok":true}')
        self.reply(409,b'{"ok":false}')


if __name__ == "__main__":
    if sys.argv[1:] == ["--browser-test"]:
        try:
            with sync_playwright() as pw:
                browser = launch_browser(pw)
                browser.close()
            print("Browser ready.")
        except Exception:
            sys.exit("No usable browser detected.")
        sys.exit(0)
    pages_enabled = sys.argv[1:] == ["--pages"]
    status_only = sys.argv[1:] == ["--status"]
    if not pages_enabled and sys.argv[1:] not in ([],["--open"],["--verify"],["--status"]):
        sys.exit("Use --open or --verify.")
    email = os.environ.pop("PORTAL_EMAIL", None) or input("Email: ").strip()
    password = os.environ.pop("PORTAL_PASSWORD",None) or getpass.getpass("Password: ")
    if sys.argv[1:] == ["--verify"]:
        raise SystemExit(0 if run(diagnostic=True) else 1)
    port = int(os.getenv("PORT","8787"))
    origin = os.getenv("PUBLIC_ORIGIN",f"http://127.0.0.1:{port}").rstrip("/")
    key = os.getenv("ACCESS_KEY") or secrets.token_urlsafe(32)
    if not email or not password or len(key)<32 or not re.fullmatch("[A-Za-z0-9_-]+",key):
        raise SystemExit("Check settings")
    if "PUBLIC_ORIGIN" in os.environ and (not origin.startswith("https://") or not os.getenv("ACCESS_KEY")):
        raise SystemExit("Set HTTPS origin and ACCESS_KEY")
    try:
        server = ThreadingHTTPServer(("127.0.0.1",port),Handler)
    except OSError:
        sys.exit(f"Cannot open port {port}. Close any previous Hi window and try again.")
    if pages_enabled:
        # Never hand a pairing key to the old static-only client.
        from urllib.request import urlopen
        try:
            with urlopen(PAGES+"/Hi/",timeout=10) as remote:
                published = (remote.geturl() == PAGES+"/Hi/" and
                             remote.read(len(HOME)+1024).replace(b"\r\n", b"\n") == HOME.replace(b"\r\n", b"\n"))
        except OSError:
            published = False
        if not published:
            pages_enabled = False
            print("Matching Pages version unavailable. Using direct private link.")
    if pages_enabled:
        from urllib.parse import urlencode
        import webbrowser
        if urlsplit(origin).path or urlsplit(origin).query or urlsplit(origin).fragment or urlsplit(origin).username:
            sys.exit("Use a bare server origin")
        link = PAGES+"/Hi/#"+urlencode({"server":origin,"key":key})
        print("Read only" if status_only else "Check-in enabled",flush=True)
        print("Private Pages link:",link,flush=True)
        print("Direct fallback:",origin+"/#"+key,flush=True)
        if "PUBLIC_ORIGIN" not in os.environ:
            webbrowser.open(link)
    else:
        print("Read only" if status_only else "Check-in enabled",flush=True)
        print("Private link:",origin+"/#"+key,flush=True)
        if "PUBLIC_ORIGIN" not in os.environ and ("--open" in sys.argv or "--pages" in sys.argv or status_only):
            import webbrowser
            webbrowser.open(origin+"/#"+key)
    print("Keep this window open. Press Ctrl+C to stop.",flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
