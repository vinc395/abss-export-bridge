"""Explicitly opened, ephemeral localhost operator UI. MCP remains stdio-only."""
from __future__ import annotations
import base64
import hmac
import http.server
import json
import secrets
import sys
import threading
import time
import webbrowser
from pathlib import Path
from .core import *
from .drafts import preview,stage
from .table import table

UI = Path(__file__).resolve().parent / "ui"
MAX_BODY = 6_000_000
EXT = (".csv",".txt",".tsv",".xlsx",".json")

def initial_workspace(w, demo_mode):
    # An explicit synthetic workspace must never reopen a real workspace.
    if demo_mode:
        if not w.root.exists() or not any(w.root.iterdir()):
            from .cli import demo
            demo(w)
        else:
            c=w.catalog();need(bool(c),"The demonstration workspace is incomplete. Keep it intact and choose a fresh demo folder using --workspace.")
    else:
        w.init()
    catalog=w.catalog()
    if demo_mode:need(set(catalog)=={"ar","pnl"},"Fixed demo needs both bundled snapshots; use a fresh demo workspace.")
    for kind in catalog:
        snapshot=w.read(kind,catalog)
        need(snapshot["meta"]["synthetic"] is demo_mode,"Workspace belongs to the other mode; nothing was opened. Select a separate workspace.")
        if demo_mode:need(snapshot["control_sha256"]==bundled_digest(kind),"Fixed demo snapshot differs from the bundled fixture; use a fresh demo workspace.")

def bundled_digest(kind):
    return digest(encoded(json_read(read(UI.parents[1]/"examples"/(kind+".control.json")))))

def safe_list(w,demo_mode=False):
    files={"reports":[],"profiles":[],"drafts":[],"templates":[]}
    for path in sorted((w.root/"inbox").iterdir(),key=lambda p:p.name.casefold()):
        try:
            name=fname(path.name);local(path)
            if demo_mode:
                fixture=UI.parents[1]/"examples"/name
                if not fixture.is_file() or read(path)!=read(fixture):continue
            if not path.is_file():continue
            if name.lower().endswith(EXT[:-1]):files["reports"].append(name)
            elif name.lower().endswith(".json"):
                value=json_read(read(path,2_000_000))
                if not isinstance(value,dict):continue
                if set(value)==set("schema kind source source_sha256 format meta columns controls".split()):files["profiles"].append(name)
                elif set(value)==set("kind document_id company_key edition build currency date party_id lines".split()):files["drafts"].append(name)
                elif set(value)==set("schema edition build kind header_file header_sha256 format columns verification evidence".split()):files["templates"].append(name)
        except (ValueError,OSError,TypeError):continue
    return files

