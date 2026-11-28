import base64, io, json, tempfile, unittest, hmac, hashlib
from pathlib import Path
import app, server

class Test(unittest.TestCase):
    def test_pilot(self):
        with tempfile.TemporaryDirectory() as tmp:
            server.DB=Path(tmp)/'test.sqlite';server.SECRET='test-secret';server.VERIFY='test-verify';server.PASSWORD='test-password-long';server.USERNAME='admin';server.WA={'123'};server.IG={'456'}
            auth='Basic '+base64.b64encode(b'admin:test-password-long').decode()
            def req(path,method='GET',raw=b'',query='',authorization='',sig=''):
                status=[]
                body=b''.join(app.application({'PATH_INFO':path,'REQUEST_METHOD':method,'QUERY_STRING':query,'CONTENT_LENGTH':str(len(raw)),'wsgi.input':io.BytesIO(raw),'HTTP_AUTHORIZATION':authorization,'HTTP_X_HUB_SIGNATURE_256':sig},lambda s,h:status.append(s)))
                return int(status[0].split()[0]),body
            self.assertEqual(req('/healthz')[0],200)
            self.assertEqual(req('/api/live')[0],401)
            self.assertEqual(req('/',authorization=auth)[0],200)
            self.assertEqual(req('/webhooks/meta',query='hub.mode=subscribe&hub.verify_token=test-verify&hub.challenge=42'),(200,b'42'))
            self.assertEqual(req('/webhooks/meta',query='hub.mode=subscribe&hub.verify_token=wrong')[0],403)
            def wa(field,key,m,account='123'):return {'object':'whatsapp_business_account','entry':[{'changes':[{'field':field,'value':{'metadata':{'phone_number_id':account},key:[m]}}]}]}
            incoming=wa('messages','messages',{'id':'m1','from':'999','timestamp':'1780000000','type':'text','text':{'body':'¿Cuánto cuesta?'}})
            outgoing=wa('smb_message_echoes','message_echoes',{'id':'m2','to':'999','timestamp':'1780000100','type':'text','text':{'body':'350'}})
            def post(payload,valid=True):
                raw=json.dumps(payload).encode();sig='sha256='+hmac.new(server.SECRET.encode(),raw,hashlib.sha256).hexdigest() if valid else 'bad'
                s,b=req('/webhooks/meta','POST',raw,sig=sig);return s,json.loads(b)
            self.assertEqual(post(incoming,False)[0],403)
            self.assertEqual(post(incoming),(200,{'accepted':1}))
            self.assertEqual(post(incoming),(200,{'accepted':0}))
            self.assertEqual(post(outgoing),(200,{'accepted':1}))
            other=wa('messages','messages',{'id':'m3','from':'999','timestamp':'1780000100','type':'text','text':{'body':'other'}},'456')
            self.assertEqual(post(other),(200,{'accepted':0}))
            ig={'object':'instagram','entry':[{'id':'456','messaging':[{'sender':{'id':'789'},'recipient':{'id':'456'},'timestamp':1780000000000,'message':{'mid':'i1','text':'Hola'}},{'sender':{'id':'456'},'recipient':{'id':'789'},'timestamp':1780000001000,'message':{'mid':'i2','text':'Hola, ¿cómo te ayudo?','is_echo':True}}]}]}
            self.assertEqual(post(ig),(200,{'accepted':2}))
            s,b=req('/api/live',authorization=auth);result=json.loads(b);self.assertEqual(s,200);self.assertEqual(result['messages'],4);self.assertEqual(len(result['conversations']),2)
            for c in result['conversations']: self.assertEqual([m['role'] for m in c['messages']],['customer','agent'])
            self.assertEqual(req('/server.py',authorization=auth)[0],404)
if __name__=='__main__': unittest.main()
