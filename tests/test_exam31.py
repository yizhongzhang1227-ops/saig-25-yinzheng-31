import unittest,sqlite3,hashlib,csv,io
import bench

class Exam(unittest.TestCase):
    def setUp(self):
        c=sqlite3.connect(':memory:');c.row_factory=sqlite3.Row;self.c=c
        c.executescript("""CREATE TABLE batches (id INTEGER,name TEXT);
        INSERT INTO batches VALUES(8,'临时批次');
        CREATE TABLE works(id INTEGER,name TEXT,digest TEXT,batch INTEGER,ocr TEXT);
        INSERT INTO works VALUES(1,'a1.jpg','ab',8,'{}');INSERT INTO works VALUES(2,'b2.png','cd',8,NULL);""")
        bench.init(c)
        bench.capture(c,1,{'status':'yes','matches':[{'text':'=evidence'}]},.1)
        c.commit()
        self.addCleanup(c.close)
    def act(self,op,**kw):
        with self.c:return bench.action(self.c,dict(batch=8,op=op,**kw))
    def second(self):
        with self.c:bench.capture(self.c,2,{'status':'no'},.25)
    def test_before_seal(self):
        self.act('create')
        with self.assertRaises(ValueError):self.act('seal')
        with self.assertRaises(ValueError):self.act('key',csv='filename,expected\na1.jpg,yes\nb2.png,no')
    def test_immutable_on_recheck(self):
        self.second();self.act('create');a=self.act('seal')
        with self.c:bench.capture(self.c,1,{'status':'no'},3.0)
        b=self.act('mark',index=0,value='yes')
        self.assertEqual(a['fingerprint'],b['fingerprint'])
        self.assertEqual(b['items'][0]['status'],'yes')
        self.assertEqual(b['stats']['hits'],1)
        self.assertIsNone(b['stats']['rate'])
    def test_invalid_key(self):
        self.second();self.act('create');self.act('seal')
        for key in ('filename,expected\na1.jpg,yes','filename,expected,sha256\na1.jpg,yes,Z\nb2.png,no,Y','filename,expected\na1.jpg,yes\na1.jpg,yes'):
            with self.assertRaises(ValueError):self.act('key',csv=key)
        result=self.act('key',csv='filename,expected\nb2.png,no\na1.jpg,yes\n')
        self.assertEqual(result['stats']['hits'],2)
        self.assertIn("'=evidence",bench.sheet(result).decode('utf-8-sig'))
    def test_denominator(self):
        self.second()
        self.act('create',order=[dict(id=1),dict(id=0,name='bad.gif'),dict(id=2)])
        self.act('seal')
        score=self.act('key',csv='filename,expected\na1.jpg,yes\nbad.gif,yes\nb2.png,no')['stats']
        self.assertEqual((score['hits'],score['n'],score['error'],score['rate']),(2,3,1,66.7))
    def test_threshold(self):
        sample=[{'expected':'no','status':'no'} for _ in range(20)]
        sample[0]['status']='error';sample[1]['status']='review'
        self.assertEqual(bench.calc(sample)['passed'],True)
        sample[2]['status']='yes'
        self.assertEqual(bench.calc(sample)['passed'],False)
        self.assertEqual(bench.calc(sample)['fp'],1)
