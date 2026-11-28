"""Pilot, one organization per instance. No external dependencies."""
import os, json, sqlite3, hmac, hashlib, base64, time, threading
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit, parse_qs

ROOT=Path(__file__).resolve().parent
SECRET=os.getenv('META_APP_SECRET','')
VERIFY=os.getenv('META_VERIFY_TOKEN','')
PASSWORD=os.getenv('INSIGHT_PASSWORD','')
USERNAME=os.getenv('INSIGHT_USER','admin')
WA={x.strip() for x in os.getenv('WA_PHONE_IDS','').split(',') if x.strip() and x.strip()!='disabled'}
IG={x.strip() for x in os.getenv('IG_ACCOUNT_IDS','').split(',') if x.strip() and x.strip()!='disabled'}
DB=Path(os.getenv('INSIGHT_DB',str(ROOT/'private'/'messages.sqlite')))
LOCK=threading.Lock()

def connection():
    DB.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    c=sqlite3.connect(DB,timeout=10)
    c.execute('CREATE TABLE IF NOT EXISTS messages(channel TEXT, account TEXT, peer TEXT, mid TEXT, role TEXT, ts INTEGER, body TEXT, PRIMARY KEY(channel,account,mid))')
    return c

def normalize(payload):
    def record(channel,account,peer,mid,role,ts,body):
        if not all(isinstance(x,str) and x for x in (account,peer,mid,body)): return None
        try:
            ts=int(ts); ts=ts*1000 if ts<10**12 else ts
            if not 0<ts<8640000000000000: return None
        except (ValueError,TypeError,OverflowError): return None
        return (channel,account,peer,mid,role,ts,body[:20000])
    for entry in payload.get('entry',[]):
        if payload.get('object')=='whatsapp_business_account':
            for change in entry.get('changes',[]):
                v=change.get('value',{}); account=str(v.get('metadata',{}).get('phone_number_id',''))
                if account not in WA: continue
                field=change.get('field')
                if field not in ('messages','smb_message_echoes'): continue
                outbound=field=='smb_message_echoes'
                for m in v.get('message_echoes' if outbound else 'messages',[]):
                    if m.get('type')!='text': continue
                    row=record('WhatsApp',account,m.get('to' if outbound else 'from'),m.get('id'),'agent' if outbound else 'customer',m.get('timestamp'),m.get('text',{}).get('body'))
                    if row: yield row
        elif payload.get('object')=='instagram':
            account=str(entry.get('id',''))
            if account not in IG: continue
            for ev in entry.get('messaging',[]):
                m=ev.get('message',{}); sender=str(ev.get('sender',{}).get('id','')); recipient=str(ev.get('recipient',{}).get('id',''))
                if sender==account and recipient!=account: role,peer='agent',recipient
                elif recipient==account and sender!=account: role,peer='customer',sender
                else: continue
                if m.get('is_echo') and role!='agent': continue
                row=record('Instagram',account,peer,m.get('mid'),role,ev.get('timestamp'),m.get('text'))
                if row: yield row

def store(rows):
    with LOCK, connection() as c:
        before=c.total_changes
        c.executemany('INSERT OR IGNORE INTO messages VALUES(?,?,?,?,?,?,?)',rows)
        return c.total_changes-before

def snapshot():
    with LOCK, connection() as c:
        rows=c.execute('SELECT channel,account,peer,mid,role,ts,body FROM messages ORDER BY ts,mid').fetchall()
    result={}
    for channel,account,peer,mid,role,ts,body in rows:
        cid='live-'+hashlib.sha256(json.dumps([channel,account,peer]).encode()).hexdigest()[:24]
        item=result.setdefault(cid,dict(id=cid,channel=channel,label='Contacto '+cid[-6:],status='Sin verificar',value=None,messages=[]))
        item['messages'].append(dict(sender='Empresa' if role=='agent' else 'Cliente',role=role,time=ts,text=body,mid=mid))
    return {'conversations':list(result.values()),'messages':len(rows),'configured':{'WhatsApp':bool(WA),'Instagram':bool(IG)},'server_time':int(time.time()*1000)}

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass # Do not log tokens, payloads or contact data.
    def reply(self,status,data,kind='application/json; charset=utf-8',headers=None):
        if not isinstance(data,bytes): data=(json.dumps(data,ensure_ascii=False) if kind.startswith('application/json') else str(data)).encode()
        self.send_response(status); self.send_header('Content-Type',kind); self.send_header('Content-Length',str(len(data))); self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff'); self.send_header('Referrer-Policy','no-referrer'); self.send_header('X-Frame-Options','DENY')
        for k,v in (headers or {}).items(): self.send_header(k,v)
        self.end_headers(); self.wfile.write(data)
    def auth(self):
        expected='Basic '+base64.b64encode(f'{USERNAME}:{PASSWORD}'.encode()).decode()
        if PASSWORD and hmac.compare_digest(self.headers.get('Authorization','').encode(),expected.encode()): return True
        self.reply(401,{'error':'Autenticación requerida'},headers={'WWW-Authenticate':'Basic realm="Insight piloto"'}); return False
    def do_GET(self):
        u=urlsplit(self.path)
        if u.path=='/webhooks/meta':
            q=parse_qs(u.query)
            if VERIFY and q.get('hub.mode')==['subscribe'] and hmac.compare_digest(q.get('hub.verify_token',[''])[0].encode(),VERIFY.encode()): return self.reply(200,q.get('hub.challenge',[''])[0],'text/plain; charset=utf-8')
            return self.reply(403,{'error':'Verificación inválida'})
        if not self.auth(): return
        if u.path=='/api/live': return self.reply(200,snapshot())
        if u.path in ('/','/index.html'): return self.reply(200,(ROOT/'index.html').read_bytes(),'text/html; charset=utf-8')
        self.reply(404,{'error':'No encontrado'})
    def do_POST(self):
        if urlsplit(self.path).path!='/webhooks/meta': return self.reply(404,{'error':'No encontrado'})
        try: size=int(self.headers.get('Content-Length','0'))
        except ValueError: return self.reply(400,{'error':'Longitud inválida'})
        if not 0<size<=3*1024*1024: return self.reply(413,{'error':'Tamaño inválido'})
        raw=self.rfile.read(size)
        expected='sha256='+hmac.new(SECRET.encode(),raw,hashlib.sha256).hexdigest()
        if not SECRET or not hmac.compare_digest(self.headers.get('X-Hub-Signature-256','').encode(),expected.encode()): return self.reply(403,{'error':'Firma inválida'})
        try: rows=list(normalize(json.loads(raw)))
        except (ValueError,TypeError,AttributeError,KeyError): return self.reply(400,{'error':'Evento inválido'})
        return self.reply(200,{'accepted':store(rows)})

if __name__=='__main__':
    if not all((SECRET,VERIFY,PASSWORD)) or len(PASSWORD)<16: raise SystemExit('Configura META_APP_SECRET, META_VERIFY_TOKEN e INSIGHT_PASSWORD (mínimo 16 caracteres).')
    with connection(): pass
    host=os.getenv('HOST','127.0.0.1'); port=int(os.getenv('PORT','8000'))
    print(f'Insight piloto: http://{host}:{port} — para conexiones reales, usar proxy HTTPS y entorno protegido.')
    ThreadingHTTPServer((host,port),Handler).serve_forever()
