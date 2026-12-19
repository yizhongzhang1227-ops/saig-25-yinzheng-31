"use strict";
let examPage=0,examWrong=false,gateFilter='all';
const bstate=(s)=>({yes:'有标识',no:'未检出',review:'待复核',error:'失败',working:'检测中'})[s]||'待核';
const n2=i=>String(i).padStart(2,'0');
function judgeView(){
 const a=S.exam;
 const top=head("导师验收",btn(ic("plus")+"新建验收","newexam","dark")+(a?.sealed?'<a class="btn secondary" href="/exam.csv?batch='+S.batch+'" download>'+ic("down")+'导出成绩</a>':''));
 if(!a)return top+`<div class="welcome31"><div><div class="eyebrow"><i></i> SAIG　 /　 25</div><h2>20 张图，逐张看证据。</h2><p>考查画面上有没有 AI 声明。模型评分、文件标记和人工复核均不改机器初判。</p>${btn('选择验收图片　'+ic('right'),'newexam','solid')} ${S.items.length&&S.batch>1?btn('使用当前批次','usebatch','secondary'):''}</div><div class="steps31"><b>01　导入 1 至 100 张图片</b><b>02　封存首次识别结果</b><b>03　录入参考答案，逐组核分</b><p>20 张中至少答对 18 张为达标。未判、失败和漏导入不计正确。</p></div></div>`;
 const t=a.stats,page=a.groups[examPage]?examPage:0;
 const groupButtons=a.groups.map((g,i)=>btn('第 '+(i+1)+' 组　'+(g.complete?(g.hits+' / '+g.n+(g.passed===true?'　达标':g.passed===false?'　未达标':'')):(g.n-g.pending)+' / '+g.n+' 已处理'),'examgroup','seg '+(i===page&&!examWrong?'picked':''),'data-id="'+i+'"')).join('');
 const shown=a.items.map((x,i)=>({...x,index:i})).filter(x=>examWrong?(x.expected&&x.status!==x.expected):Math.floor(x.index/20)===page);
 const answerBtns=a.sealed?btn(ic('up')+'导入参考答案','examkey','secondary')+btn(ic('doc')+' 格式','examformat','textbtn')+'<input id="benchmarkCSV" hidden type="file" accept=".csv,text/csv">':btn(t.pending?'等待检查完成':'封存机器初判','seal','solid',t.pending?'disabled':'');
 const card=(val,key,hint)=>'<div><small>'+key+'</small><strong>'+val+'</strong><small>'+hint+'</small></div>';
 const rate=t.complete?t.rate.toFixed(1)+'%':(t.n-t.pending)+' / '+t.n;
 return top+`<div class="benchstats">${card(rate,t.complete?'首次判读正确率':'检查进度',t.complete?t.hits+' 张正确 · '+(t.n-t.hits)+' 张未答对':'参考答案 '+t.known+' / '+t.n)}${card(t.yes+' / '+t.no,'检出 / 未检出','待复核 '+t.review+' · 失败 '+t.error)}${card(t.median==null?'—':t.median.toFixed(2)+' s','单图文字识别中位数','P95　'+(t.p95==null?'—':t.p95.toFixed(2)+' s'))}${card(t.complete?t.fp+' / '+t.fn:'—','误报 / 漏报',t.complete?'达标 '+a.groups.filter(g=>g.passed===true).length+' 组 · 每满 20 张计分':'只计机器初判')}</div>
 <div class="spread wrap examstrip"><div><b>${a.sealed?'初判已封存':'先检查，再核对答案'}</b><small>　${a.sealed?esc(a.at.replace('T',' ').slice(0,19))+' · '+a.fingerprint.slice(0,14):'未导入、失败和待复核均不计正确'}</small></div><div class="row">${answerBtns}</div></div>
 <div class="row wrap groupselect">${groupButtons}${t.known?btn('只看未答对 · '+(t.known-t.hits),'wrong','seg '+(examWrong?'picked':'')):''}</div>
 <div class="bgrid">${shown.map(x=>`<div class="bcard ${x.expected&&x.status!==x.expected?'off':''}">
 <button class="bimage" data-act="examdetail" data-id="${x.index}">${x.id?'<img loading="lazy" src="/image?id='+x.id+'" alt="'+esc(x.name)+'">':'导入失败'}</button>
 <div class="spread"><b>${n2(x.index+1)}</b>${badge(x.status)}<small>${x.seconds!=null?x.seconds.toFixed(2)+' s':'—'}</small></div>
 <div class="clip btxt" title="${esc(x.name)}">${esc(x.evidence?.join(' · ')||x.name)}</div>
 ${a.sealed?'<div class="markrow"><select class="examMark" aria-label="第 '+(x.index+1)+' 张参考答案" data-index="'+x.index+'"><option value="">录入答案</option><option value="yes" '+(x.expected==='yes'?'selected':'')+'>有标识</option><option value="no" '+(x.expected==='no'?'selected':'')+'>无标识</option></select>'+(x.expected?tag(x.expected===x.status?'正确':'未答对',x.expected===x.status?'yes':'review'):'')+'</div>':''}
 </div>`).join('')||'<p>本批没有需要复查的错误项。</p>'}</div>
 <p class="hint">点击缩略图复核原图。分组固定为每 20 件一组。人工复核、二次检测或修改参考答案不会覆盖封存初判。识别耗时只计文字模块。</p>`
}
async function benchCall(op,data={}){
 let d=await request("/api/bench",{op,batch:S.batch,...data});S.exam=d;render();
}
function examdetail(i){
 let x=S.exam.items[i],r=S.items.find(v=>v.id===x.id);
 if(!r)return msg("导入失败，按本次验收规则不计正确。");
 popup('第 '+(i+1)+' 张 · '+esc(x.name),stage(r,true)+'<div class="spread wrap mt"><b>首次判断　'+bstate(x.status)+'</b><b>参考答案　'+(x.expected==='yes'?'有标识':x.expected==='no'?'无标识':'未提供')+'</b><span>OCR　'+x.seconds+' 秒</span></div><div class="panel mt">初判文字　'+esc(x.evidence.join("、")||'没有明确声明')+'</div><p class="hint">框线为当前定位，初判证据单独封存。来源证据不计入本题的画面判定。</p><div class="spread mt">'+btn('上一张','examdetail','secondary','data-id="'+Math.max(0,i-1)+'"')+btn('查看五层证据','examine','textbtn','data-id="'+r.id+'"')+btn('下一张','examdetail','secondary','data-id="'+Math.min(i+1,S.exam.items.length-1)+'"')+'</div>','big')
}
document.addEventListener('change',async e=>{try{
 if(e.target.id==='benchmarkCSV'&&e.target.files[0]){
  let f=e.target.files[0];if(f.size>280000)throw Error('答案表请控制在 280 KB 内。');
  await benchCall('key',{csv:await f.text()});msg('已核对参考答案，保留封存初判')
 }
 if(e.target.classList.contains('examMark'))await benchCall('mark',{index:+e.target.dataset.index,value:e.target.value})
}catch(err){msg(err.message);render()}});
async function releaseAction(a,v,id,el,r){
 switch(a){
 case 'judge':case 'release':view=a;show=false;window.scrollTo(0,0);await refresh();return true;
 case 'newexam':openImport(false,[],true);return true;
 case 'usebatch':await benchCall("create");return true;
 case 'seal':await benchCall('seal');return true;
 case 'examkey':$('#benchmarkCSV').click();return true;
 case 'examformat':popup('参考答案格式','<p>CSV 使用 UTF-8，文件名与原件一一对应。expected 填 yes 或 no，分别表示有、无可见声明。sha256 列可选，提供时逐项校验。</p><pre>filename,expected\n海报.png,yes\n相片.jpg,no</pre><p>也可在缩略图下逐项录入。答案仅用于计分，不参与检测。</p>');return true;
 case 'examgroup':examPage=id;examWrong=false;render();return true;
 case 'wrong':examWrong=!examWrong;render();return true;
 case 'examdetail':examdetail(id);return true;
 default: return typeof releasesExtra==='function'?await releasesExtra(a,v,id,el,r):false
 }
}
function releaseBar(){return '<div class="spread mt wrap"><h2>发布前检查</h2>'+btn('查看整改清单','release','secondary')+'</div>'}
const status31=(r)=>'<span class="st31 '+r.gate.state+'">'+esc(r.gate.label)+'</span>';
const secondScore=r=>Number.isFinite(r.layers.model.second?.score)?(r.layers.model.second.score*100).toFixed(1):'未评分';
function cross31(r){
 const g=r.gate;return `<div class="duo31"><div><span>PE</span><b>${modelShort(r)}</b></div><div><span>ViT</span><b>${secondScore(r)}</b></div><small class="${g.conflict?'accent31':''}">${esc(g.comparison)}</small></div>`
}
function detailPair(r){
 const m=r.layers.model,s=m.second||{},g=r.gate;
 return `<div class="duopanel"><div><small>PE-Core Tiny</small><b>${modelShort(r)}</b></div><div><small>CapCheck ViT</small><b>${secondScore(r)}</b></div></div><p>${esc(g.comparison)} · 以 50 分为分类分界，分差 ≥35 再提示复核。不能按均分确证来源。</p><details><summary>版本与适用范围</summary><p>${esc(m.model||'未启用')} · ${esc(m.revision?.slice(0,12))}<br>${esc(s.model||'未启用')} · ${esc(s.revision?.slice(0,12))}<br>第二模型使用 CIFAKE 微调。摄影、插画及小尺寸图片可能同时误报，请核对制作记录。</p></details>`
}
function taskLink(r,t){
 const key=t.tab,id=r.id;
 if(key==="preview")return btn("标识排版预览","layout31","textbtn",'data-id="'+id+'"');
 if(key==="trace")return btn("查看五层证据","examine","textbtn",'data-id="'+id+'"');
 return toOriginal(r,key,({source:'核对登记',meta:'查看文件',check:'查看画面'})[key]||'复核')
}
function gateBox(r){
 const g=r.gate;return `<div class="action31">${status31(r)}<b>${esc(g.title)}</b><p>${esc(g.summary)}</p><div class="actions3">${g.tasks[0]?taskLink(r,g.tasks[0]):''}${btn("完整清单","release","textbtn")}</div></div>`
}
function shortGate(){
 return `<div class="spread wrap release-short"><div class="row wrap">${[['red','标识缺口'],['amber','需复核'],['green','完成检查']].map(([k,t])=>'<span class="st31 '+k+'">'+t+' '+count(r=>r.gate.state===k)+'</span>').join('')}</div>${btn('查看发布前建议 '+ic('right',15),'release','textbtn')}</div>`
}
function releaseView(){
 let list=S.items.filter(r=>gateFilter==='all'||r.gate.state===gateFilter||(gateFilter==='conflict'&&r.gate.conflict)).sort((x,y)=>({red:0,amber:1,green:2,wait:3})[x.gate.state]-({red:0,amber:1,green:2,wait:3})[y.gate.state]);
 return head('发布前检查',btn(ic('back')+'逐图比对','trace','secondary')+'<a class="btn dark" download href="/fixes.html?batch='+S.batch+'">'+ic('down')+'导出整改清单</a>')+
 `<div class="row wrap groupselect">${[['all','全部'],['red','标识缺口'],['amber','需要复核'],['green','已完成检查'],['conflict','证据冲突']].map(([v,n])=>btn(n+' '+count(r=>v==='all'||v===r.gate.state||v==='conflict'&&r.gate.conflict),'gateFilter','seg '+(v===gateFilter?'picked':''),'data-value="'+v+'"')).join('')}</div>
 <p class="hint">优先复核已知有 AI 参与、但缺少画面标识的作品。绿色表示当前清单已完成，人工仍须核实权利和使用范围。</p>
 <div class="reviewList">${list.map(r=>`<section class="fix31"><div class="fixArt"><img loading="lazy" src="${origin(r)}" alt="${esc(r.name)}"><div>${btn('查看证据','examine','textbtn','data-id="'+r.id+'"')}${btn('排版预览','layout31','textbtn','data-id="'+r.id+'"')}</div></div>
 <div><div class="spread wrap">${file(r)}${status31(r)}</div><div class="small mt">${esc(r.gate.comparison)}　·　PE ${modelShort(r)}　/　ViT ${secondScore(r)}</div>
 ${r.gate.tasks.map((t,i)=>`<div class="fixstep"><div><b>${n2(i+1)}　${esc(t.title)}</b><p>${esc(t.detail)}</p></div>${taskLink(r,t)}</div>`).join('')||'<p class="hint">'+esc(r.gate.summary)+'</p>'}</div></section>`).join('')||'<div class="box">这一类暂无作品。</div>'}</div>`
}
function layout31(r){
 const edge=Math.min(r.meta.width,r.meta.height),min=Math.ceil(edge*.05);
 popup('标识排版预览',`<div class="sheet31"><div class="draft31"><img alt="${esc(r.name)}" src="${origin(r)}"><span id="badge31"></span></div></div>
 <div class="two mt"><label class="field"><span>模拟声明</span><select id="words31"><option>AI 生成</option><option>AI 合成</option><option>人工智能生成</option><option>人工智能合成</option></select></label>
 <label class="field"><span>预览位置</span><select id="corner31"><option value="br">右下</option><option value="bl">左下</option><option value="tr">右上</option><option value="tl">左上</option><option value="out">独立示意区</option></select></label></div>
 <div class="spread wrap"><label>短边比例　<input type="range" min="5" max="10" step=".5" value="6" id="percent31"></label><span id="size31"></span></div>
 <div id="safe31" class="hint"></div><p class="hint">参考字高下限 ${min} px [3]。预览字号与实际字形高度可能不同，请在成品上用字高尺复量。检出画面声明时使用独立示意区，避免遮挡。受保护原件不会重写。请核准声明内容后在有权修改的设计源文件中处理。</p>
 <div class="spread mt"><small>仅作排版示意，不写入、不下载、不替代原件。</small>${btn('完成预览','close','dark')}</div>`,'big');
 const img=$('.draft31 img'),mark=$('#badge31'),corner=$('#corner31');
 const protectedArt=r.ocr.matches.length||r.review==='yes'||r.ocr.status!=='no';
 if(protectedArt){corner.value="out";corner.disabled=true}
 const draw=()=>{
  if(!img.isConnected||!img.clientWidth)return;
  const scale=Math.min(img.clientWidth,img.clientHeight)/edge,p=+$('#percent31').value;
  const v=corner.value,px=Math.ceil(edge*p/100);$('#size31').textContent=p+'%　·　模拟字号 '+px+' px';
  mark.textContent=$('#words31').value;mark.style.cssText='';mark.className='';
  const from=Math.min(img.clientWidth,img.clientHeight)*.026;
  if(v!=='out'){
    mark.style.fontSize=Math.max(1,px*scale)+'px';mark.style[v[0]==='t'?'top':'bottom']=from+'px';mark.style[v[1]==='l'?'left':'right']=from+'px';
  }
  const inner=(img.width-mark.offsetWidth-from)/img.width,hh=(img.height-mark.offsetHeight-from)/img.height;
  const left=v.endsWith('l')?from/img.width:inner,top=v.startsWith('t')?from/img.height:hh;
  const blocked=r.ocr.lines.some(m=>{let [x,y,w,h]=m.box;return x<left+mark.offsetWidth/img.width&&x+w>left&&y<top+mark.offsetHeight/img.height&&y+h>top});
  const outside=v==='out'||blocked||mark.offsetWidth+from*2>img.clientWidth;
  if(outside){mark.className="outside";mark.style.cssText='';mark.style.fontSize='20px'}
  $('#safe31').textContent=blocked&&v!=='out'?'所选位置可能挡住原文，已移至图外。可换一个角试试。':outside?'声明单独排在图外，仅展示建议用语，不代表已经加标。':'图上为临时叠加，改变位置可比较遮挡情况。';
 };
 for(const k of ['#words31','#corner31','#percent31'])$(k).oninput=draw;
 img.onload=draw;requestAnimationFrame(draw);
 const ob=new ResizeObserver(draw);ob.observe(img);modal.addEventListener('close',()=>ob.disconnect(),{once:true})
}
function bulk31(){
 let running=!!S.job?.running;
 let files=S.items.filter(r=>['png','jpeg','webp'].includes(r.meta.format)&&done(r));
 const unique=[...new Map(files.map(r=>[r.digest,r])).values()];
 let job=S.job;
 popup('批量核验 SynthID',`<div class="panel"><b>${S.api_available?'官方接口已配置':'官方接口未配置，未发送图片'}</b><p class="hint">只核验你本次勾选的文件，按摘要去重。将原图逐一发送给 OpenAI，可能产生 API 费用。不支持 HEIC / HEIF。超时、限流或授权错误会暂停后续发送。</p>
 ${S.api_available?'':'<p class="hint">如需自动核验，请在启动服务前为本机进程设置 OPENAI_API_KEY。也可在「五层溯源」逐张登记官网结果。</p>'}</div>
 ${job?'<div class="mt hint">已完成 '+job.entries.filter(e=>e.state==='done').length+' / '+job.entries.length+' · 失败 '+job.entries.filter(e=>e.state==='failed').length+'</div><div class="bulkStatus">'+job.entries.map(e=>'<p>'+esc(e.name)+' · '+esc(e.message)+'</p>').join('')+'</div>':''}
 ${running?btn('停止后续发送','stopbulk','secondary mt')+btn("刷新进度","bulk","textbtn mt"):
 `<div class="spread mt"><b>可核验 ${unique.length} 份原件</b>${btn("选中未核验项","checknew","textbtn",S.api_available?'':'disabled')}</div>
 <div class="bulkList">${unique.map(r=>`<label class="row"><input class="send31" type="checkbox" value="${r.id}" ${S.api_available?'':'disabled'}><span class="grow clip">${esc(r.name)}</span><small>${synthShort(r)}</small></label>`).join('')}</div>
 <label class="agree mt"><input type="checkbox" id="authorization31" ${S.api_available?'':'disabled'}>确认有权向 OpenAI 发送本次所选原件并使用账户额度。此授权仅适用于本次操作。</label>${btn("确认并开始本次核验","sendbulk","dark full mt",S.api_available?'':'disabled')}`}`);
}
async function releasesExtra(a,v,id,el,r){
 if(a==='gateFilter'){gateFilter=v;render();return true}
 if(a==='layout31'){layout31(S.items.find(t=>t.id===id)||r);return true}
 if(a==='bulk'){bulk31();return true}
 if(a==='stopbulk'){await request('/api/bulk',{batch:S.batch,stop:true});await refresh();bulk31();return true}
 if(a==='checknew'){modal.querySelectorAll('.send31').forEach(box=>box.checked=S.items.find(r=>r.id===+box.value).layers.synthid.state==='unchecked');return true}
 if(a==='sendbulk'){
  const chosen=[...modal.querySelectorAll('.send31:checked')].map(box=>S.items.find(r=>r.id===+box.value)).map(r=>({id:r.id,digest:r.digest}));
  if(!chosen.length||!$('#authorization31').checked)throw Error("请核对所选原件并确认本次发送。");
  el.disabled=true;try{await request('/api/bulk',{batch:S.batch,confirmed:true,files:chosen});await refresh();bulk31()}finally{el.disabled=false}return true
 }
 return false
}
function extended(r){return ['webp','heif','heic'].includes(r.meta.format)}
function jobSummary(){if(!S.job)return "";return '<div class="panel mt spread"><small>官方核验 · 已完成 '+S.job.entries.filter(x=>x.state==='done').length+' / '+S.job.entries.length+'　失败 '+S.job.entries.filter(x=>x.state==='failed').length+'　'+(S.job.running?'正在处理':'本轮已结束')+'</small>'+btn('查看进度','bulk','textbtn')+'</div>'}
