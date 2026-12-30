import datetime as dt
import http.client
import json
import tempfile
import threading
import unittest
from pathlib import Path
from dont_lock_me_out.model import Store,sample,evaluate,validate,Conflict
from dont_lock_me_out.web import LocalServer

class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.store=Store(self.root)
        self.addCleanup(self.store.db.close)
        self.rows=sample()
    def save(self,rev=0):
        self.store.change({"op":"restore","revision":rev,"value":{"format":"dlmo-1","items":self.rows}})
    def test_empty(self):
        self.assertEqual(self.store.read(),(0,[]))
    def test_demo(self):
        demo=Store(self.root,True)
        self.assertEqual(len(demo.read()[1]),8)
        demo.db.close()
        self.assertEqual(self.store.read(),(0,[]))
    def test_validation(self):
        for field,val in [('label','a@example.invalid'),('label','12345678'),('label','<tag>'),('owner','Unknown'),('depends','missing'),('checked','2999-02-01'),('token','example'),('expires','bad')]:
            with self.subTest(field=field):
                with self.assertRaises(ValueError):validate([dict(self.rows[0],**{field:val})])
    def test_atomic_restore(self):
        self.rows[3]['unknown']='x'
        with self.assertRaises(ValueError):self.save()
        self.assertEqual(self.store.read(),(0,[]))
    def test_duplicate(self):
        self.rows[1]['label']=self.rows[0]['label'].upper()
        with self.assertRaises(ValueError):self.save()
    def test_impact_loop(self):
        self.rows[0]['depends']=self.rows[1]['id']
        results=evaluate(self.rows)
        affected=[i for i in results if any(a['reason']=='Circular dependency' for a in i['issues'])]
        self.assertEqual(len(affected),3)
        self.assertEqual(len(affected[0]['impact']),2)
    def test_deadlines(self):
        today=dt.date(2027,1,1)
        for days,level in [(-1,2),(0,2),(1,1),(30,1),(31,0)]:
            r=sample(today)[4]
            r['expires']=(today+dt.timedelta(days=days)).isoformat()
            self.assertEqual(evaluate([r],today)[0]['level'],level)
    def test_check_window(self):
        for age,level in [(89,0),(90,1)]:
            r=self.rows[4]
            r['checked']=(dt.date.today()-dt.timedelta(days=age)).isoformat()
            self.assertEqual(evaluate([r])[0]['level'],level)
    def test_persistence(self):
        self.save()
        another=Store(self.root,readonly=True)
        self.addCleanup(another.db.close)
        self.assertEqual(another.read(),(1,self.rows))
        with self.assertRaises(ValueError):another.change({'op':'remove','revision':1,'value':self.rows[2]['id']})
    def test_conflict(self):
        self.save()
        with self.assertRaises(Conflict):self.save()
        with self.assertRaises(ValueError):self.save(1)
    def test_remove(self):
        self.save()
        with self.assertRaises(ValueError):self.store.change({'op':'remove','revision':1,'value':self.rows[0]['id']})
        self.store.change({'op':'remove','revision':1,'value':self.rows[3]['id']})
        self.assertEqual(len(self.store.read()[1]),7)
    def test_local(self):
        app=LocalServer(self.store)
        threading.Thread(target=app.serve_forever,daemon=True).start()
        self.addCleanup(app.server_close);self.addCleanup(app.shutdown)
        def request(headers,method='GET',path='/api/state',data=None):
            c=http.client.HTTPConnection(app.host,timeout=3)
            c.request(method,path,body=data,headers=headers)
            r=c.getresponse();r.read();c.close();return r.status
        h={'X-Session':app.key,'Origin':app.origin,'Content-Type':'application/json'}
        self.assertEqual(request({}),403)
        self.assertEqual(request(h),200)
        self.assertEqual(request(dict(h,Host='example.invalid')),403)
        self.assertEqual(request(dict(h,Origin='https://example.invalid'),'POST'),403)
        self.assertEqual(request(h,path='/api/other'),404)
        self.assertEqual(request(h,'POST',data='bad'),400)
        self.assertEqual(request(h,'POST',data=json.dumps({'op':'save','revision':0,'value':dict(self.rows[0],id='')})),200)
        self.assertEqual(request(h,path='/api/export'),200)
