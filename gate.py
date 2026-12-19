"""Editorial triage for 3.1. Never infer copyright ownership or overwrite machine labels."""
import math
import json
import csv,io
from html import escape as e

def compare(model):
    scores=[m.get('score') for m in [model,model.get('second') or {}] if m and m.get('state')=='scored']
    scores=[s for s in scores if type(s) in (float,int) and math.isfinite(s) and 0<=s<=1]
    if len(scores)<2:return 'single' if scores else 'none'
    first,second=scores
    if (first>=0.5)!=(second>=0.5):return 'split'
    if abs(first-second)>=0.35:return 'spread'
    return 'high' if first>=0.5 else 'low'

AGREEMENT={'single':'仅一个模型可用','none':'未获得评分','split':'两个模型方向不同','spread':'两项分数差距较大','high':'均偏生成类','low':'均偏非生成类'}
STATUS={'red':'标识缺口','amber':'需要复核','green':'已完成检查','wait':'检查中'}
def evaluate(r):
    l=r['layers'];c=l['certificate'];m=l['model'];w=l['watermark'];s=l['synthid']
    meta=r['meta']; materials=r.get('materials') or []; obj=r['ocr']; o=r.get('review') or obj['status']
    dual=compare(m); reasons=[]; indicators=[]
    def add(priority,tab,title,detail):
        reasons.append({'priority':priority,'tab':tab,'title':title,'detail':detail})
    trusted=c['state']=='trusted' and c.get('creation') in ('generated','edited')
    marked=w.get('state')=='detected' or s.get('state')=='detected'
    notes=any(x.get('kind')=='AI 生成' for x in materials)
    domestic=bool(meta['records']); declared=any(x.get('Label')=='1' for x in meta['records'] if isinstance(x,dict))
    affirmative=trusted or declared or notes
    if trusted:indicators.append('可信创建签名' if c.get('creation')=='generated' else '可信编辑签名')
    if s.get('state')=='detected':indicators.append('SynthID 记录')
    if w.get('state')=='detected':indicators.append('SD 固定标记')
    if domestic:indicators.append('文件声明')
    if notes:indicators.append('台账中的 AI 素材')
    if obj['status']=='working' or l['state']=='pending':
        return {'state':'wait','label':STATUS['wait'],'agreement':dual,'comparison':AGREEMENT[dual],'title':'正在检查','summary':'等本机检查完成后再核对。','tasks':[],'conflict':False}
    gap=(o=='no' and (trusted or declared) and obj['status']!='error')
    if obj['status']=='error':
        add(1,'check','重新检查图像','文字识别未完成。请核实原件完整性后重试，不计为无标识。')
    elif gap:
        add(1,'preview','补核画面标识','、'.join(indicators)+'提供了生成或编辑线索，画面未确认可见声明。请向制作方确认并预览提示位置。')
    elif (marked or domestic or notes) and o!='yes':
        add(5,'check','核查画面与文件差异','有来源线索，但画面未确认声明。请区分成品和单项素材。请核对原始制作记录和成品。')
    if c['state']=='untrusted':add(4,'trace','核对签名方','文件带有签名，但当前信任列表未能确认签名证书。请核对制作方记录，不自动判为伪造。')
    if c['state']=='invalid':
        add(2,'trace','核验异常签名','原件的签名或绑定异常。请向提供方索取未经改写的原件及制作资料。')
    if any(x.get('license')=='未获授权' for x in materials):
        add(3,'source','暂停使用未授权素材','请取得许可或更换素材，保留授权凭证。')
    if r.get('review') and r['review']!=obj['status']:
        add(4,'check','人工与机器判断不同','复查原图，记录分歧。自动成绩仍采用封存的机器初判。')
    measure=r.get('measure')
    if o=='yes' and obj['status']!='error':
        if measure and measure['px']<measure['threshold']:
            gap=True
            add(2,'preview','检查标识字高',f"手量约 {measure['px']} px，低于参考值 {measure['threshold']} px。请在最终尺寸复量，必要时调整排版。")
        if obj.get('matches'):
            for z in r['advice']['checks'][:3]:
                if z['state'] in ('review','missing') and not (measure and '字高' in z['name']):
                    add(6,'check','复核'+z['name'],z['detail'])
    elif o=='review':add(5,'check','确认疑似字样','只有部分证据。查看识别框和上下文，人工确认是否为生成声明。')
    high=any((x.get('score') or 0)>=.5 for x in [m,m.get("second") or {}])
    mixed=dual in ('split','spread')
    photo=any(x.get('kind') in ('图库素材','自摄照片') for x in materials)
    conflict=mixed or (high and photo and not affirmative) or (trusted and dual=='low') or c['state']=='invalid'
    if mixed or (trusted and dual=='low'):
        add(4,'trace','交叉核对鉴别结果','模型输出存在分歧，或与签名证据不同。保留各分数，先查原始文件及提供方记录。')
    if high and photo and not affirmative:
        add(3,'source','摄影记录与评分冲突','台账登记为摄影或图库素材，至少一个模型偏向生成类。请对照拍摄日期、原始出处和授权，勿直接认定 AI 生成。')
    elif high and not affirmative and not marked and o!='yes' and not mixed:
        add(7,'trace','核实模型提示','缺乏可信来源凭证，模型倾向生成类。检查创作过程，避免把高分当成定论。')
    if (affirmative or o=='yes' or marked) and not domestic and not r.get('output'):
        detail='向制作方核对原始声明。'
        if meta['writable'] and r.get("batch")!=-25:detail+='仅获授权的首次声明可在新副本写入并复验。'
        else:detail+='原件只读，请保留签名与已有元数据，由制作方提供带声明版本。'
        add(8,'meta','核对国内文件声明',detail)
    if (o=='yes' or declared) and not trusted and not notes:
        add(10,'source','确认声明来自哪件素材','可见声明或文件标识不能替代授权，请把具体素材及制作方登记到台账。')
    if l['state'] in ('partial','error'):
        add(8,'trace','检查未完成的层级','核对文件格式和本机组件。缺少结果不能视为未检出。')
    if meta['format'] in ('webp','heic','heif'):
        add(9,'meta','保留原格式文件','扩展格式只读，部分声明和签名可能无法核实。不要用浏览器预览图代替原件。')
    if not materials:
        add(10,'source','登记素材来源','按照片、字体和插画逐项填写提供方、出处、用途与许可凭证。')
    else:
        for j,x in enumerate(materials,1):
            if x.get('license') in ('待核实','未获授权','') or any(not x.get(f) for f in ['owner','source','proof','scope']):
                add(9,'source','补齐授权依据',f"第 {j} 项「{x.get('material') or '未命名'}」的许可或凭证信息仍不完整。请核对权利人、期限、范围和凭据。")
                break
    src=next((q for q in r['advice']['checks'] if q['name']=='来源与授权'),None)
    if src and src.get('state')!='ok' and not any(x['tab']=='source' and x['priority']<=9 for x in reasons):
        add(9,'source','补齐素材凭证',src['detail'])
    if dual=='single':add(11,'trace','补充交叉核验','只有一项分类器评分。请检查第二模型或根据可靠来源进行人工复核。')
    reasons.sort(key=lambda t:t['priority'])
    status='red' if gap else 'amber' if reasons else 'green'
    default={'title':'已完成当前检查','detail':'未发现当前规则能定位的待补项。请按适用情形履行平台声明和授权核实。'}
    lead=(reasons or [default])[0]
    return dict(state=status,label=STATUS[status],title=lead['title'],summary=lead['detail'],tasks=reasons,
                agreement=dual,comparison=AGREEMENT[dual],conflict=conflict)

