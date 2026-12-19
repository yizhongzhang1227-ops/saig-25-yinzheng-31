"""A separate first-pass scorecard. The OCR worker never receives reference answers."""
import csv,io,json,hashlib,time,math
from pathlib import Path
from datetime import datetime
from statistics import median

def need(ok,s):
    if not ok:raise ValueError(s)
def ts():return datetime.now().astimezone().isoformat(timespec='milliseconds')
def code_id():
    root=Path(__file__).parent
    return hashlib.sha256(b''.join((root/n).read_bytes() for n in ('ocr.py','ocr.swift'))).hexdigest()
ENGINE=code_id()
def init(c):
    c.executescript("""
    CREATE TABLE IF NOT EXISTS initial31(work_id INTEGER PRIMARY KEY,record TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS panel31(batch INTEGER PRIMARY KEY, roster TEXT, seal TEXT, answers TEXT, marked TEXT);
    """)
def capture(c,i,result,took):
    status=result.get('status','error')
    if status not in ('yes','no','error','review'):status='error'
    fields={'status':status,'seconds':round(took,3),'finished':ts(),'engine':ENGINE,'evidence':[str(m.get('text',''))[:190] for m in result.get('matches',[])[:5]]}
    c.execute('INSERT OR IGNORE INTO initial31 VALUES(?,?)',(i,json.dumps(fields,ensure_ascii=False)))
def calc(rows):
    n=len(rows)
    keys=[('yes','yes','tp'),('no','no','tn'),('yes','no','fn'),('no','yes','fp')]
    stats={k:sum(x['expected']==a and x['status']==b for x in rows) for a,b,k in keys}
    hits=stats['tp']+stats['tn']
    known=sum(x['expected'] in ('yes','no') for x in rows)
    stats.update(n=n,hits=hits,known=known,complete=bool(n and known==n),
                 rate=round(100*hits/n,1) if n and known==n else None,
                 yes=sum(x['status']=='yes' for x in rows),no=sum(x['status']=='no' for x in rows),
                 review=sum(x['status']=='review' for x in rows),error=sum(x['status']=='error' for x in rows),
                 pending=sum(x['status']=='working' for x in rows),
                 passed=hits>=18 if known==n==20 else None)
    times=[r['seconds'] for r in rows if r.get('seconds') is not None]
    stats['median']=round(median(times),3) if times else None
    stats['p95']=sorted(times)[math.ceil(len(times)*.95)-1] if times else None
    return stats
def get(c,bid):
    row=c.execute('SELECT * FROM panel31 WHERE batch=?',(bid,)).fetchone()
    if not row:return None
    seal=json.loads(row['seal']) if row['seal'] else None
    answers=json.loads(row['answers'] or '{}')
    if seal:rows=seal['rows']
    else:
        initial={r[0]:json.loads(r[1]) for r in c.execute('SELECT i.work_id,i.record FROM initial31 i JOIN works w ON w.id=i.work_id WHERE w.batch=?',(bid,))}
        rows=[]
        for x in json.loads(row['roster']):
            d={**x,**initial.get(x['id'],{'status':'error' if not x['id'] else 'working','seconds':None,'evidence':[]})}
            rows.append(d)
    for i,x in enumerate(rows):x['expected']=answers.get(str(i),'')
    return {'sealed':bool(seal),'at':seal['at'] if seal else '','fingerprint':seal['fingerprint'] if seal else '',
            'items':rows,'stats':calc(rows),'marked':row['marked'],'groups':[calc(rows[i:i+20]) for i in range(0,len(rows),20)]}