class Operator:
    def __init__(self,w,demo_mode):
        self.w=w;self.demo_mode=demo_mode;self.op_lock=threading.RLock();initial_workspace(w,demo_mode)
    def state(self):
        w=self.w;catalog=w.catalog();active={};counts={}
        if self.demo_mode:need(set(catalog)=={"ar","pnl"},"Demo snapshot set changed; close the app.")
        for k in catalog:
            d=w.read(k,catalog);p=provenance(d)
            need(p["synthetic"] is self.demo_mode,"Workspace mode has changed; close this application immediately.")
            if self.demo_mode:need(d["control_sha256"]==bundled_digest(k),"Fixed demo snapshot changed; close the app.")
            active[k]=p
            if k=="ar":a=age(d,limit=1);counts.update(overdue=a["overdue_total"],overdue_count=a["count"],customer_count=len(d["controls"]["customer_totals"]),ar_total=fmt(money(d["controls"]["grand_total"])))
            elif k=="pnl":counts.update(net_profit=pnl(d)["net_profit"])
        return {"demo":self.demo_mode,"workspace":str(w.root),"reports":active,"files":safe_list(w,self.demo_mode),"summary":counts,"version":"0.2.0"}
    def ensure_real(self):
        need(not self.demo_mode,"The demo is a fixed fictional workspace. Open the separate real workspace for your own exports.")
    def call(self,action,payload):
        with self.op_lock:return self._call(action,payload)
    def _call(self,action,payload):
        w=self.w;p=payload;need(type(p) is dict,"Invalid request")
        if action=="state":obj(p,"");return self.state()
        # Check the mode again before using any active data, including if another operator process changed it.
        catalog=w.catalog()
        if self.demo_mode:need(set(catalog)=={"ar","pnl"},"Fixed demo changed; close the app")
        for kind in catalog:
            d=w.read(kind,catalog);need(d["meta"]["synthetic"] is self.demo_mode,"Wrong workspace mode. Close the application.")
            if self.demo_mode:need(d["control_sha256"]==bundled_digest(kind),"Fixed demo snapshot changed; close the app")
        if action=="upload":
            self.ensure_real();obj(p,"name content")
            name=fname(p["name"]);need(name.lower().endswith(EXT),"Choose CSV, TSV, TXT, XLSX or JSON only")
            need(type(p["content"]) is str,"Invalid file data")
            try:b=base64.b64decode(p["content"],validate=True)
            except ValueError:raise Error("Invalid file data") from None
            need(0<len(b)<=4_000_000,"File must be between 1 byte and 4 MB")
            if name.lower().endswith(".json"):
                v=json_read(b);need(isinstance(v,dict),"Expected a profile, draft or template JSON object")
                if "meta" in v:
                    need(type(v["meta"]) is dict and v["meta"].get("synthetic") is False,"A synthetic profile cannot be imported into the real workspace")
            with w.lock():exclusive(w.inp(name),b)
            return {"name":name}
        if action=="inspect":
            self.ensure_real();obj(p,"file format")
            b=read(w.inp(p["file"]));headers,rows=table(b,p["file"],p["format"])
            return {"file":p["file"],"sha256":digest(b),"headers":headers,"rows":len(rows)}
        if action=="profile":
            self.ensure_real();obj(p,"name profile")
            c=p["profile"];need(type(c) is dict and type(c.get("meta")) is dict and c["meta"].get("synthetic") is False,"Only real operator-attested export profiles in this mode")
            s=report(c,read(w.inp(c["source"])));name=fname(p["name"]);need(name.endswith(".control.json"),"Profile filename must end with .control.json")
            # Refuse mode/build drift before writing a profile that cannot be activated.
            for kind in w.catalog():
                old=w.read(kind)["meta"];need(all(old[k]==s["meta"][k] for k in ("company_key","company_name","edition","build","currency","synthetic")),"Company or exact build differs. Create a separate workspace using the guide.")
            with w.lock():exclusive(w.inp(name),encoded(c))
            return {"name":name,"count":len(s["items"]),"activated":False}
        if action=="review_profile":
            self.ensure_real();obj(p,"file")
            need(p["file"] in safe_list(w)["profiles"],"Choose a recognised control profile")
            c=json_read(read(w.inp(p["file"]),2_000_000));need(type(c.get("meta")) is dict and c["meta"].get("synthetic") is False,"Not a real-mode export")
            s=report(c,read(w.inp(c["source"])))
            return {"snapshot":provenance(s),"kind":s["kind"],"source":c["source"],"controls":s["controls"],"profile_sha256":digest(encoded(c))}
        if action=="activate":
            self.ensure_real();obj(p,"file profile_sha256");need(type(p["profile_sha256"]) is str and re.fullmatch("[a-f0-9]{64}",p["profile_sha256"]),"Review profile again before activation")
            return w.activate(p["file"],expected_control_sha256=p["profile_sha256"],required_synthetic=False)
        if action=="overdue":
            obj(p,"offset limit");return age(w.read("ar"),**p)
        if action=="customers":
            obj(p,"query");need(type(p["query"]) is str and len(p["query"])<=64,"Search max 64 characters")
            ids=list(w.read("ar")["controls"]["customer_totals"]);q=p["query"].casefold()
            matches=sorted([i for i in ids if q in i.casefold()])
            return {"ids":matches[:100],"total":len(matches)}
        if action=="balance":
            obj(p,"customer_id");return balance(w.read("ar"),p["customer_id"])
        if action=="pnl":
            obj(p,"");return pnl(w.read("pnl"))
        if action=="preview":
            obj(p,"file");need(p["file"] in safe_list(w,self.demo_mode)["drafts"],"Choose an available draft")
            d=json_read(read(w.inp(p["file"]),200000));return dict(preview(d),draft_sha256=digest(encoded(d)))
        if action=="stage":
            obj(p,"draft template draft_sha256");need(type(p["draft_sha256"]) is str and re.fullmatch("[a-f0-9]{64}",p["draft_sha256"]),"Preview the selected draft first")
            # Demo is exact fixed fixtures only. This intentionally rejects arbitrary demo writes.
            if self.demo_mode:
                need(p["draft"] in ("sale.json","purchase.json","journal.json") and p["template"]==p["draft"].replace(".json",".template.json"),"Choose a matching fictional draft and template")
            return stage(w,p["draft"],p["template"],demo_file=self.demo_mode,expected_draft_sha256=p["draft_sha256"])
        if action=="mcp":
            obj(p,"")
            from .cli import config
            return config(w)
        raise Error("Unknown operator action")

