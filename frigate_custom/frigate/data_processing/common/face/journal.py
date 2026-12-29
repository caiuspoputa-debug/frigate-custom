"""Local review store. No MQTT, gallery writes or outgoing network requests."""
import json
import re
import sqlite3
import threading
import time
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit, parse_qs

class Store:
    def __init__(self, path, days=7, limit=512*1024**2):
        self.path=path
        self.days=days
        self.limit=limit
        with self.db() as db:
            db.execute("PRAGMA secure_delete=ON")
            db.execute("""CREATE TABLE IF NOT EXISTS reviews (
                id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, info TEXT,
                face BLOB, scene BLOB, size INTEGER, large TEXT, vote TEXT, sent INTEGER DEFAULT 0)""")
        self.clean()

    @contextmanager
    def db(self):
        c=sqlite3.connect(self.path,timeout=2)
        try:
            with c:
                yield c
        finally:
            c.close()

    def clean(self):
        with self.db() as c:
            c.execute("DELETE FROM reviews WHERE ts < ?",(time.time()-86400*self.days,))
            c.execute("""DELETE FROM reviews WHERE id IN (SELECT id FROM (
                SELECT id,sum(size) OVER (ORDER BY id DESC) AS bytes FROM reviews)
                WHERE bytes>?)""",(self.limit,))

    def put(self,info,face,scene):
        with self.db() as c:
            key=c.execute("INSERT INTO reviews(ts,info,face,scene,size) VALUES(?,?,?,?,?)",
                (time.time(),json.dumps(info,allow_nan=False),face,scene,len(face)+len(scene))).lastrowid
        self.clean()
        return key

    def update(self,key,field,value):
        assert field in ('large','vote','sent')
        with self.db() as c:
            return c.execute(f"UPDATE reviews SET {field}=? WHERE id=?",(value,key)).rowcount

    def page(self,before):
        with self.db() as c:
            return [dict(json.loads(info),id=k,ts=ts,large=json.loads(large) if large else None,
                         vote=vote,sent=sent) for k,ts,info,large,vote,sent in c.execute(
                "SELECT id,ts,info,large,vote,sent FROM reviews WHERE id<? ORDER BY id DESC LIMIT 40",(before,))]

    def image(self,key,col):
        assert col in ('face','scene')
        with self.db() as c:
            row=c.execute(f"SELECT {col} FROM reviews WHERE id=?",(key,)).fetchone()
            return row[0] if row else None

def serve(store,port=8764,recent=None):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args): pass
        def respond(self,data,mime='application/json',status=200):
            self.send_response(status)
            self.send_header('Cache-Control','private, no-store')
            self.send_header('Content-Type',mime)
            self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('Referrer-Policy','no-referrer')
            self.send_header('Content-Security-Policy',"default-src 'self'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; frame-ancestors 'self'; object-src 'none'; base-uri 'none'")
            self.send_header('Content-Length',str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            url=urlsplit(self.path)
            if url.path=='/':
                return self.respond(Path(__file__).with_name('journal.html').read_bytes(),'text/html; charset=utf-8')
            if url.path=='/rows':
                before=parse_qs(url.query).get('before',['9223372036854775807'])[0]
                if re.fullmatch('[0-9]{1,19}',before) and int(before)<2**63:
                    return self.respond(json.dumps(store.page(int(before))).encode())
            m=re.fullmatch('/(face|scene)/([0-9]{1,18})',url.path)
            if m:
                data=store.image(int(m[2]),m[1])
                if data:
                    return self.respond(data,'image/jpeg')
            self.respond(b'{}',status=404)

        def do_POST(self):
            m=re.fullmatch('/vote/([0-9]{1,18})/(correct|wrong|reset)',self.path)
            if self.headers.get('X-Review')!='1' or self.headers.get('Sec-Fetch-Site','same-origin')!='same-origin':
                return self.respond(b'{}',status=403)
            if self.path == '/recent' and recent is not None:
                try:
                    count=recent.import_latest(store)
                    return self.respond(json.dumps({"added":count,"limit":recent.limit}).encode())
                except Exception:
                    return self.respond(b'{}',status=500)
            if not m:
                return self.respond(b'{}',status=403)
            ok=store.update(int(m[1]),'vote',None if m[2]=='reset' else m[2])
            self.respond(b'{}',status=200 if ok else 404)

    server=ThreadingHTTPServer(('127.0.0.1',port),Handler)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    def cleanup():
        while True:
            time.sleep(900)
            try: store.clean()
            except sqlite3.Error: pass
    threading.Thread(target=cleanup,daemon=True).start()
    return server
