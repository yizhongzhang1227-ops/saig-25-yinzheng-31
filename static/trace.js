"use strict";
let traceTable = true;
const valLabels = {
  trusted: "签名可信",
  untrusted: "签名未受信",
  invalid: "凭证异常",
  not_found: "未发现凭证",
  error: "检查失败",
  unavailable: "组件未就绪",
  pending: "检查中",
  detected: "已检出",
  not_detected: "未检出",
  unchecked: "未核验",
  scored: "已评分",
};
const isCertAI = (r) =>
  r.layers.certificate.state === "trusted" && ["generated", "edited"].includes(r.layers.certificate.creation);
function signatureShort(r) {
  const c = r.layers.certificate;
  return isCertAI(r)
    ? c.creation === "generated"
      ? "可信 AI 生成"
      : "可信 AI 编辑"
    : valLabels[c.state] || "待核对";
}
function modelShort(r) {
  let m = r.layers.model;
  return Number.isFinite(m.score) ? (m.score * 100).toFixed(1) : valLabels[m.state] || "未评分";
}
function synthShort(r) {
  return "SynthID " + (valLabels[r.layers.synthid.state] || "待查");
}
function xmpShort(r) {
  const m = r.meta;
  return m.records.length
    ? m.state === "present"
      ? "已读到声明"
      : "有记录待核"
    : m.state === "invalid"
      ? "读取异常"
      : "未读到声明";
}
function traceHelp() {
  return `<div class="notes tracehelp"><div class="panel"><b>3.1　/　五层溯源</b><p>第一层回答有没有可见声明。来源判断优先看可信签名，再对照水印和制作记录。分数不参与显式判断，不构成侵权结论。</p></div>
 <h3>检查依据</h3>
 <p>[1] 画面文字 · Apple Vision Revision 3。<br>[3][4] 文件声明 · GB 45438 与 TC260 图片指南。<br>
 [5] <a href="https://github.com/contentauth/c2pa-python" target="_blank" rel="noreferrer">C2PA Python 0.39.2</a> · c2pa-rs 0.92.9。使用固定的官方信任列表快照，不在线查询吊销状态；可信记录仅证明签名与当前文件绑定。<br>
 [6] <a href="https://github.com/ShieldMnt/invisible-watermark" target="_blank" rel="noreferrer">dwtDct 固定水印</a> · 本机只核对 SD V1 和 SDXL 两种公开标记，压缩后可能漏检。<br>
 [7] <a href="https://openai.com/research/verify/" target="_blank" rel="noreferrer">OpenAI Verify</a> · SynthID 另行核验，官网结果人工登记和官方 API 分开标注。未核验不会计入阴性，命中只说明支持的工具参与过处理。<br>
 [8] <a href="https://huggingface.co/Deckard618/imdet" target="_blank" rel="noreferrer">Deckard618/imdet · PE-Core Tiny</a> · ONNX，权重 87cf796d2ca7，0 至 100 是生成类分数，50 为两类输出分界。中心裁切可能遗漏边缘，旧摄影、海报与插画均可能误报。详细版本及模型卡见 README。<br>[9] <a href="https://huggingface.co/onnx-community/ai-image-detection-ONNX" target="_blank" rel="noreferrer">CapCheck ViT-B/16</a> · CIFAKE 微调，量化 ONNX，和第一模型分开评分。出现分歧时优先核对原始凭证。</p></div>`;
}
function traceJump(r) {
  return btn(
    "五层溯源　" + esc(r.layers.verdict.title) + ic("right", 14),
    "examine",
    "tracejump",
    'data-id="' + r.id + '"',
  );
}
function traceSummary() {
  return `<div class="overview3"><div><b>${count(isCertAI)}</b><span>可信 AI 生成或编辑签名</span></div><div><b>${count((r) => isCertAI(r) && verdict(r) !== "yes")}</b><span>其中未确认画面标识</span></div><div><b>${count((r) => r.layers.synthid.state === "detected")}<small> / ${count((r) => ["detected", "not_detected"].includes(r.layers.synthid.state))} 已核验</small></b><span>SynthID 检出</span></div><div><b>${count(r=>r.gate.conflict)}</b><span>需关注的证据冲突</span></div></div>`;
}
function meter(r) {
  const s = r.layers.model.score;
  if (!Number.isFinite(s)) return "<small>" + esc(modelShort(r)) + "</small>";
  return (
    '<div class="modelval"><b>' +
    modelShort(r) +
    '</b><i><u style="width:' +
    Math.min(100, s * 100) +
    '%"></u></i></div>'
  );
}
function hintLabel(r) {
  let v = r.layers.verdict;
  if (!done(r)) return tag("检查中", "working");
  if (v.alert && isCertAI(r)) return tag("需核画面标识", "review");
  if (v.kind === "unknown" && r.layers.model.score >= 0.5) return tag("高分待核", "review");
  return tag(esc(v.title), isCertAI(r) ? "yes" : v.kind === "conflict" ? "review" : "");
}
function traceLine(r, index) {
  let c = r.layers.certificate,
    w = r.layers.watermark,
    s = r.layers.synthid,
    subject = c.signer || c.tool || "";
  let source = s.via === "api" ? "官方 API" : s.via === "web" ? "官网登记" : "可选核验";
  return `<div class="trrow">
 <button data-act="examine" data-id="${r.id}" class="ident"><img loading="lazy" src="${origin(r)}" alt=""><span><small>NO. ${String(index + 1).padStart(2, "0")}　·　${fmt(r)}</small><b class="clip" title="${esc(r.name)}">${esc(r.name.replace(/\.[^.]+$/, ""))}</b></span></button>
 <div data-key="画面文字">${badge(verdict(r))}<small>${r.ocr.matches.length ? esc(r.ocr.matches.length + " 处文字线索") : "原件画面"}</small></div>
 <div data-key="国内声明"><b>${esc(xmpShort(r))}</b><small>${r.meta.writable ? "原件保留" : "原件只读"}</small></div>
 <div data-key="内容凭证"><b class="${isCertAI(r) ? "positiveText" : ""}">${esc(signatureShort(r))}</b><small>${esc(subject || "C2PA")}</small></div>
 <div data-key="像素水印"><button class="signalBtn" data-act="provider" data-id="${r.id}">${esc(synthShort(r))} ${ic("right", 13)}</button><small>SD ${w.marker || valLabels[w.state]} · ${source}</small></div>
 <div data-key="生成倾向分">${cross31(r)}</div>
 <div data-key="复核">${btn(status31(r) + ic("right", 15), "examine", "rowopen", 'data-id="' + r.id + '"')}</div>
 </div>`;
}
function traceView() {
  if (!active()) selected = S.items[0]?.id || 0;
  const r = active();
  return `<section class="tracedesk">${head("五层溯源", btn("批量核验水印","bulk","secondary")+btn("整改清单","release","secondary")+bookButton() + exportLink("json", "导出证据", "dark"))}
 ${
   !r
     ? '<div class="box">请导入图片后开始检查。</div>'
     : traceTable
       ? traceSummary()+shortGate()+jobSummary()+
         `
 <div class="trace-head spread wrap"><div><h2>逐图比对 <small>　${S.items.length} 件原件</small></h2></div><div class="row wrap"><span class="small">默认本机检查 · SynthID 另行核验</span>${btn(ic("refresh") + " 刷新", "refresh", "secondary short")}</div></div>
 <div class="evidenceGrid"><div class="trrow trh">${["作品", "01　显式标识", "02　国内声明", "03　内容凭证", "04　隐形水印", "05　双模型", "发布前检查"].map((s) => "<span>" + s + "</span>").join("")}</div>${S.items.map(traceLine).join("")}</div>
 <div class="explain3"><b>如何读这张表</b><span>可信签名可追溯到文件中的生成或编辑声明。没有声明时，模型分数只能提示复核。高分不能证明是 AI 生成，低分也不能证明实拍。</span></div>
 <p class="hint">本地 SD 仅核对两种固定标记。PE 为 PE-Core Tiny，ViT 为 CapCheck。点击 SynthID 一栏可查看或登记核验详情，官网登记按文件摘要匹配。国内声明只指文件中可读取的 AIGC 字段。</p>`
       : detailTrace(r)
 }</section>`;
}
function row3(n, k, status, text, action = "", note = "") {
  return `<section class="proofrow"><span class="order3">${n}</span><div class="cell3"><div class="spread wrap"><h3>${k}</h3>${status}</div><p>${esc(text)}</p>${note}${action ? '<div class="actions3">' + action + "</div>" : ""}</div></section>`;
}
function toOriginal(r, key, title) {
  return btn(
    title + ic("right", 13),
    "inspectGuide",
    "textbtn",
    'data-value="' + key + '" data-id="' + r.id + '"',
  );
}
function detailTrace(r) {
 const g=r.gate;
  const { certificate: c, synthid: s, model: m, watermark: w, verdict: v } = r.layers;
  const src = r.materials[0];
  let credit = src
    ? '<p class="worknote"><b>来源登记</b>　' +
      esc(src.kind) +
      " · " +
      esc(src.owner || src.material) +
      "<br>" +
      esc(src.note || src.source) +
      "</p>"
    : "";
  const step = S.items.indexOf(r);
  const both = Number.isFinite(m.score) && m.score >= 0.5 && !isCertAI(r);
  const hint = both
    ? "缺少可信 AI 生成或编辑签名。请先核对拍摄时间、原片或生成记录，留意模型误报。"
    : "分数仅供人工复核，不是生成概率或版权结论。";
  const lines = [c.signer, c.tool, c.tool_version].filter(Boolean).join(" · ");
  const fields =
    c.state === "trusted"
      ? `<details><summary>查看签名字段</summary>${asJSON({ 签名主体: c.signer, 签发者: c.issuer, 动作: c.action, 来源类型: c.source_type, 工具: c.tool, 工具标记: c.tool_version, 时间戳信任: c.timestamp_trusted === true ? "可信" : "未确认", 验证回执: c.codes })}</details>`
      : "";
  const tn = s.via === "web" ? "官网人工登记" : s.via === "api" ? "官方 API" : "未发送";
  return `<div class="spread wrap subtop">${btn(ic("back") + " 返回逐图比对", "trace", "secondary short")}<div class="row">${icon("back", "leftTrace", "上一张")}<span class="small">${step + 1} / ${S.items.length}</span>${icon("right", "rightTrace", "下一张")}</div></div>
 <div class="trsplit">
 <div class="trart"><div class="paper3"><h2 class="clip">${esc(r.name)}</h2><div class="small">${px(r)}　·　${size(r.size)}　·　点击放大 ${extended(r)?" · 只读预览":""}</div>${stage(r)}<div class="stamp3 ${v.alert ? "hasissue" : ""}"><small>来源复核　/　${r.layers.state === "partial" ? "部分检查未完成" : "按当前证据"}</small><h2>${esc(v.title)}</h2><p>${esc(v.detail)}</p></div>${gateBox(r)}${credit}
 <div class="spread mt">${toOriginal(r, "source", "核对来源")}${btn("排版预览","layout31","textbtn",'data-id="'+r.id+'"')}${btn("问印证", "guide", "textbtn")}${btn(ic("refresh", 13) + "重新检查", "rescan", "textbtn", done(r) ? "" : "disabled")}</div>
 <details class="mt"><summary>原件摘要及本机检查时间</summary><pre>${r.digest}\n${esc(r.layers.ts)}</pre></details></div></div>
 <div class="paper3 evidenceDetail">
 ${row3("01", "画面上的文字", badge(verdict(r)), r.ocr.matches.length ? "识别原文　" + r.ocr.matches.map((t) => "「" + t.text + "」").join("、") : r.ocr.reason, toOriginal(r, "check", "定位与复核"))}
 ${row3("02", "国内 AIGC 声明", tag(esc(xmpShort(r)), r.meta.records.length ? "yes" : ""), r.meta.message, toOriginal(r, "meta", "查看原件与副本"))}
 ${row3("03", "C2PA 内容凭证 [5]", tag(esc(signatureShort(r)), c.state === "trusted" ? "yes" : ""), [lines, c.message].filter(Boolean).join("。"), "", fields)}
 ${row3("04", "隐形水印 [6][7]", tag(esc(synthShort(r)), s.state === "detected" ? "yes" : ""), "SD V1 / SDXL　" + (w.marker || valLabels[w.state]) + "。SynthID　" + tn + (s.via ? " · " + s.checked_at.slice(0, 16).replace("T", " ") : "，需单独核验。"), btn(s.via ? "核验记录" : "核验 SynthID", "provider", "textbtn", 'data-id="' + r.id + '"') + (s.proof ? btn("查看官网截图", "proof3", "textbtn", 'data-id="' + r.id + '"') : ""))}
 ${row3("05","双模型交叉核对 [8][9]",tag(esc(g.comparison),g.conflict?"review":""),"分数用于筛选，不能确证创作方式。","",detailPair(r))}
 </div></div>`;
}
function providerPanel(r) {
  const s = r.layers.synthid;
  popup(
    "核验 SynthID",
    `<div class="activeimg"><img src="${origin(r)}" alt=""><div><b>${esc(r.name)}</b><div class="mono small">SHA-256 · ${r.digest.slice(0, 20)}…</div></div></div>
 ${s.via ? `<div class="panel mt"><b>${esc(synthShort(r))} · ${s.via === "web" ? "官网人工登记" : "官方 API"}</b><p class="hint">${esc(s.checked_at)} · 按 SHA-256 匹配当前文件。官网截图仅是人工记录，非签名凭证。</p><div class="actions3">${s.proof ? btn("查看官网截图", "proof3", "textbtn", 'data-id="' + r.id + '"') : ""}${btn("撤销该摘要的引用", "unref", "textbtn", 'data-id="' + r.id + '"')}</div></div>` : ""}
 <div class="notes"><h3>在官网查看，再登记结果</h3><p>打开 <a href="https://openai.com/research/verify/" target="_blank" rel="noreferrer">OpenAI Verify ↗</a>，选择同一份原件并展开「查看详情」。单独阅读 SynthID 一项。打开链接不会自动发送文件。</p></div>
 <form id="providerForm" class="mt" data-id="${r.id}"><label class="field"><span>官网水印结论</span><select name="outcome" required><option value="">请选择已核实的结果</option><option value="detected">检测到 SynthID</option><option value="not_detected">未检测到 SynthID</option></select></label>
 <label class="field"><span>附上官网结果截图（PNG，最多 3 MiB，可选）</span><input type="file" name="proof" accept="image/png"></label>
 <label class="agree"><input type="checkbox" required><span>我已核对原图及官网详情。仅保存到本机，结果将关联到同一文件的其他副本。</span></label>
 <button class="dark mt full" type="submit">保存官网记录</button></form>
 <details class="mt"><summary>单张调用官方 API　·　${S.api_available ? "已配置" : "未配置"}</summary><p class="hint">联网请求会将当前图片完整发送到 OpenAI。不会发送台账或其他图片。该功能需在本机启动前设置 OPENAI_API_KEY，费用与权限以账号为准。</p>${btn("确认发送这张原图", "sendcheck", "solid mt", 'data-id="' + r.id + '" ' + (S.api_available ? "" : "disabled"))}</details>`,
  );
}
async function saveProvider(form) {
  let r = S.items.find((t) => t.id === +form.dataset.id);
  const f = form.elements.proof.files[0];
  let proof = "";
  if (f) {
    if (f.size > 3145728) throw Error("截图超过 3 MiB");
    proof = await new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result.split(",")[1]);
      reader.onerror = () => reject(Error("无法读取截图"));
      reader.readAsDataURL(f);
    });
  }
  await request("/api/provider", {
    digest: r.digest,
    id: r.id,
    via: "web",
    confirmed: true,
    state: form.elements.outcome.value,
    proof,
  });
  modal.close();
  await refresh();
  msg("官网核验记录已按原件摘要保存");
}
async function traceAction(a, v, id, el, r) {
  switch (a) {
    case "trace":
      view = "trace";
      traceTable = true;
      show = false;
      window.scrollTo(0, 0);
      await refresh();
      return true;
    case "examine":
      modal.close();
      selected = id;
      view = "trace";
      traceTable = false;
      show = false;
      render();
      window.scrollTo(0, 0);
      return true;
    case "leftTrace":
    case "rightTrace":
      selected =
        S.items[(S.items.indexOf(r) + (a === "leftTrace" ? -1 : 1) + S.items.length) % S.items.length].id;
      render();
      window.scrollTo(0, 0);
      return true;
    case "provider":
      providerPanel(S.items.find((t) => t.id === id));
      return true;
    case "proof3": {
      const t = S.items.find((o) => o.id === id);
      popup(
        "OpenAI Verify · " + esc(t.name),
        '<img class="webproof" alt="官网核验截图" src="/proof?id=' +
          id +
          "&v=" +
          t.layers.synthid.proof +
          '"><p class="hint">官网实测截图 · 人工关联，非实时接口返回。时间以核验记录为准。</p>',
        "lens",
      );
      return true;
    }
    case "unref":
    case "sendcheck": {
      const t = S.items.find((o) => o.id === id);
      el.disabled = true;
      try {
        await request("/api/provider", {
          id,
          digest: t.digest,
          via: a === "unref" ? "clear" : "api",
          consent: a === "sendcheck",
        });
        modal.close();
        await refresh();
        msg("已更新核验记录");
      } finally {
        el.disabled = false;
      }
      return true;
    }
    default:
      return false;
  }
}
