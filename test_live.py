import os, tempfile, json, hmac, hashlib, base64, threading, unittest
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from http.server import ThreadingHTTPServer
import server

class WebhookTest(unittest.TestCase):
    def test_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            from pathlib import Path
            server.DB=Path(tmp)/'test.sqlite';server.SECRET='test-secret';server.VERIFY='test-verify';server.PASSWORD='test-password-long';server.WA={'123'};server.IG={'456'}
            http=ThreadingHTTPServer(('127.0.0.1',0),server.Handler);threading.Thread(target=http.serve_forever,daemon=True).start();base=f'http://127.0.0.1:{http.server_port}'
            auth='Basic '+base64.b64encode(b'admin:test-password-long').decode()
            def post(p,sign=True):
                b=json.dumps(p).encode();sig='sha256='+hmac.new(server.SECRET.encode(),b,hashlib.sha256).hexdigest() if sign else 'wrong'
                return json.load(urlopen(Request(base+'/webhooks/meta',data=b,headers={'X-Hub-Signature-256':sig})))
            try:
                self.assertEqual(urlopen(base+'/webhooks/meta?hub.mode=subscribe&hub.verify_token=test-verify&hub.challenge=42').read(),b'42')
                with self.assertRaises(HTTPError) as err: urlopen(base+'/api/live')
                self.assertEqual(err.exception.code,401)
                def wa(field,key,m,account='123'): return {'object':'whatsapp_business_account','entry':[{'changes':[{'field':field,'value':{'metadata':{'phone_number_id':account},key:[m]}}]}]}
                a=wa('messages','messages',{'id':'m1','from':'999','timestamp':'1780000000','type':'text','text':{'body':'¿Cuánto cuesta?'}})
                b=wa('smb_message_echoes','message_echoes',{'id':'m2','to':'999','timestamp':'1780000100','type':'text','text':{'body':'$350'}})
                with self.assertRaises(HTTPError) as err: post(a,False)
                self.assertEqual(err.exception.code,403)
                self.assertEqual(post(a)['accepted'],1);self.assertEqual(post(a)['accepted'],0);self.assertEqual(post(b)['accepted'],1)
                self.assertEqual(post(wa('messages','messages',{'id':'x','from':'999','timestamp':'1780000000','type':'text','text':{'body':'other'}},'unknown'))['accepted'],0)
                ig={'object':'instagram','entry':[{'id':'456','messaging':[{'sender':{'id':'789'},'recipient':{'id':'456'},'timestamp':1780000000000,'message':{'mid':'i1','text':'Hola'}},{'sender':{'id':'456'},'recipient':{'id':'789'},'timestamp':1780000001000,'message':{'mid':'i2','text':'Hola, ¿cómo te ayudo?','is_echo':True}}]}]}
                self.assertEqual(post(ig)['accepted'],2)
                result=json.load(urlopen(Request(base+'/api/live',headers={'Authorization':auth})))
                self.assertEqual(result['messages'],4); self.assertEqual(len(result['conversations']),2)
                for c in result['conversations']: self.assertEqual([m['role'] for m in c['messages']],['customer','agent'])
            finally: http.shutdown();http.server_close()
if __name__=='__main__': unittest.main()
