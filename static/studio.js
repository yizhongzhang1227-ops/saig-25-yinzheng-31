"use strict";
const covers = [["江上落日", "测试图集", "印证", "打开模拟作品，核对可见文字与文件声明。"], ["轮渡慢行", "测试图集", "印证", "打开模拟作品，核对可见文字与文件声明。"], ["江城夜场", "测试图集", "印证", "打开模拟作品，核对可见文字与文件声明。"], ["沿江骑行", "测试图集", "印证", "打开模拟作品，核对可见文字与文件声明。"], ["窗边的猫", "测试图集", "印证", "打开模拟作品，核对可见文字与文件声明。"], ["东湖菱角", "测试图集", "印证", "打开模拟作品，核对可见文字与文件声明。"]];
function bookButton() {
  return btn(
    '<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"><path d="M3 4q5-2 9 1q4-3 9-1v15q-5-2-9 1q-4-3-9-1Zm9 1v15"/></svg>导出审稿册',
    "book",
    "secondary",
  );
}
function landing() {
  const recent = S.groups.find((g) => g.id === S.batch);
  const n = count(done),
    auto = count((r) => r.ocr.status === "yes");
  return `<section class="hero">
  <div class="paper-art"></div>
  <div class="story">
   <div class="eyebrow"><i></i> 武汉 · 江岸 <span>/</span> YINZHENG　3.1</div>
   <h1>每一张图，<br>都有<em>来处。</em></h1>
   <p>查标识，验签名，核对图片的生成来源。</p>
   <div class="heroActions">${btn(ic("up", 19) + "导入图片自查", "import", "solid")}${btn("试用武汉样稿 " + ic("right"), "gallery", "secondary")}</div>
   <div class="localtip">${ic("lock", 14)} 默认本机检查　·　支持 PNG、JPEG、WebP、HEIC</div>
  </div>
  <span class="credit">AI 生成插画</span>
 </section>
 <div class="activeBand">
   <div class="currentRow">
    <div class="stack">${S.items
      .slice(0, 3)
      .reverse()
      .map((r) => '<img alt="" src="' + origin(r) + '">')
      .join("")}</div>
    <div class="job"><small>当前批次</small><b class="clip">${esc(recent?.name)}</b></div>
    <div class="currentMetrics"><div><b>${n}<small> / ${S.items.length}</small></b><small>已处理</small></div><div><b>${auto}</b><small>检出显式标识</small></div><div><b>${count(registered)}</b><small>已登记来源</small></div></div>
    ${btn("五层溯源 " + ic("right", 16), "trace", "continue")}
   </div>
 </div>
 <section class="collection" id="collection">
  <div class="spread wrap"><div><div class="eyebrow"><i></i> WUHAN　 /　 COLLECTION</div><h2>武汉文创样稿</h2></div>
   ${btn("打开 20 张对照图 " + ic("right"), "sampleSet", "secondary")}</div>
  <p>选一件印证模拟作品，看看画面文字和文件记录能告诉你什么。</p>
  <div class="prints">${covers.map(([name, place, source, tip], i) => `<button class="print" data-act="gallery" data-id="${i}"><div class="matte"><img loading="lazy" src="/art?n=${i}" alt="${place}"></div><div class="caption"><div><small>0${i + 1}　/　${source} · ${place}</small><b>${name}</b></div><span>${ic("right", 21)}</span></div><p>${tip}</p></button>`).join("")}</div>
  <div class="fineprint">样稿与登记用于本机演示，图中的标注仍需逐项核对。另有 20 张独立测试图，可查看每张的预设答案。</div>
 </section>
 <footer class="brandfoot"><b>印证　/　文创审稿室</b>${btn("使用说明与模型引用 " + ic("right"), "help", "textbtn")}</footer>`;
}
function advicePane(r) {
  const a = r.advice;
  if (!a) return "<p>请刷新以载入检查结果。</p>";
  return `<div class="spread"><h3>${esc(a.title)}</h3>${btn("问印证 " + ic("right", 13), "guide", "textbtn")}</div><p>${esc(a.summary)}</p>
 <div class="tasks">${a.tasks.map(t=>taskLink(r,t)).join("")}</div>
 ${a.checks.map((t) => '<div class="adcheck"><div class="spread"><b>' + esc(t.name) + "</b>" + tag({ ok: "已核对", review: "需复核", missing: "待补", unknown: "待确认" }[t.state], t.state === "ok" ? "yes" : t.state === "unknown" ? "" : "review") + "</div><p>" + esc(t.detail) + "</p></div>").join("")}
 <div class="rulerEntry">${btn("打开字高尺", "rulerStart", "textbtn")}<p>${measureNote(r)}</p></div><p>以上是编辑提示，不代表版权认证或发布许可。</p>`;
}
function evidenceLinks(r) {
  const a = r.advice;
  if (!a) return "";
  return (
    '<div class="spread glance">' +
    btn("审稿建议 · " + esc(a.title) + " " + ic("right", 13), "tab", "textbtn", 'data-value="advice"') +
    (r.ocr.matches.length
      ? btn(ic("zoom", 13) + " 放大 " + r.ocr.matches.length + " 处", "zoom", "textbtn")
      : "") +
    "</div>"
  );
}
function queuePanel() {
  let list = S.items.filter((r) => r.advice?.tasks?.length);
  if (!list.length) return "";
  return `<div class="box priorities mt"><div class="spread"><h3>逐件处理　<small>${list.length} 件有建议</small></h3>${btn("问印证 " + ic("right", 15), "guide", "textbtn")}</div><div class="priority-list">${list.map((r) => `<button data-act="gotoWork" data-id="${r.id}"><img src="${origin(r)}" alt=""><span><b class="clip">${esc(r.name)}</b><small>${esc(r.advice.title)}</small></span>${ic("right", 14)}</button>`).join("")}</div></div>`;
}
function bookPanel() {
  if (!S.items.length) throw Error("请先导入图片。");
  if (count((r) => !done(r))) throw Error("识别进行中，请稍后导出。");
  const total = S.items.reduce((a, r) => a + r.size, 0),
    limit = total > 64 * 1024 * 1024;
  popup(
    "导出审稿册",
    `<div class="bookcover"><div><span>印证　 /　 ${S.items.length} 件作品</span><h2>图文审稿册</h2><p>${esc(S.groups.find((g) => g.id === S.batch)?.name)}</p></div></div>
 <div class="notes"><h3>一份可离线打开的 HTML 文档</h3><p>按作品查阅初判、复核、隐式字段和素材登记。支持筛选与打印。两种版本均含文件名、识别文字及登记资料，分享前请核对权限。</p></div>
 <div class="panel mt">${limit ? "原件共 " + size(total) + "，超过含图版的 64 MiB 上限，请改选无图版或分批。" : "含图版会把原始图片和已有元数据一起放入文件中，原件共 " + size(total) + "。无图版只保留文字记录。"}</div>
 <div class="row mt wrap">${btn("下载无图版", "downloadBook", "secondary")}${btn(ic("down") + "下载含图版", "downloadBook", "dark", 'data-value="photos" ' + (limit ? "disabled" : ""))}</div>`,
  );
}
async function downloadBook(el, photos) {
  const batch = S.batch;
  const label = el.innerHTML;
  el.disabled = true;
  el.textContent = "正在整理…";
  try {
    const resp = await fetch("/api/folio", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-Desk": token },
      body: JSON.stringify({ batch, photos }),
    });
    if (!resp.ok) throw Error((await resp.json()).error);
    let url = URL.createObjectURL(await resp.blob()),
      a = document.createElement("a");
    a.href = url;
    a.download =
      "印证-" + (photos ? "图文" : "无图") + "审稿册-" + (batch === -25 ? "武汉样稿" : batch) + ".html";
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 50000);
    if (modal.contains(el)) {
      modal.close();
      msg("已生成审稿册，下载后可离线打开");
      await refresh();
    }
  } finally {
    el.disabled = false;
    el.innerHTML = label;
  }
}
let measureMode = false,
  edges = [];
