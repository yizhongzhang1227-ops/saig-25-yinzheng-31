"""One explicitly selected, ephemeral queue per batch. Never resumes on restart."""
import os,threading,time,copy
import layers
_LOCK=threading.RLock()
_JOBS={}
def status(batch):
    with _LOCK:
        job=_JOBS.get(batch)
        return copy.deepcopy(job) if job else None
def start(db,audit,d):
    if not os.environ.get('OPENAI_API_KEY','').strip():raise ValueError('未配置 OpenAI 密钥，未发送文件。可逐件登记官网结果。')
    if d.get('confirmed') is not True:raise ValueError('请核对并确认这次所选的原件。')
    batch=d.get('batch'); selected=d.get('files')
    if type(batch) is not int or type(selected) is not list or not 1<=len(selected)<=100:raise ValueError('请先选择本批次原件')
    entries=[];seen=set()
    with db() as c:
        for x in selected:
            if type(x) is not dict or type(x.get('id')) is not int:raise ValueError('文件编号无效')
            row=c.execute('SELECT digest,name,meta FROM works WHERE id=? AND batch=?',(x['id'],batch)).fetchone()
            import json
            if not row or row['digest']!=x.get('digest') or json.loads(row['meta'])['format'] not in ('png','jpeg','webp'):
                raise ValueError('文件不匹配或格式不受支持。未提交。')
            if row['digest'] not in seen:
                entries.append(dict(id=x['id'],digest=row['digest'],name=row['name'],state='pending',message='等待核验'))
                seen.add(row['digest'])
    with _LOCK:
        if any(j['running'] for j in _JOBS.values()):raise ValueError('已有进行中的任务，请等本轮完成。')
        job=dict(batch=batch,entries=entries,running=True,cancel=False)
        _JOBS[batch]=job
    threading.Thread(target=_run,args=(db,audit,job),daemon=True).start()
    return status(batch)
def stop(batch):
    with _LOCK:
        if batch in _JOBS:_JOBS[batch]['cancel']=True
    return status(batch)
def _run(db,audit,job):
    try:
        for entry in job['entries']:
            with _LOCK:
                if job['cancel']:
                    entry.update(state='cancelled',message='已停止，未发送')
                    continue
                entry.update(state='running',message='在向官方接口核验')
            try:
                layers.provider(db,audit,dict(id=entry['id'],digest=entry['digest'],via='api',consent=True))
            except Exception as exc:
                msg=str(exc)[:150] if isinstance(exc,ValueError) else '官方核验失败，未获得有效结果'
                with _LOCK:
                    entry.update(state='failed',message=msg)
                    if any(x in msg for x in ('401','402','403','429','超时','密钥','OPENAI_API_KEY')):job['cancel']=True
                with db() as c:audit(c,job['batch'],'核验未完成',entry['name']+' · 未覆盖旧记录')
            else:
                with _LOCK:entry.update(state='done',message='已保存官方结果')
            time.sleep(.12)
    finally:
        with _LOCK:job['running']=False