def action(c,data):
    bid=int(data['batch']);op=data['op']
    c.execute("BEGIN IMMEDIATE")
    need(c.execute("SELECT 1 FROM batches WHERE id=?",(bid,)).fetchone(),'批次不存在')
    if op=='create':
        need(not c.execute('SELECT 1 FROM panel31 WHERE batch=?',(bid,)).fetchone(),'该批次已有验收单')
        works=[dict(r) for r in c.execute('SELECT id,name,digest FROM works WHERE batch=? ORDER BY id',(bid,))]
        supplied=data.get('order',works)
        need(type(supplied) is list and 0<len(supplied)<=100,'请选择 1 至 100 个文件')
        idx=0;chosen=[]
        for r in supplied:
            need(type(r) is dict,'清单无效')
            if r.get('id'):
                need(idx<len(works) and works[idx]['id']==r['id'],'请按批次导入次序核对文件')
                chosen.append(works[idx]);idx+=1
            else:
                chosen.append(dict(id=0,name=str(r.get('name','未导入文件'))[:180],digest=''))
        need(idx==len(works),'验收清单不能省略已导入的文件')
        need(c.execute('SELECT count(*) FROM works w LEFT JOIN initial31 i ON w.id=i.work_id WHERE batch=? AND w.ocr IS NOT NULL AND i.record IS NULL',(bid,)).fetchone()[0]==0,'旧批次缺少初判记录，请新建验收批次重新导入。')
        c.execute('INSERT INTO panel31(batch,roster) VALUES (?,?)',(bid,json.dumps(chosen)))
    elif op=='seal':
        d=get(c,bid);need(d,'请先建立验收单')
        if not d['sealed']:
            need(not d['stats']['pending'],'请等待所有图片完成检查')
            rows=d['items']
            for r in rows:r.pop('expected',None)
            blob=json.dumps(rows,ensure_ascii=False,separators=(',',':'),sort_keys=True).encode()
            c.execute('UPDATE panel31 SET seal=? WHERE batch=?',(json.dumps({'at':ts(),'rows':rows,'fingerprint':hashlib.sha256(blob).hexdigest()}),bid))
    elif op in ('key','mark'):
        d=get(c,bid);need(d and d['sealed'],'须先封存机器初判，再录入参考答案')
        rows=d['items']
        if op=='key':
            key=list(csv.DictReader(io.StringIO(data['csv'].lstrip('\ufeff'))))
            need(len(key)==len(rows),'参考答案行数与验收数量不同')
            names={item.get('filename'):item for item in key}
            need(len(names)==len(key) and len(set(r['name'] for r in rows))==len(rows),'文件名有重复，请改用逐项录入')
            for r in rows:
                k=names.get(r['name'])
                need(k and k.get('expected') in ('yes','no'),'需 filename、expected 两列，按文件名填写 yes/no')
                if k.get('sha256') and r['id']:need(k['sha256']==r['digest'],'图片摘要与答案不一致')
                r['expected']=k['expected']
        else:
            i=data.get('index');v=data.get('value')
            need(type(i) is int and 0<=i<len(rows) and v in ('yes','no',''),'答案无效')
            rows[i]['expected']=v
        answers={str(i):x['expected'] for i,x in enumerate(rows)}
        c.execute('UPDATE panel31 SET answers=?,marked=? WHERE batch=?',(json.dumps(answers),ts(),bid))
    else:raise ValueError('未知验收操作')
    return get(c,bid)
def sheet(d):
    need(d and d['sealed'],'请先封存机器结果')
    buf=io.StringIO();w=csv.writer(buf,quoting=csv.QUOTE_ALL)
    w.writerow(['序号','分组','filename','sha256','机器初判','expected','一致','OCR用时秒','文字证据','识别器摘要','初判封存摘要'])
    def safe(v):
        t=str(v)
        return "'"+t if t.lstrip().startswith(('=','+','-','@','＝','＋','－','＠')) else t
    for i,r in enumerate(d['items']):
        w.writerow([i+1,i//20+1,safe(r['name']),r['digest'],r['status'],r['expected'],('是' if r['status']==r['expected'] else '否') if r['expected'] else '待核',r.get('seconds'),safe(' / '.join(r['evidence'])),r.get('engine'),d['fingerprint']])
    return buf.getvalue().encode('utf-8-sig')