function loupe(r, focus = false) {
  measureMode = false;
  edges = [];
  popup(
    esc(r.name),
    `<div class="optic"><div class="glass"><img alt="${esc(r.name)}" src="${origin(r)}">${r.ocr.matches.map((m) => `<span class="bound" style="left:${m.box[0] * 100}%;top:${m.box[1] * 100}%;width:${m.box[2] * 100}%;height:${m.box[3] * 100}%"></span>`).join("")}</div></div>
 <div class="spread wrap mt"><div class="choices">${["适应", "2×", "4×", "原尺寸"].map((t, i) => btn(t, "scale", "secondary short", 'data-value="' + i + '"')).join("")}</div>
 ${btn("隐藏定位框", "marks", "textbtn")}</div>
 <div class="rulebar"><div class="choices">${btn("字高尺", "ruler", "dark short")}${btn("重新量", "again", "secondary short", "hidden")}${btn("保存测量", "measure", "solid short", "hidden")}</div><div id="measureTip" class="hint">${measureNote(r) || "可在原图上点选文字的上、下沿，测量字高。"}</div></div>
 <div class="choices mt">${r.ocr.matches.map((m, i) => btn(i + 1 + " · " + esc(m.text), "target", "secondary short", 'data-id="' + i + '"')).join("")}</div>
 <p class="hint">点击识别原文，跳转到它在图中的位置。可拖动画面查看细节，定位框不会写入原件。</p>`,
    "lens",
  );
  modal.dataset.target = r.id;
  let optic = $(".optic"),
    img = $(".glass img"),
    start = null;
  img.draggable = false;
  const fitOnLoad = () => {
    if (optic.isConnected) scaleImage(0, focus ? r.ocr.matches[0] : null);
  };
  if (img.complete && img.naturalWidth) fitOnLoad();
  else img.onload = fitOnLoad;
  optic.querySelector(".glass").onclick = (e) => {
    if (!measureMode) return;
    const b = e.currentTarget.getBoundingClientRect();
    if (edges.length === 2) edges = [];
    edges.push(Math.min(1, Math.max(0, (e.clientY - b.top) / b.height)));
    edges.sort((a, b) => a - b);
    drawMeasure(r);
  };
  optic.onpointerdown = (e) => {
    if (measureMode || e.pointerType !== "mouse") return;
    start = [e.clientX, e.clientY, optic.scrollLeft, optic.scrollTop];
    optic.setPointerCapture(e.pointerId);
  };
  optic.onpointermove = (e) => {
    if (start) {
      optic.scrollLeft = start[2] - e.clientX + start[0];
      optic.scrollTop = start[3] - e.clientY + start[1];
    }
  };
  optic.onlostpointercapture = () => {
    start = null;
  };
}
function scaleImage(k, match) {
  const el = $(".optic"),
    g = $(".glass"),
    img = $(".glass img");
  if (!img?.naturalWidth) return;
  const nw = img.naturalWidth,
    nh = img.naturalHeight,
    fit = Math.min((el.clientWidth - 2) / nw, (el.clientHeight - 2) / nh, 1);
  const box = match?.box || [0, 0, 1, 1];
  const factor = match
    ? Math.max(
        fit,
        Math.min(5, (el.clientWidth * 0.78) / (box[2] * nw), (el.clientHeight * 0.6) / (box[3] * nh)),
      )
    : [fit, fit * 2, fit * 4, 1][k];
  g.style.width = nw * factor + "px";
  g.style.height = nh * factor + "px";
  el.scrollLeft = (box[0] + box[2] / 2) * nw * factor - el.clientWidth / 2;
  el.scrollTop = (box[1] + box[3] / 2) * nh * factor - el.clientHeight / 2;
  modal
    .querySelectorAll("[data-act=scale]")
    .forEach((b) => b.classList.toggle("chosen", !match && +b.dataset.value === k));
}
let guideItem = 0;
const guideKey = "saig.yinzheng.guide.v1";
const canGuide = document.querySelector('meta[name="guide-mode"]')?.content === "saig";
let useGuide = canGuide;
try {
  if (localStorage.getItem(guideKey) === "local") useGuide = false;
} catch { /* Keep the choice in memory. */ }