def make_server(operator):
    token=secrets.token_urlsafe(32)
    class Handler(http.server.BaseHTTPRequestHandler):
        server_version="ABSS-Export-Bridge"
        sys_version=""
        def setup(self):
            super().setup();self.connection.settimeout(15)
        def log_message(self,*args):pass # never record requests or financial content
        def response(self,code,body,mime):
            self.send_response(code);self.send_header("Content-Type",mime)
            self.send_header("Content-Length",str(len(body)))
            self.send_header("Cache-Control","no-store")
            self.send_header("Content-Security-Policy","default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'")
            self.send_header("Referrer-Policy","no-referrer");self.send_header("X-Content-Type-Options","nosniff");self.send_header("X-Frame-Options","DENY");self.send_header("Connection","close")
            self.end_headers();self.wfile.write(body);self.close_connection=True
        def js(self,code,body):self.response(code,encoded(body),"application/json; charset=utf-8")
        def valid_host(self):return self.headers.get_all("Host")==[self.server.authority]
        def do_GET(self):
            if not self.valid_host():return self.js(403,{"error":"Invalid local address"})
            assets={"/":("index.html","text/html; charset=utf-8"),"/app.css":("app.css","text/css; charset=utf-8"),"/app.js":("app.js","text/javascript; charset=utf-8")}
            if self.path not in assets:return self.js(404,{"error":"Not found"})
            name,mime=assets[self.path];self.response(200,(UI/name).read_bytes(),mime)
        def do_POST(self):
            if (not self.valid_host() or self.headers.get_all("Origin")!=["http://"+self.server.authority] or
                self.headers.get("Sec-Fetch-Site","same-origin")!="same-origin" or
                self.headers.get_all("X-Bridge-Token") is None or len(self.headers.get_all("X-Bridge-Token"))!=1 or
                not hmac.compare_digest(self.headers.get("X-Bridge-Token","").encode("utf-8"),token.encode())):
                return self.js(403,{"error":"Local session unavailable. Open the launcher again."})
            if self.path!="/api":return self.js(404,{"error":"Not found"})
            lengths=self.headers.get_all("Content-Length")
            if self.headers.get("Transfer-Encoding") or self.headers.get("Content-Type")!="application/json" or not lengths or len(lengths)!=1 or not lengths[0].isascii() or not lengths[0].isdigit() or len(lengths[0])>7:
                return self.js(400,{"error":"Invalid request framing"})
            length=int(lengths[0])
            if not 0<length<=MAX_BODY:return self.js(413,{"error":"File or request too large"})
            try:
                data=json_read(self.rfile.read(length));obj(data,"action payload");need(type(data["action"]) is str,"Invalid action")
                self.server.last_activity=time.monotonic()
                if data["action"]=="quit":
                    obj(data["payload"],"");self.js(200,{"ok":True});threading.Thread(target=self.server.shutdown,daemon=True).start();return
                result=operator.call(data["action"],data["payload"]);self.js(200,{"ok":True,"data":result})
            except Error as e:self.js(400,{"error":str(e)})
            except (KeyError,TypeError,OSError,ValueError,RecursionError):self.js(400,{"error":"Request, file or workspace unavailable. No action was confirmed. Check the input or retry after refreshing."})
    server=http.server.ThreadingHTTPServer(("127.0.0.1",0),Handler)
    server.authority="127.0.0.1:"+str(server.server_address[1]);server.last_activity=time.monotonic()
    link="http://"+server.authority+"/#"+token
    return server,link

def launch(w,demo_mode=False,open_browser=True):
    op=Operator(w,demo_mode);server,link=make_server(op)
    print("ABSS Export Bridge - "+("FICTIONAL DEMO" if demo_mode else "PRIVATE WORKSPACE"))
    print("This browser controls a local loopback session. Keep this console open. Click Quit in the app or press Ctrl+C here to stop.")
    print("Open this address ONLY in your own browser if it did not open automatically:\n"+link,flush=True)
    def idle_watch():
        while True:
            time.sleep(5)
            if time.monotonic()-server.last_activity>1800:server.shutdown();return
    threading.Thread(target=idle_watch,daemon=True).start()
    if open_browser:
        def open_local():
            try:webbrowser.open(link,new=1)
            except Exception:pass
        threading.Thread(target=open_local,daemon=True).start()
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close()
    print("Local session stopped.")