def report(rows,name):
    out=[]
    for j,r in enumerate(rows,1):
        g=r['gate']
        steps=''.join('<li><b>'+e(t['title'])+'</b>　'+e(t['detail'])+'</li>' for t in g['tasks']) or '<li>'+e(g['summary'])+'</li>'
        out.append(f'<article><small>{j:02} / {e(g["label"])} · {e(g["comparison"])}</small><h2>{e(r["name"])}</h2><code>SHA-256　{r["digest"]}</code><ol>{steps}</ol><p>复核人　____________　　　复核日期　____________</p></article>')
    counts='　 ·　'.join(f'{v} {sum(r["gate"]["state"]==k for r in rows)} 件' for k,v in STATUS.items())
    return ("""<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'"><title>印证 3.1 · 整改清单</title><style>body{background:#f5f2e7;color:#193f37;font:15px/1.7 system-ui;margin:0 auto;padding:34px 5%;max-width:850px}h1,h2{font-family:'Songti SC',serif;line-height:1.4}article{break-inside:avoid;background:white;border-top:3px solid #135240;border-radius:10px;padding:17px 25px;margin:22px auto}p{color:#576c62}small{color:#af341d;font-weight:bold}code{font-size:11px;overflow-wrap:anywhere}h2{margin:5px 0;overflow-wrap:anywhere}li{padding:5px 0;overflow-wrap:anywhere}ol{padding-left:20px}@media print{body{background:white;font-size:12px}article{border:1px solid #ccc}}</style><b>印证　 /　 发布前复核　 3.1</b><h1>"""+e(name)+' · 整改清单</h1><strong>'+counts+'</strong><p>核对画面与文件证据，按优先级处理。仅为编辑自查，不构成权属或合规认证。原件未改写。</p>'+''.join(out)+'</html>').encode()