async function addNextStep(entry, topic, stage) {
  const note = document.createElement("div");
  note.className = "guideStep";
  note.textContent = "正在选择下一步…";
  entry.querySelector(".reply").append(note);
  try {
    const result = await request("/api/guide-next", {topic, stage});
    note.textContent = (result.mode === "model" ? "SAIG 建议" : "通道暂不可用 · 本机建议") + "　" + result.step;
  } catch {
    note.textContent = "建议服务暂不可用，请按上方本机结果检查。";
  }
  const log = entry.parentElement;
  if (log && entry.isConnected && entry === log.lastElementChild) log.scrollTop = log.scrollHeight;
}

function openGuide(r) {
  const item = r || S.items.find((x) => x.advice?.tasks.length) || S.items[0];
  guideItem = item?.id || 0;
  popup(
    "问印证",
    `<div class="guidebody">
 <label class="guideMode small">下一步建议
   <select id="guideMode" aria-label="下一步建议" ${canGuide ? "" : "disabled"}>
     <option value="saig" ${useGuide ? "selected" : ""}>SAIG · DeepSeek 1214</option>
     <option value="local" ${!useGuide ? "selected" : ""}>仅本机</option>
   </select>
 </label>
 ${item ? '<label class="row guideFocus"><img src="' + origin(item) + '" alt=""><select id="guideWork" aria-label="选择作品">' + S.items.map((t) => '<option value="' + t.id + '" ' + (t.id === item.id ? "selected" : "") + ">" + esc(t.name) + "</option>").join("") + "</select></label>" : ""}
 <div class="guideLog" aria-live="polite"></div>
 <div class="choices">${["先查哪几张？", "这张还缺什么？", "标识够大吗？", "可以商用吗？", "文件里写了什么？"].map((s, i) => btn(s, "prompt", "secondary short", 'data-id="' + i + '"')).join("")}</div>
 <form id="guideform" class="row mt"><input type="text" name="question" placeholder="问画面标识、授权或读回方法" maxlength="180" autocomplete="off" required><button class="dark" type="submit">提问</button></form>
 <p class="hint" id="guideNotice"></p></div>`,
    "guidebox",
  );
  if (item) $("#guideWork").onchange = (e) => openGuide(S.items.find((t) => t.id === +e.target.value));
  const mode = $("#guideMode");
  const notice = () => {
    $("#guideNotice").textContent = useGuide
      ? "提问时仅发送问题类别和检查进度。DeepSeek V4.1 Flash 1214 [9] 只选下一步，证据由本机判读。"
      : (canGuide ? "仅本机处理。" : "未连接赛事模型，已使用本机规则。") + "图片、问题和资料不外发。";
  };
  mode.onchange = () => {
    useGuide = canGuide && mode.value === "saig";
    try { localStorage.setItem(guideKey, mode.value); } catch { /* Session only. */ }
    notice();
  };
  notice();
  askGuide("", true);
}
function askGuide(q, initial = false) {
  const r = S.items.find((t) => t.id === guideItem),
    log = $(".guideLog");
  if (!log) return;
  let answer = "",
    actions = "",
    topic = "",
    a = r?.advice;
  const jump = (tab, label) =>
    btn(
      label + " " + ic("right", 14),
      "inspectGuide",
      "textbtn",
      'data-value="' + tab + '" data-id="' + guideItem + '"',
    );
  const hints = (ids) => ids.map((i) => a.checks[i].detail).join("\n");
  const priority = S.items
    .filter((x) => x.advice?.tasks.length)
    .sort(
      (x, y) =>
        +mismatch(y) - +mismatch(x) ||
        +(y.ocr.status === "error") - +(x.ocr.status === "error") ||
        y.advice.tasks.length - x.advice.tasks.length,
    );
  if (!r) {
    answer = "这个批次还没有作品，请先导入图片。";
    actions = btn("导入图片", "guideImport", "textbtn");
  } else if (/合成|模型|来源判断|是.*AI|签名|凭证|水印|synthid|打分|生成的|造假|真的/i.test(q)) {
    topic = "evidence";
    answer =
      r.layers.verdict.title +
      "。" +
      r.layers.verdict.detail +
      "\n" +
      signatureShort(r) +
      " · " +
      synthShort(r) +
      " · 两个模型的生成倾向分 " +
      modelShort(r) + " / "+secondScore(r)+" · "+r.gate.comparison+
      "。分数不代表概率。";
    actions = btn("查看五层依据 " + ic("right", 14), "examine", "textbtn", 'data-id="' + guideItem + '"');
  } else if (initial) {
    answer = "这张作品建议先做的一件事是「" + a.title + "」。\n" + a.summary;
    actions = jump("advice", "查看六项检查");
  } else if (/先查|优先|哪几|哪些|多少|全批|所有|统计/.test(q)) {
    topic = "batch";
    answer =
      "本批 " +
      S.items.length +
      " 件，" +
      count(mismatch) +
      " 件有文件声明但尚未确认可见标识，" +
      count(risk) +
      " 件需要核对来源或许可。" +
      (priority.length ? "建议从这里开始。" : "");
    actions = priority
      .slice(0, 3)
      .map((t) =>
        btn(
          esc(t.name) + " · " + esc(t.advice.title),
          "inspectGuide",
          "textbtn",
          'data-value="advice" data-id="' + t.id + '"',
        ),
      )
      .join("");
  } else if (/缺|怎么做|建议|如何做|改进|下一步|能发|发布|要改/.test(q)) {
    topic = "next";
    answer = a.tasks.map((t, i) => i + 1 + "　" + t.title + "。" + t.detail).join("\n") || a.summary;
    actions = jump("advice", "打开审稿建议");
  } else if (/授权|来[源处]|商用|版权|侵权|许可|凭证|权利/.test(q)) {
    topic = "rights";
    answer = hints([5]) + "\n标识不能证明版权。请比对作者、使用范围、许可期限和授权凭证。";
    actions = jump("source", "核对素材来源");
  } else if (/隐式|副本|元数据|编号|读回|文件|写入/.test(q)) {
    topic = "file";
    const record = r.meta.records[0];
    answer =
      hints([3, 4]) +
      (record
        ? "\n原件提供者为 " +
          (record.ContentProducer || "未提供") +
          "，制作编号为 " +
          (record.ProduceID || "未提供") +
          "。"
        : "") +
      "\n仅制作方授权的首次声明可写入新副本。下载后可重新导入核对。";
    actions = jump("meta", "查看文件字段");
  } else if (/标识|字高|清晰|小字|多大|够大|大小|位置|文字|角标|生成|显式|水印|AI/i.test(q)) {
    topic = "label";
    answer =
      (measureNote(r) ? measureNote(r) + "\n" : "") +
      (r.ocr.matches.length
        ? "识别原文为「" + r.ocr.matches.map((m) => m.text).join("」「") + "」。\n"
        : "") +
      hints([0, 1, 2]) +
      "\n文字识别无法判断图片的真实创作过程。";
    actions = jump("check", "查看识别位置");
  } else if (/导出|审稿册|下载|台账/.test(q)) {
    topic = "export";
    answer = "审稿册可选含图或无图，两者都带登记信息。想在表格软件中继续编辑，请到「来源台账」导出 CSV。";
    actions = btn("生成审稿册", "book", "textbtn");
  } else {
    answer =
      "我能结合当前作品检查画面、文件标识和授权材料。试着问「字够大吗」「这张还缺什么」或「可以商用吗」。";
  }
  const entry = document.createElement("div");
  entry.innerHTML =
    (q ? '<div class="myq">' + esc(q) + "</div>" : "") +
    '<div class="reply">' +
    esc(answer) +
    '<div class="replies">' +
    actions +
    "</div></div>";
  log.append(entry);
  if (useGuide && topic && !initial) {
    const stage = !done(r) ? "pending" : r.ocr.status === "error" ? "error"
      : r.ocr.status === "review" ? "review" : "ready";
    addNextStep(entry, topic, stage);
  }
  log.scrollTop = log.scrollHeight;
  $("#guideform").reset();
}
async function studioAction(a, v, id, el, r) {
  switch (a) {
    case "sampleSet":
    case "gallery": {
      view = "home";
      selected = 0;
      filter = "all";
      show = false;
      tab = "check";
      if (a === "gallery") await request("/api/gallery", {});
      await refresh(a === "gallery" ? -25 : 1);
      if (a === "gallery" && S.items[id || 0]) {
        selected = S.items[id || 0].id;
        show = true;
        render();
      }
      window.scrollTo(0, 0);
      break;
    }
    case "guide":
      openGuide(r);
      break;
    case "prompt":
      askGuide(el.textContent);
      break;
    case "guideImport":
      modal.close();
      openImport();
      break;
    case "gotoWork":
    case "inspectGuide":
      modal.close();
      view = "home";
      filter = "all";
      tab = v || "advice";
      selected = id;
      show = true;
      render();
      window.scrollTo(0, 0);
      if ($(".side")) $(".side").scrollTop = 0;
      break;
    case "book":
      bookPanel();
      break;
    case "downloadBook":
      await downloadBook(el, v === "photos");
      break;
    case "scale":
      scaleImage(+v);
      break;
    case "ruler":
      measureMode = !measureMode;
      edges = [];
      drawMeasure(S.items.find((t) => t.id === +modal.dataset.target));
      break;
    case "again":
      edges = [];
      drawMeasure(r);
      break;
    case "measure": {
      const target = +modal.dataset.target;
      const source = S.items.find((t) => t.id === target);
      if (!measureMode || edges.length !== 2 || !source) throw Error("请先在画面上点选文字上下沿");
      const height = pictureHeight(source);
      await request("/api/measure", { id: target, height, top: edges[0], bottom: edges[1] });
      await refresh();
      if (modal.open && $(".optic")) {
        measureMode = false;
        edges = [];
        drawMeasure(S.items.find((t) => t.id === target));
      }
      break;
    }
    case "marks":
      el.textContent = $(".glass").classList.toggle("clearMarks") ? "显示定位框" : "隐藏定位框";
      break;
    case "rulerStart":
      loupe(r, true);
      measureMode = true;
      drawMeasure(r);
      break;
    case "target":
      scaleImage(0, S.items.find((t) => t.id === +modal.dataset.target).ocr.matches[id]);
      break;
    default:
      return false;
  }
  return true;
}
function pictureHeight(r) {
 if(extended(r)&&r.meta.orientation)return [5,6,7,8].includes(+r.meta.orientation)?r.meta.width:r.meta.height;
  const img = $(".glass img");
  if (!img?.naturalWidth) return r.meta.height;
  const h = img.naturalHeight,
    w = img.naturalWidth;
  return Math.abs(h / w - r.meta.width / r.meta.height) < Math.abs(h / w - r.meta.height / r.meta.width)
    ? r.meta.width
    : r.meta.height;
}
function measureNote(r) {
  const m = r?.measure;
  return m ? "已存人工估测 " + m.px + " px，短边 5% 的参考下限为 " + m.threshold + " px。" : "";
}
function drawMeasure(r) {
  const g = $(".glass"),
    optic = $(".optic");
  if (!g || !r) return;
  g.querySelectorAll(".rulermark").forEach((m) => m.remove());
  optic.classList.toggle("measuring", measureMode);
  $("[data-act=ruler]").textContent = measureMode ? "退出测量" : "字高尺";
  $("[data-act=again]").hidden = !measureMode || !edges.length;
  const size = pictureHeight(r),
    th = Math.ceil(0.05 * Math.min(r.meta.width, r.meta.height)),
    px = Math.round((edges[1] - edges[0]) * size);
  $("[data-act=measure]").hidden = !measureMode || !(px >= 1);
  if (!measureMode) {
    $("#measureTip").textContent = measureNote(r) || "可在原图上点选文字的上、下沿，测量字高。";
    return;
  }
  for (let n of edges) {
    const d = document.createElement("div");
    d.className = "rulermark";
    d.style.top = n * 100 + "%";
    g.appendChild(d);
  }
  $("#measureTip").textContent =
    edges.length === 0
      ? "放大后点击一个字的顶部，再点底部。仅生成辅助线，原图不变。"
      : edges.length === 1
        ? "再点同一个字的另一端。"
        : px > 0
          ? "估测 " +
            px +
            " px · 参考下限 " +
            th +
            " px · " +
            (px < th ? "建议放大标识后再核。" : "仍需核对清晰度。")
          : "两条线重叠，请重新量。";
}
