"""WSGI adapter for the single-organization synthetic-data pilot."""
import base64
import hashlib
import hmac
import json
from urllib.parse import parse_qs
import server as core

MAX_BODY = 3 * 1024 * 1024

def application(env, start_response):
    def reply(status, data, kind='application/json; charset=utf-8', extra=()):
        if not isinstance(data, bytes):
            data = (json.dumps(data, ensure_ascii=False) if kind.startswith('application/json') else str(data)).encode()
        start_response(status, [('Content-Type',kind),('Content-Length',str(len(data))),('Cache-Control','no-store'),('X-Content-Type-Options','nosniff'),('Referrer-Policy','no-referrer'),('X-Frame-Options','DENY'),*extra])
        return [data]
    path, method = env.get('PATH_INFO',''), env.get('REQUEST_METHOD','')
    if path == '/healthz' and method == 'GET':
        return reply('200 OK', {'status':'ok'})
    if path == '/webhooks/meta':
        if method == 'GET':
            q = parse_qs(env.get('QUERY_STRING',''))
            token = q.get('hub.verify_token',[''])[0]
            if core.VERIFY and q.get('hub.mode') == ['subscribe'] and hmac.compare_digest(token.encode(),core.VERIFY.encode()):
                return reply('200 OK',q.get('hub.challenge',[''])[0],'text/plain; charset=utf-8')
            return reply('403 Forbidden',{'error':'Verificación inválida'})
        if method != 'POST': return reply('405 Method Not Allowed',{'error':'Método inválido'})
        try: size=int(env.get('CONTENT_LENGTH') or '0')
        except ValueError: return reply('400 Bad Request',{'error':'Longitud inválida'})
        if not 0 < size <= MAX_BODY: return reply('413 Payload Too Large',{'error':'Tamaño inválido'})
        raw=env['wsgi.input'].read(size)
        expected='sha256='+hmac.new(core.SECRET.encode(),raw,hashlib.sha256).hexdigest()
        if not core.SECRET or not hmac.compare_digest(env.get('HTTP_X_HUB_SIGNATURE_256','').encode(),expected.encode()):
            return reply('403 Forbidden',{'error':'Firma inválida'})
        try: rows=list(core.normalize(json.loads(raw)))
        except (ValueError,TypeError,AttributeError,KeyError): return reply('400 Bad Request',{'error':'Evento inválido'})
        return reply('200 OK',{'accepted':core.store(rows)})
    expected='Basic '+base64.b64encode(f'{core.USERNAME}:{core.PASSWORD}'.encode()).decode()
    if len(core.PASSWORD)<16 or not hmac.compare_digest(env.get('HTTP_AUTHORIZATION','').encode(),expected.encode()):
        return reply('401 Unauthorized',{'error':'Autenticación requerida'},extra=[('WWW-Authenticate','Basic realm="ROJO INSIGTHS piloto"')])
    if method != 'GET': return reply('405 Method Not Allowed',{'error':'Método inválido'})
    if path == '/api/live': return reply('200 OK',core.snapshot())
    if path in ('/','/index.html'): return reply('200 OK',(core.ROOT/'index.html').read_bytes(),'text/html; charset=utf-8')
    return reply('404 Not Found',{'error':'No encontrado'})
