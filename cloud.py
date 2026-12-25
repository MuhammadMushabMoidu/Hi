"""Run the same Hi button and its API on a single private HTTPS origin."""
import os
import secrets
import threading
import time
from pathlib import Path
from urllib.parse import urlsplit

from flask import Flask, request, jsonify, abort, make_response
from itsdangerous import URLSafeTimedSerializer, BadData

import app as portal

COOKIE = "__Host-hi"
TTL = 86400
BASE = Path(__file__).parent
HOME = portal.HOME.replace(b'<html lang="en">', b'<html lang="en" data-service="hi">')
PANEL = (BASE / "pair.html").read_bytes()


def create_app(origin, owner_key):
    u = urlsplit(origin)
    if u.scheme != "https" or not u.hostname or u.username or origin != "https://"+u.netloc:
        raise RuntimeError("Set PUBLIC_ORIGIN to the bare HTTPS origin")
    if len(owner_key) < 32 or not owner_key.isascii():
        raise RuntimeError("Set a long random OWNER_KEY")
    web = Flask(__name__, static_folder=None)
    web.config.update(MAX_CONTENT_LENGTH=2048, TRUSTED_HOSTS=[u.hostname])
    signer = URLSafeTimedSerializer(owner_key, salt="hi-pairing-v1")
    pending = {}
    mutex = threading.Lock()

    @web.before_request
    def same_origin():
        if request.method == "POST" and (
            request.headers.get("Origin") != origin or request.headers.get("X-Hi") != "1"
            or not request.is_json
        ):
            abort(403)

    @web.after_request
    def headers(r):
        r.headers.update({"Cache-Control":"no-store", "X-Content-Type-Options":"nosniff",
                          "Referrer-Policy":"no-referrer", "X-Frame-Options":"DENY",
                          "Content-Security-Policy":"default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; form-action 'none'; base-uri 'none'"})
        return r

    @web.get("/")
    def home():
        return make_response(HOME)

    @web.get("/health")
    def health():
        return jsonify(up=True)

    @web.get("/pair")
    @web.get("/approve")
    def setup():
        return make_response(PANEL)

    def cookie(payload, result, seconds):
        result.set_cookie(COOKIE, signer.dumps([origin,payload]), max_age=seconds,
                          secure=True, httponly=True, samesite="Strict", path="/")
        return result

    def credential(age):
        try:
            issuer, value = signer.loads(request.cookies.get(COOKIE,""),max_age=age)
        except BadData:
            abort(401)
        if issuer != origin:
            abort(401)
        return value

    @web.post("/pair")
    def pair():
        with mutex:
            now = time.monotonic()
            for k in list(pending):
                if pending[k][0] <= now:
                    del pending[k]
            if len(pending) >= 64:
                abort(429)
            code = secrets.token_hex(6).upper()
            secret = secrets.token_urlsafe(24)
            pending[code] = [now+300,secret,None]
        return cookie(["pending",code,secret],jsonify(code=code),300)

    @web.post("/approve")
    def approve():
        data=request.get_json()
        if not isinstance(data,dict) or not secrets.compare_digest(str(data.get("owner","")).encode(),owner_key.encode()):
            abort(403)
        code=str(data.get("code","")).strip().upper()
        with mutex:
            item = pending.get(code)
            if not item or item[0] <= time.monotonic() or item[2] is not None:
                abort(409)
            item[2] = "live" if data.get("allow") is True else "read"
        return jsonify(ok=True)

    @web.post("/claim")
    def claim():
        token=credential(300)
        if token[0] != "pending":
            abort(401)
        _, code, secret = token
        with mutex:
            item = pending.get(code)
            if not item or item[0] <= time.monotonic() or item[1] != secret:
                abort(401)
            if not item[2]:
                return jsonify(ok=False),202
            del pending[code]
        return cookie(["approved",item[2]],jsonify(ok=True,mode=item[2]),TTL)

    @web.post("/go")
    @web.post("/status")
    def button():
        token=credential(TTL)
        if token[0] != "approved":
            abort(401)
        if not (portal.email and portal.password):
            return jsonify(ok=False,error="setup"),503
        read_only = request.path == "/status" or token[1] != "live"
        ok = portal.run(read_only=read_only)
        return jsonify(ok=ok),200 if ok else 409

    return web


if __name__ == "__main__":
    from waitress import serve
    domain=os.getenv("RAILWAY_PUBLIC_DOMAIN") or os.getenv("RENDER_EXTERNAL_HOSTNAME","")
    address=os.getenv("PUBLIC_ORIGIN") or "https://"+domain
    portal.email=os.environ.pop("PORTAL_EMAIL","")
    portal.password=os.environ.pop("PORTAL_PASSWORD","")
    web=create_app(address.rstrip("/"),os.environ.pop("OWNER_KEY",""))
    serve(web,host="0.0.0.0",port=int(os.getenv("PORT","8080")),threads=4,
          max_request_body_size=2048,channel_timeout=150)
