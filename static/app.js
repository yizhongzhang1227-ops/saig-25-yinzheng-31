"use strict";
/* A native select keeps keyboard, screen reader and mobile picker behavior. */
(() => {
  const root = document.documentElement;
  const key = "saig.yinzheng.appearance.v1";
  const scheme = matchMedia("(prefers-color-scheme: dark)");
  const modes = ["system", "light", "dark", "native"];
  const meta = document.querySelector('meta[name="theme-color"]');
  const initial = meta?.content;
  let choice = "native";
  function read() {
    try {
      return localStorage.getItem(key);
    } catch {
      return choice;
    }
  }
  function apply(value) {
    choice = modes.includes(value) ? value : "native";
    const effective = choice === "system" ? (scheme.matches ? "dark" : "light") : choice;
    if (effective === "native") root.removeAttribute("data-ui");
    else root.dataset.ui = effective;
    if (meta) meta.content = effective === "native" ? initial : effective === "dark" ? "#121416" : "#ffffff";
    document.querySelectorAll("ui-appearance select").forEach((el) => {
      el.value = choice;
      el.title = el.getAttribute("aria-label") + " · " + el.selectedOptions[0].text;
    });
  }
  function populate(host) {
    const en = root.lang.startsWith("en");
    const label = en ? "Appearance" : "外观";
    const titles = en
      ? ["System", "Light", "Dark", "Original"]
      : ["跟随系统", "浅色（白）", "深色（黑）", "原生风格"];
    const select = document.createElement("select");
    select.setAttribute("aria-label", label);
    modes.forEach((value, i) => select.add(new Option(titles[i], value)));
    select.value = choice;
    select.title = label + " · " + select.selectedOptions[0].text;
    select.addEventListener("change", () => {
      apply(select.value);
      try {
        localStorage.setItem(key, choice);
      } catch {
        /* tab-only */
      }
    });
    host.replaceChildren(en ? "Theme" : label, select);
  }
  apply(read());
  customElements.define(
    "ui-appearance",
    class extends HTMLElement {
      connectedCallback() {
        populate(this);
      }
    },
  );
  new MutationObserver(() => document.querySelectorAll("ui-appearance").forEach(populate)).observe(root, {
    attributes: true,
    attributeFilter: ["lang"],
  });
  const sync = () => {
    if (choice === "system") apply(choice);
  };
  if (scheme.addEventListener) scheme.addEventListener("change", sync);
  else scheme.addListener(sync);
  addEventListener("storage", (e) => {
    if (e.key === key || e.key === null) apply(read());
  });
  addEventListener("pageshow", (e) => {
    if (e.persisted) apply(read());
  });
})();

const $ = (s) => document.querySelector(s),
  main = $("#main"),
  modal = $("#modal"),
  picker = $("#picker");
const token = $("meta[name=desk]").content;
const icons = {
  up: "M12 16V3m-5 5 5-5 5 5M4 14v5a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-5",
  down: "M12 3v13m-5-5 5 5 5-5M4 16v5h16v-5",
  back: "M15 5l-7 7 7 7",
  right: "M9 5l7 7-7 7",
  chev: "M5 9l7 7 7-7",
  close: "M6 6l12 12M6 18 18 6",
  check: "M4 12l5 5L20 6",
  plus: "M12 4v16M4 12h16",
  doc: "M5 3h10l4 4v14H5ZM9 11h6m-6 4h6",
  zoom: "M3 9V3h6m6 0h6v6m0 6v6h-6m-6 0H3v-6",
  scan: "M3 8V4h5m8 0h5v4m0 8v4h-5m-8 0H3v-4M2 12h20",
  folder: "M2 6q0-2 2-2h5l3 3h8q2 0 2 2v9q0 2-2 2H4q-2 0-2-2Z",
  help: "M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M9 9a3 3 0 1 1 4 3c-1 .4-1 1-1 2m0 3h.01",
  refresh: "M20 8a9 9 0 1 0 0 8m0-13v5h-5",
  tag: "M3 3h9l10 10-9 9L3 12Zm5 5h.01",
  lock: "M5 11H19V21H5ZM8 11V7a4 4 0 0 1 8 0v4",
  dot: "M12 6a6 6 0 1 1 0 12 6 6 0 0 1 0-12Z",
  cross: "M5 12h14",
};
const ic = (key, size = 16) =>
  '<svg width="' +
  size +
  '" height="' +
  size +
  '" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.8" viewBox="0 0 24 24" aria-hidden="true"><path d="' +
  icons[key] +
  '"/></svg>';
$("#import").innerHTML = ic("up", 17) + "导入图片";
$("#help").innerHTML = ic("help", 21);
const esc = (v) =>
  String(v ?? "").replace(
    /[&<>"']/g,
    (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c],
  );
const btn = (name, act, cl = "secondary", attrs = "") =>
  '<button type="button" class="' + cl + '" data-act="' + act + '" ' + attrs + ">" + name + "</button>";
const icon = (name, act, title) =>
  btn(ic(name, 17), act, "icon", 'aria-label="' + title + '" title="' + title + '"');
const tag = (str, cls = "") => '<span class="label ' + cls + '">' + str + "</span>";
const labels = {
  yes: "有标识",
  no: "未检出",
  review: "待复核",
  error: "识别失败",
  working: "识别中",
  present: "已读取",
  none: "未检出",
  protected: "保护只读",
};
const verdict = (r) => r.review || r.ocr.status,
  badge = (s) =>
    tag(
      (["yes", "present"].includes(s) ? ic("check", 13) : s === "no" ? ic("cross", 12) : "") + labels[s],
      s,
    );
const sample = () => S.batch === 1,
  done = (r) => r.ocr.status !== "working" && r.layers?.state !== "pending",
  registered = (r) => r.materials.length > 0;
const mismatch = (r) => r.meta.records.length > 0 && verdict(r) !== "yes";
const risk = (r) =>
  !registered(r) ||
  r.materials.some((m) => !m.owner || !m.proof || !m.scope || ["待核实", "未获授权"].includes(m.license));
const origin = (r) => "/image?id=" + r.id,
  file = (r) => '<strong class="clip" title="' + esc(r.name) + '">' + esc(r.name) + "</strong>";
const px = (r) => r.meta.width + " × " + r.meta.height + " px",
  fmt = (r) => r.meta.format.toUpperCase(),
  size = (n) => (n >= 1048576 ? (n / 1048576).toFixed(1) + " MB" : Math.ceil(n / 1024) + " KB");
const asJSON = (x) => "<pre>" + esc(JSON.stringify(x, null, 2)) + "</pre>";
let S = { batch: 0, items: [] },
  selected = 0,
  view = sessionStorage.getItem("yz-view") || "start",
  tab = "check",
  filter = "all",
  show = false,
  truth = null,
  timer,
  toastTimer,
  loading = false,
  seq = 0,
  adding = 0;
let regFilter = false,
  queue = [],
  formRows = [],
  batchName = "",
  append = false;
const active = () => S.items.find((r) => r.id === selected),
  count = (fn) => S.items.filter(fn).length;
const filters = {
  all: ["全部", () => true],
  yes: ["有标识", (r) => verdict(r) === "yes"],
  no: ["未检出", (r) => verdict(r) === "no"],
  review: ["待复核", (r) => ["review", "error"].includes(verdict(r))],
  mismatch: ["仅隐式", mismatch],
  todo: ["未登记", (r) => !registered(r)],
};
const visible = () => S.items.filter(filters[filter][1]);
const msg = (s) => {
  const el = $("#toast");
  el.textContent = s;
  el.classList.add("open");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.remove("open"), 3000);
};
function alertError(e) {
  if (modal.open) {
    let el = $("#formerr");
    if (el) {
      el.innerText = e.message;
      el.hidden = false;
      el.scrollIntoView({ block: "nearest" });
    }
  } else msg(e.message);
}
async function request(path, data) {
  const options =
    data === undefined
      ? {}
      : {
          method: "POST",
          headers: {
            "X-Desk": token,
            "Content-Type": data instanceof File ? "application/octet-stream" : "application/json",
          },
          body: data instanceof File ? data : JSON.stringify(data),
        };
  const resp = await fetch(path, options),
    o = await resp.json();
  if (!resp.ok) throw Error(o.error || "操作未完成，稍后重试");
  return o;
}
function popup(title, content, cls = "") {
  modal.className = cls;
  modal.innerHTML =
    '<div class="dialoghead"><h2 class="clip">' +
    title +
    "</h2><ui-appearance></ui-appearance>" +
    icon("close", "close", "关闭") +
    '</div><div id="formerr" class="notice" hidden></div>' +
    content;
  if (!modal.open) modal.showModal();
  modal.scrollTop = 0;
}
async function refresh(batch = S.batch) {
  const id = ++seq;
  clearTimeout(timer);
  let next;
  try {
    try{next = await request("/api/state?batch=" + batch)}catch(e){
      if(!(e instanceof TypeError)) throw e;
      await new Promise(resolve=>setTimeout(resolve,350));
      next=await request("/api/state?batch="+batch);
    }
  } catch (e) {
    if(id!==seq)return;
    $("#strip").innerHTML = "无法连接本机服务。请启动印证后刷新页面。" + btn("重连", "refresh", "textbtn");
    return;
  }
  if (id !== seq) return;
  if (!next.groups.some((g) => g.id === next.batch)) return refresh(0);
  if (S.batch !== next.batch) {
    selected = 0;
    tab = "check";
    filter = "all";
    show = false;
    regFilter = false;
    traceTable = true;examPage=0;examWrong=false;gateFilter="all";
  }
  S = next;
  sessionStorage.setItem("yz-batch", S.batch);
  if (sample() && !truth) truth = await request("/api/truth?batch=1");
  if (id !== seq) return;
  render();
  if (count((r) => !done(r)) > 0 || S.job?.running) timer = setTimeout(() => refresh(), 850);
}
function head(name, extra = "") {
  return (
    '<div class="head"><h1>' +
    name +
    '</h1><div class="batch">' +
    ic("folder", 15) +
    '<span class="clip">' +
    esc(S.groups.find((g) => g.id === S.batch)?.name) +
    "</span>" +
    ic("chev", 13) +
    '<select aria-label="切换检查批次" id="batches">' +
    S.groups
      .map(
        (g) =>
          '<option value="' +
          g.id +
          '" ' +
          (g.id === S.batch ? "selected" : "") +
          ">" +
          esc(g.name) +
          "</option>",
      )
      .join("") +
    '</select></div><div class="tools">' +
    extra +
    "</div></div>"
  );
}
const exportLink = (type, title, cls = "secondary") =>
  '<a class="btn ' +
  cls +
  '" href="/export.' +
  type +
  "?batch=" +
  S.batch +
  '" download>' +
  ic("down") +
  title +
  "</a>";
function card(r) {
  let m = r.meta.state,
    num = S.items.indexOf(r) + 1;
  return (
    '<button class="card ' +
    (r.id === selected ? "selected" : "") +
    '" data-act="pick" data-id="' +
    r.id +
    '" aria-label="' +
    esc(r.name) +
    " " +
    labels[verdict(r)] +
    '"><div class="pic"><img loading="lazy" src="' +
    origin(r) +
    '" alt=""></div><div class="cardbody"><div class="cardname"><span class="num">' +
    String(num).padStart(2, "0") +
    "</span>" +
    (r.id === selected ? '<span class="check">' + ic("check", 15) + "</span>" : "") +
    '<b class="clip" title="' +
    esc(r.name) +
    '">' +
    esc(sample() ? r.name.slice(3, -4) : S.batch === -25 ? covers[num - 1][0] : r.name) +
    '</b></div><div class="cardfoot">' +
    badge(verdict(r)) +
    '<span class="metaIcon ' +
    m +
    '">' +
    ic("doc", 13) +
    (m === "present" ? "有隐式" : m === "none" ? "隐式未检出" : "只读") +
    "</span></div></div></button>"
  );
}
function home() {
  let list = visible();
  if (!list.some((r) => r.id === selected)) {
    selected = list[0]?.id || 0;
    tab = "check";
  }
  const extra =
    (S.exam?btn("查看成绩","judge"):S.batch === -25
      ? btn("20 张对照图", "sampleSet", "secondary")
      : sample()
        ? btn(ic("scan") + "样图对照", "compare", "secondary")
        : btn(ic("plus") + "追加图片", "append") +
          btn(ic("scan") + "逐图核对", "assess", "secondary", count((r) => !done(r)) ? "disabled" : "")) +
    bookButton();
  return (
    '<div class="layout"><section>' +
    head("作品自查", extra) +
    (S.batch === -25
      ? '<div class="case-note">印证 · 六件自制模拟样稿，选自二十张对照图。</div>'
      : "") +
    '<div class="filters">' +
    Object.entries(filters)
      .map(
        ([k, [s, fn]], i) =>
          (i === 4 ? '<span class="sep"></span>' : "") +
          btn(
            s + '<span class="count">' + count(fn) + "</span>",
            "filter",
            filter === k ? "on" : "",
            'data-value="' + k + '"',
          ),
      )
      .join("") +
    "</div>" +
    (list.length
      ? '<div class="grid">' + list.map(card).join("") + "</div>"
      : '<div class="box" style="text-align:center;padding:50px 15px"><h3>' +
        (S.items.length ? "此分类下暂无作品" : "本批次还没有作品") +
        '</h3><p class="muted mt">' +
        (S.items.length ? "当前筛选条件没有匹配结果。" : "拖入 PNG、JPEG、WebP 或 HEIC，也可以从文件中选择。") +
        '</p><div class="mt">' +
        (S.items.length ? btn("查看全部", "all") : btn("追加图片", "append")) +
        "</div></div>") +
    '<p class="small space">仅检查画面上的 AI 声明和可读取的文件标识。未检出不代表纯人工创作。' +
    (sample() ? "本批为自制模拟样图。" : "") +
    "</p></section>" +
    (active() ? side(active()) : "") +
    "</div>"
  );
}
function stage(r, large = false) {
  const boxes = r.ocr.matches
    .map(
      ({ box: [x, y, w, h] }) =>
        '<span class="bound" style="left:' +
        Math.max(0, x * 100) +
        "%;top:" +
        Math.max(0, y * 100) +
        "%;width:" +
        w * 100 +
        "%;height:" +
        h * 100 +
        '%"></span>',
    )
    .join("");
  return (
    '<div class="stage"><button class="preview" data-act="' +
    (large ? "close" : "zoom") +
    '" title="查看大图"><img src="' +
    origin(r) +
    '" alt="' +
    esc(r.name) +
    '">' +
    boxes +
    "</button>" +
    "" +
    "</div>"
  );
}
function side(r) {
  let tabs = { check: "显式标识", meta: "隐式标识", source: "素材来源", advice: "审稿建议" };
  return (
    '<aside class="side ' +
    (show ? "show" : "") +
    '"><div class="sidehead spread"><div class="clip">' +
    file(r) +
    '<div class="small">' +
    fmt(r) +
    "  ·  " +
    px(r) +
    "  ·  " +
    size(r.size) +
    '</div></div><div class="row gap">' +
    icon("zoom", "zoom", "放大画面") +
    icon("back", "prev", "上一张") +
    icon("right", "next", "下一张") +
    '<span class="mobile">' +
    icon("close", "hide", "回到作品列表") +
    "</span></div></div>" +
    stage(r) + (extended(r)?'<p class="hint" style="padding:0 18px">只读预览 · 文字识别使用原件，不得以预览代替原件</p>':"")+
    '<div class="tabs">' +
    Object.entries(tabs)
      .map(([k, n]) => btn(n, "tab", tab === k ? "active" : "", 'data-value="' + k + '"'))
      .join("") +
    '</div><div class="details">' +
    (tab === "check"
      ? checking(r)
      : tab === "meta"
        ? metaView(r)
        : tab === "advice"
          ? advicePane(r)
          : sources(r)) +
    "</div></aside>"
  );
}
function checking(r) {
  const o = r.ocr,
    m = o.matches[0],
    text = m?.text || "",
    threshold = Math.ceil(Math.min(r.meta.width, r.meta.height) * 0.05);
  const other = m && (!/(AI|人工智能)/i.test(text) || !/(生成|合成)/.test(text));
  const pos = m ? (m.box[1] + m.box[3] / 2 < 0.33 ? "上" : m.box[1] + m.box[3] / 2 > 0.67 ? "下" : "中") : "";
  const anchor = m
    ? ((m.box[0] + m.box[2] / 2 < 0.33 ? "左" : m.box[0] + m.box[2] / 2 > 0.67 ? "右" : "中") + pos).replace(
        "中中",
        "中心",
      )
    : "";
  return (
    '<div class="spread"><h3>画面文字</h3>' +
    badge(o.status) +
    "</div>" +
    (m
      ? '<div class="panel mt ' +
        (o.status === "yes" ? "positive" : "attn") +
        '"><div class="spread"><small>识别原文</small><small>' +
        anchor +
        ' · 文字定位</small></div><div class="proof">' +
        esc(text) +
        "</div><p>" +
        (other ? "建议复核中文用语。" : "") +
        "核对字高 ≥ " +
        threshold +
        " px，识别框仅供定位 [3]。</p></div>"
      : "<p>" + esc(o.reason) + "</p>") +
    (mismatch(r) ? '<div class="notice mt">原件有隐式声明。请检查可见角标是否清晰。</div>' : "") +
    (r.review ? "<p>人工复核结果为「" + labels[r.review] + "」，自动判读已保留。</p>" : "") +
    gateBox(r)+traceJump(r) +
    evidenceLinks(r) +
    '<div class="row mt">' +
    btn(ic("scan") + "人工复核", "review", "secondary full") +
    btn(ic("refresh") + "重新检测", "rescan", "secondary full", done(r) ? "" : "disabled") +
    "</div>" +
    '<div class="mt">' +
    jump("meta", "原件隐式标识", r.meta.state === "none" ? "未检出" : labels[r.meta.state], "doc") +
    jump("source", "素材来源", r.materials.length ? r.materials.length + " 项登记" : "去登记", "tag") +
    "</div>" +
    '<details class="mt"><summary>全部识别文字 · ' +
    o.lines.length +
    " 行</summary><p>" +
    o.lines.map((m) => esc(m.text)).join("<br>") +
    '</p></details><p class="small">Apple Vision · 修订版 3 [1] ' +
    (r.elapsed != null ? " · " + r.elapsed + " 秒" : "") +
    "</p>"
  );
}
function jump(k, n, t, g) {
  return btn(
    "<span>" + ic(g, 15) + n + "</span><span>" + t + ic("right", 14) + "</span>",
    "tab",
    "actionline",
    'data-value="' + k + '"',
  );
}
function records(m) {
  return m.records
    .map(
      (record, i) =>
        '<div class="panel mt"><b>' +
        esc(m.sources[i] || "文件标识") +
        "</b><p>服务提供者　" +
        esc(record.ContentProducer || "未提供") +
        "<br>制作编号　" +
        esc(record.ProduceID || "未提供") +
        "<br>内容属性　" +
        esc({ 1: "属于", 2: "可能", 3: "疑似" }[record.Label] || "未提供") +
        '</p></div><details class="mt"><summary>查看原始字段</summary>' +
        asJSON(record) +
        "</details>",
    )
    .join("");
}
function metaView(r) {
  if (S.batch === -25) {
    r = { ...r, meta: { ...r.meta, writable: false } };
  }
  const m = r.meta,
    copy = r.output,
    ok = m.writable && done(r) && r.ocr.status !== "error";
  return (
    '<div class="spread"><h3>原件 · AIGC</h3>' +
    badge(m.state) +
    "</div><p>" +
    esc(m.message) +
    "</p>" +
    records(m) +
    '<details class="mt"><summary>原件 SHA-256</summary><pre>' +
    r.digest +
    "</pre></details>" +
    (copy
      ? '<div class="panel positive mt"><div class="spread"><b>副本已写入并读回</b>' +
        ic("check", 19) +
        "</div><p>" +
        size(copy.size) +
        " · " +
        esc(copy.ts.slice(11, 19)) +
        " · " +
        (fmt(r) === "PNG" ? "iTXt" : "APP1") +
        "</p></div>" +
        records(copy.meta) +
        '<div class="row mt">' +
        btn("再次读回", "read", "secondary full") +
        '<a class="btn solid full" href="/download?id=' +
        r.id +
        '" download>' +
        ic("down") +
        "下载副本</a></div><p>重新导入下载文件，可检查文件携带的七个字段。</p>"
      : m.writable
        ? '<div class="panel mt"><h4>首次制作声明</h4><p>仅向授权作品的新副本增加 TC260:AIGC。保留原件与已有字段 [4]。</p></div>' +
          btn(ic("plus") + "写入副本并读回", "embed", "solid full mt", ok ? "" : "disabled") +
          (ok ? "" : "<p>识别未完成或图片解码失败，暂不可写。</p>")
        : '<div class="panel mt">' +
          ic("lock") +
          " 保留原始文件。武汉样稿与已有标识仅供查看，不可覆盖。</div>")
  );
}
function sources(r) {
  return (
    '<div class="spread"><h3>来源登记 · ' +
    r.materials.length +
    " 项</h3>" +
    btn(registered(r) ? "编辑登记" : "添加登记", "edit", "textbtn") +
    "</div>" +
    (registered(r)
      ? r.materials
          .map(
            (m, i) =>
              '<div class="panel mt"><div class="spread"><b>' +
              esc(m.material) +
              "</b>" +
              tag(esc(m.license), risk(r) ? "review" : "yes") +
              "</div><p>" +
              esc(m.kind) +
              " · " +
              esc(m.owner || "权利人待核") +
              "<br>来源　" +
              esc(m.source) +
              "<br>用途　" +
              esc(m.scope || "待核实") +
              "<br>凭证　" +
              esc(m.proof || "待补充") +
              "</p></div>",
          )
          .join("")
      : '<div class="panel mt"><h4>还没有来源记录</h4><p>可分开填写照片、插画、字体或生成工具。把授权范围和凭证与这张作品关联。</p></div>' +
        btn(ic("plus") + "登记素材来源", "edit", "solid full mt")) +
    '<p class="mt">标识检查不能证明版权归属。来源台账支持按素材逐行导出。</p>' +
    btn("查看整批台账 " + ic("right"), "register", "textbtn mt")
  );
}
function register() {
  const n = count(registered);
  return (
    head("来源台账", bookButton() + exportLink("json", "导出 JSON") + exportLink("csv", "导出 CSV", "dark")) +
    '<div class="spread wrap"><p class="muted">已登记 ' +
    n +
    " / " +
    S.items.length +
    " 件作品，共 " +
    S.items.reduce((a, b) => a + b.materials.length, 0) +
    " 项素材。未登记作品也保留在导出表中。</p>" +
    btn(regFilter ? "显示全部" : "只看资料不全或待核实", "regFilter", "textbtn") +
    '</div><div class="tablebox mt"><table><thead><tr><th>作品</th><th>素材 / 类型</th><th>权利人</th><th>来源</th><th>授权状态</th><th>使用范围</th><th>凭证位置</th><th>操作</th></tr></thead><tbody>' +
    S.items
      .filter((r) => !regFilter || risk(r))
      .map((r) =>
        (r.materials.length ? r.materials : [{}])
          .map(
            (m) =>
              "<tr><td>" +
              btn('<img alt="" src="' + origin(r) + '">' + file(r), "openreg", "", 'data-id="' + r.id + '"') +
              "</td><td>" +
              esc(m.material || "—") +
              (m.kind ? " / " + esc(m.kind) : "") +
              "</td>" +
              ["owner", "source"]
                .map((k) => '<td title="' + esc(m[k]) + '">' + esc(m[k] || "—") + "</td>")
                .join("") +
              "<td>" +
              tag(esc(m.license || "未登记"), !registered(r) ? "" : risk(r) ? "review" : "yes") +
              "</td><td>" +
              esc(m.scope || "—") +
              "</td><td>" +
              esc(m.proof || "—") +
              "</td><td>" +
              btn(registered(r) ? "编辑" : "去登记", "edit", "textbtn", 'data-id="' + r.id + '"') +
              "</td></tr>",
          )
          .join(""),
      )
      .join("") +
    '</tbody></table></div><p class="hint">待核条件包括未登记、授权未确定，或权利人、范围、凭证位置缺失。登记内容由填表人提供。</p>'
  );
}
function report() {
  let n = S.items.length,
    k = count(done),
    stat = (s, n) => '<div class="stat"><span>' + s + "</span><strong>" + n + "</strong></div>";
  return (
    head(
      "检查报告",
      btn(ic("refresh") + "刷新", "refresh") + bookButton() + exportLink("json", "导出记录", "dark"),
    ) +
    '<div class="stats">' +
    stat("已处理 / 本批", k + " / " + n) +
    stat(
      "显式标识 · 自动检出",
      count((r) => r.ocr.status === "yes"),
    ) +
    stat(
      "原件含隐式记录",
      count((r) => r.meta.records.length),
    ) +
    stat(
      "已验证副本",
      count((r) => r.output),
    ) +
    "</div>" +
    releaseBar()+traceSummary() +
    queuePanel() +
    '<div class="report space"><div class="box"><div class="spread"><h3>本机处理记录</h3><small>最近 100 条</small></div><div class="mt">' +
    S.logs
      .map(
        (l) =>
          '<div class="log"><span class="mono muted">' +
          esc(l.ts.slice(11, 19)) +
          "</span><b>" +
          esc(l.event) +
          "</b><span>" +
          esc(l.detail) +
          "</span></div>",
      )
      .join("") +
    "</div></div>" +
    '<section><div class="box"><h3>逐项核对</h3>' +
    [
      ["显式识别失败或待定", count((r) => ["review", "error"].includes(r.ocr.status)), "review"],
      ["有隐式记录，未确认显式", count(mismatch), "mismatch"],
      ["尚未登记素材", count((r) => !registered(r)), "todo"],
    ]
      .map(([s, k, f]) =>
        btn(
          s + "<span>" + k + " 件 " + ic("right") + "</span>",
          "filter",
          "actionline",
          'data-value="' + f + '"',
        ),
      )
      .join("") +
    '<p class="hint">自动结果、人工复核与副本状态分开保留。</p>' +
    (sample() ? btn("打开样图对照表", "compare", "secondary mt full") : "") +
    '</div><div class="box mt notes"><h3 style="margin:0">本机服务</h3><p>macOS ' +
    esc(S.os) +
    " · Apple Vision 修订版 3 [1]<br>Python " +
    esc(S.python) +
    " · SQLite " +
    esc(S.sqlite) +
    "<br>127.0.0.1 · 仅本机访问</p><p>图片、检测结果和登记存入本地数据库。本地检查不外传。仅选择官网上传或明确确认的单图 API 请求会向 OpenAI 发送图片。</p>" +
    btn("使用说明与引用 " + ic("right"), "help", "textbtn mt") +
    "</div></section></div>"
  );
}
function render() {
  const pos = $(".side")?.scrollTop || 0,
    rem = main.querySelector("details[open]")?.querySelector("summary")?.textContent;
  document
    .querySelectorAll("nav button")
    .forEach((b) => b.classList.toggle("active", b.dataset.act === view));
  document.body.classList.toggle("cases", S.batch === -25);
  document.body.classList.toggle("landing", view === "start");
  document.body.dataset.page = view;
  sessionStorage.setItem("yz-view", view);
  let left = count((r) => !done(r));
  $("#strip").innerHTML =
    left && view !== "start"
      ? "正在本机检查 " +
        (S.items.length - left) +
        " / " +
        S.items.length +
        "，首次加载系统识别器可能需要约半分钟。"
      : "";
  main.innerHTML =
    view==="judge"?judgeView():view==="release"?releaseView():view === "trace"
      ? traceView()
      : view === "start"
        ? landing()
        : view === "home"
          ? home()
          : view === "register"
            ? register()
            : report();
  if ($(".side")) $(".side").scrollTop = pos;
  if (rem)
    main.querySelectorAll("details").forEach((d) => {
      if (d.querySelector("summary")?.textContent === rem) d.open = true;
    });
}
function assess() {
  const rows = S.items;
  const graded = rows.filter((r) => r.review),
    hits = graded.filter((r) => r.review === r.ocr.status).length;
  const t = rows.length,
    target = t === 20 ? " · 目标 ≥ 18 / 20" : "";
  const lines = rows
    .map(
      (r) =>
        "<tr><td>" +
        btn('<img src="' + origin(r) + '" alt="">' + file(r), "inspectRow", "", 'data-id="' + r.id + '"') +
        "</td><td>" +
        badge(r.ocr.status) +
        '</td><td><select data-grade="' +
        r.id +
        '" aria-label="复核 ' +
        esc(r.name) +
        '"><option value="">未核对</option><option value="yes" ' +
        (r.review === "yes" ? "selected" : "") +
        '>有标识</option><option value="no" ' +
        (r.review === "no" ? "selected" : "") +
        ">无标识</option></select></td><td>" +
        (r.review
          ? tag(r.review === r.ocr.status ? "一致" : "不一致", r.review === r.ocr.status ? "yes" : "review")
          : "—") +
        "</td></tr>",
    )
    .join("");
  let pos = modal.open ? modal.scrollTop : 0;
  popup(
    "逐图核对 · " + graded.length + " / " + t,
    '<div class="panel"><div class="spread wrap"><b>自动初判与复核一致 ' +
      hits +
      " 张" +
      target +
      "</b>" +
      exportLink("csv", "导出台账") +
      '</div><p class="hint">按导师提供的答案逐行填写，选项同步至人工复核。未核对、识别失败、待定均不计正确。初判始终保留，此处仅作现场比对。</p></div><div class="tablebox mt"><table><thead><tr><th>作品</th><th>自动初判</th><th>人工复核</th><th>比对</th></tr></thead><tbody>' +
      lines +
      "</tbody></table></div>",
    "big",
  );
  modal.scrollTop = pos;
}
document.addEventListener("change", async (e) => {
  if (!e.target.dataset.grade) return;
  e.target.disabled = true;
  try {
    await request("/api/review", { id: +e.target.dataset.grade, value: e.target.value });
    await refresh();
    if (modal.open && modal.querySelector("[data-grade]")) assess();
  } catch (err) {
    e.target.disabled = false;
    alertError(err);
  }
});

function compare() {
  let rows = S.items.map((r) => {
    const expect = truth[r.name] ? "yes" : "no",
      pass = r.ocr.status === expect;
    return {
      pass,
      row:
        "<tr><td>" +
        esc(r.name) +
        "</td><td>" +
        esc(truth[r.name] || "无") +
        "</td><td>" +
        badge(r.ocr.status) +
        "</td><td>" +
        badge(r.meta.state) +
        "</td><td>" +
        tag(pass ? "一致" : "未计正确", pass ? "yes" : "review") +
        "</td></tr>",
    };
  });
  const score = rows.filter((x) => x.pass).length;
  popup(
    "自动判断对照 · " + score + " / " + rows.length,
    '<div class="panel"><b>仅统计本机自制样图</b><p class="hint">10 张有文字声明，10 张无文字声明。按自动初判逐张比对，待定与失败计为未答对。人工复核不改分。导师另给 20 张图，目标至少 18 张。</p></div><div class="tablebox mt"><table><thead><tr><th>样图</th><th>预设文字</th><th>显式初判</th><th>原件隐式</th><th>比对</th></tr></thead><tbody>' +
      rows.map((x) => x.row).join("") +
      "</tbody></table></div>",
    "big",
  );
}
const field = (label, name, value = "", hint = "", req = false, max = 500) =>
  '<label class="field"><span>' +
  label +
  (req ? " *" : "") +
  '</span><input name="' +
  name +
  '" value="' +
  esc(value) +
  '" placeholder="' +
  esc(hint) +
  '" maxlength="' +
  max +
  '" ' +
  (req ? "required" : "") +
  "></label>";
const sel = (label, name, opts, v) =>
  '<label class="field"><span>' +
  label +
  '</span><select name="' +
  name +
  '">' +
  opts
    .map(
      ([val, n]) =>
        '<option value="' + esc(val) + '" ' + (v === val ? "selected" : "") + ">" + esc(n) + "</option>",
    )
    .join("") +
  "</select></label>";
const submit = (s) => '<button class="solid" type="submit">' + s + "</button>";
function embed(r) {
  popup(
    "写入隐式标识",
    '<form id="embedform" data-target="' +
      r.id +
      '"><div class="panel">' +
      file(r) +
      '<p class="hint">仅用于制作方首次声明。写入 XMP 的 TC260:AIGC 七字段，初始传播者和传播编号沿用制作方和制作编号，两项预留字段为空 [3][4]。</p></div><div class="mt">' +
      field(
        "生成服务提供者名称或编码",
        "producer",
        sample() ? "YZ-DEMO" : "",
        "按实际服务商填写",
        true,
        128,
      ) +
      field(
        "制作编号",
        "content_id",
        sample() ? "EXAMPLE-" + r.digest.slice(0, 10).toUpperCase() : "",
        "请输入制作方分配的编号",
        true,
        128,
      ) +
      sel(
        "内容属性 *",
        "label",
        [
          ["", "请选择声明"],
          ["1", "1 · 属于人工智能生成合成内容"],
          ["2", "2 · 可能为人工智能生成合成内容"],
          ["3", "3 · 疑似人工智能生成合成内容"],
        ],
        sample() ? "1" : "",
      ) +
      '<label class="agree mt"><input name="authorized" type="checkbox" required><span>' +
      (sample() ? "本次只对自制样图进行模拟声明。" : "我有权代表制作方首次声明，已按原始记录核对所填内容。") +
      ' 保留原件，仅生成一份带标识副本。</span></label></div><div class="row mt" style="justify-content:flex-end">' +
      btn("取消", "close") +
      submit("生成副本并验证") +
      "</div></form>",
  );
}
function review(r) {
  modal.dataset.target = r.id;
  popup(
    "人工复核 · " + esc(r.name),
    stage(r, true) +
      '<p class="hint mt">机器初判为「' +
      labels[r.ocr.status] +
      '」。核对整张图，尤其是边缘的小字和非文字图标。人工选择会单独记录。</p><div class="row wrap mt">' +
      btn("确认有标识", "decide", "dark", 'data-value="yes"') +
      btn("确认无标识", "decide", "secondary", 'data-value="no"') +
      (r.review ? btn("恢复初判", "decide", "secondary", 'data-value=""') : "") +
      "</div>",
    "big",
  );
}
function openImport(isAppend = false, files = [],examMode=false) {
  append = isAppend && S.batch > 1;
  queue = files;
  batchName =
    (examMode?"导师验收 ":"送审作品 ") +
    new Date().toLocaleTimeString("zh-CN", {
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
    });
  popup(
    examMode?"新建导师验收":append ? "追加到本批次" : "导入图片",
    '<form id="addform" data-exam="'+(examMode?'yes':'no')+'">'+(examMode?'<p class="notice">先导入图片，自动检测后封存初判。答案在封存后单独填写或导入。每 20 张为一组。</p>':'')+
      (append
        ? '<p class="muted">本批已有 ' + S.items.length + " 张，最多 100 张。</p>"
        : field("新批次名称", "batchname", batchName, "例如 12 月海报", true, 70)) +
      '<button class="zone" data-act="choose" type="button">' +
      ic("up", 30) +
      '<b>拖入图片，或点击选择</b><span class="small">支持多选 PNG、JPEG、WebP、HEIC / HEIF，每张最多 20 MB，每批 100 张</span></button><div id="files"></div><p class="hint mt">默认本机处理，扩展格式只读。保留图片与登记以便下次打开，使用说明中列有数据位置。请只导入获准处理的文件。</p><div class="spread mt">' +
      btn("取消", "close") +
      submit("开始检查") +
      "</div></form>",
  );
  listFiles();
}
function listFiles() {
  let e = $("#files");
  if (!e) return;
  e.innerHTML = queue.length
    ? '<div class="panel mt">已选 ' +
      queue.length +
      " 张 · " +
      size(queue.reduce((s, f) => s + f.size, 0)) +
      '<div class="small clip">' +
      queue
        .slice(0, 3)
        .map((f) => esc(f.name))
        .join("、") +
      (queue.length > 3 ? "…" : "") +
      "</div></div>"
    : "";
}
async function upload(form) {
  if (!queue.length) {
    picker.click();
    return;
  }
  if (queue.length + (append ? S.items.length : 0) > 100) throw Error("每批最多检查 100 张，请分批选择。");
  const examMode=form.dataset.exam==="yes"; const order=[];
  const files = [...queue],
    issues = [];
  if (
    files.every(
      (f) =>
        f.size === 0 ||
        f.size > 20 * 1024 * 1024 ||
        (!/image\/(jpeg|png|webp|heic|heif)/i.test(f.type) && !/[.](jpe?g|png|webp|heic|heif)$/i.test(f.name)),
    )
  )
    throw Error("没有符合大小和格式要求的图片。");
  loading = true;
  form.querySelectorAll("button").forEach((el) => (el.disabled = true));
  try {
    let id = append ? S.batch : (await request("/api/batch", { name: form.elements.batchname.value })).batch;
    clearTimeout(timer);
    seq++;
    let last = 0;
    for (let i = 0; i < files.length; i++) {
      let f = files[i];
      $("#files").innerHTML =
        '<p class="mt">读取中 ' +
        (i + 1) +
        " / " +
        files.length +
        " · " +
        esc(f.name) +
        '</p><div class="bar mt"><i style="width:' +
        ((i + 1) * 100) / files.length +
        '%"></i></div>';
      try {
        if (f.size > 20 * 1024 * 1024 || !f.size) throw Error("空文件或超过 20 MB");
        const out = await request("/api/import?batch=" + id + "&name=" + encodeURIComponent(f.name), f);
        order.push({id:out.id});if (!last) last = out.id;
      } catch (e) {
        order.push({id:0,name:f.name});issues.push(f.name + " · " + e.message);
      }
    }
    if(examMode)await request("/api/bench",{op:"create",batch:id,order});
    modal.close();
    view = examMode?"judge":"trace";
    traceTable = true;
    show = false;
    filter = "all";
    tab = "check";
    selected = last;
    await refresh(id);
    window.scrollTo(0, 0);
    queue = [];
    if (issues.length)
      popup(
        "成功导入 " + (files.length - issues.length) + " 张，另有 " + issues.length + " 张未导入",
        '<p class="hint">以下文件未导入。导师验收时计入总数，不计正确。</p>' + asJSON(issues),
      );
    else msg("已导入 " + files.length + " 张，正在本机检查");
  } finally {
    loading = false;
    form.querySelectorAll("button").forEach((el) => (el.disabled = false));
  }
}
const opts = (arr) => arr.map((x) => [x, x]);
function material(r, m = {}, i = 0) {
  return (
    '<section class="mat"><div class="spread mt"><h3>素材 ' +
    (i + 1) +
    "</h3>" +
    (i >= 1 ? btn("取消此项", "remove", "textbtn", 'data-id="' + i + '"') : "") +
    '</div><div class="mt two">' +
    field(
      "素材名称",
      "material",
      m.material ?? (i === 0 ? r.name.replace(/\.[^.]+$/, "") : ""),
      "例如 主视觉插画",
      true,
    ) +
    sel(
      "素材类型",
      "kind",
      opts(["自制图形", "自摄照片", "图库素材", "AI 生成", "插画", "字体", "客户提供", "其他"]),
      m.kind,
    ) +
    field("权利人或提供方", "owner", m.owner, "作者、机构或服务方") +
    field("来源", "source", m.source, "链接、文件名或创作记录", true) +
    sel(
      "授权状态",
      "license",
      opts(["待核实", "自有", "已获授权", "开放许可", "公有领域", "未获授权"]),
      m.license,
    ) +
    field("凭证位置", "proof", m.proof, "授权书、协议或过程文件") +
    field("允许的用途和期限", "scope", m.scope, "例如 仅本场展览使用") +
    field("生成模型及版本", "model", m.model, "使用 AI 时按原始记录填写") +
    "</div>" +
    field("备注", "note", m.note, "如署名要求、核实时间等") +
    "</section>"
  );
}
function collect() {
  return [...modal.querySelectorAll(".mat")].map((row) =>
    Object.fromEntries([...row.querySelectorAll("[name]")].map((e) => [e.name, e.value])),
  );
}
function edit(r, rows) {
  formRows = rows || (r.materials.length && r.materials) || [{}];
  popup(
    "登记素材来源",
    '<div class="spread"><p class="clip">' +
      esc(r.name) +
      "</p>" +
      (sample() && !registered(r) ? btn("填入样图来源", "fill", "textbtn") : "") +
      '</div><form id="srcform" data-target="' +
      r.id +
      '">' +
      formRows.map((m, i) => material(r, m, i)).join("") +
      '<p class="hint">* 为必填项。尚未取得许可时请选择「待核实」或「未获授权」。</p><div class="spread mt">' +
      btn(ic("plus") + "再加一项素材", "more") +
      submit("保存登记") +
      "</div></form>",
  );
}
function help() {
  popup(
    "印证 · 使用说明与依据",
    traceHelp() +
      '<div class="notes"><div class="panel"><b>第 25 题　AIGC 作品标识和版权自查工具 · 3.1</b><p>面向文创编辑的发布前检查。检查文字和文件声明，归档来源与授权依据。无法判断作品真伪或授予版权。</p></div>' +
      "<h3>01　显式标识</h3><p>在「导师验收」新建批次，先封存再录入答案，未判和失败不计正确。「发布前检查」可在五层溯源页打开，排版预览不写入原件。导入多张 PNG、JPEG、WebP、HEIC / HEIF，点击作品查看识别框。文字识别由本机 Apple Vision VNRecognizeTextRequest 修订版 3 完成 [1]，系统未公开具体模型权重版本。规则匹配中英文生成声明，独立于文件元数据。OCR 不调用云端模型。导入自选批次后可点「逐图核对」，用给定答案比对自动结果。低对比度、小字、旋转或纯图形角标需人工复核。</p><p>按 GB 45438—2025 第 5.2 节核对边角、清晰度及文字要素。文字需体现人工智能与生成或合成，字高至少为短边的 5%。英文、AIGC 缩写可以检出，仍需复核规范用语。识别框高度并非精确字高 [3]。</p>" +
      "<h3>02　隐式标识</h3><p>有权首次声明时，在「隐式标识」填写制作信息，生成副本后下载并重新导入核验。JPEG 使用 APP1，PNG 使用 iTXt，写入 TC260:AIGC。已有标识或发现签名等受保护线索时禁止写入。签名检查在「五层溯源」。本工具不删除标识。</p>" +
      "<h3>03　登记与导出</h3><p>每张可登记多种素材。台账按每项素材一行导出 CSV，JSON 另留自动初判、人工结果和文件标识。授权资料需自行核实。发布前还需按平台要求声明 [2]。</p>" +
      "<h3>04　审稿建议与交接</h3><p>「问印证」在本机判读证据。选择 SAIG 时只发送预设问题类别与检查进度，由 DeepSeek V4.1 Flash 1214（deepseek-v4.1-flash-1214）[10] 从固定操作中选出下一步。不发送图片、问题原文、元数据、授权或登记信息。可切换「仅本机」。[10] 赛事适配器标识与验证方法见随附的《问印证模型说明》，服务端权重未核验。距边 12% 只用于提示编辑检查，规范中没有这个距离要求。六件武汉文创样稿保留原图与声明，仅供本机查看。导出的含图审稿册内嵌完整图片，包括已有元数据，请留意分享范围。</p><h3>数据位置</h3><p>原件、本机副本、文字和台账保存在当前 Mac 的 SQLite 数据库。默认在 ~/Library/Application Support/SAIG-Yinzheng-3.1/works.sqlite3。关闭窗口后仍保留。按 Control+C 可停止终端服务。导出含文件名与来源，请妥善保管。</p>" +
      "<h3>依据与参考</h3><ol>" +
      [
        [
          "Apple Vision 文字识别",
          "https://developer.apple.com/documentation/vision/recognizing-text-in-images",
        ],
        ["《人工智能生成合成内容标识办法》", "https://www.cac.gov.cn/2025-03/14/c_1743654684782215.htm"],
        [
          "GB 45438—2025 第 5.2、6.1 节和附录 E",
          "https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=F32EA2A561F1886CD8D606513512D547",
        ],
        [
          "TC260-PG-20259A 图片文件指南 · 全国网络安全标准化技术委员会秘书处",
          "https://www.tc260.org.cn/tc260/sjzn/202508/7227bfecdf344c14abc647fbbcf69edf/files/37774d2b3149456ba7179a81bc07d3d5.pdf",
        ],
      ]
        .map(([n, u]) => '<li><a href="' + esc(u) + '" target="_blank" rel="noreferrer">' + n + "</a></li>")
        .join("") +
      "</ol></div>",
  );
}
async function action(el) {
  const a = el.dataset.act,
    v = el.dataset.value,
    id = +el.dataset.id,
    r = active();
  if (loading) return;
  if (await releaseAction(a,v,id,el,r))return;
  if (await traceAction(a, v, id, el, r)) return;
  if (await studioAction(a, v, id, el, r)) return;
  if (["start", "home", "register", "report"].includes(a)) {
    view = a;
    show = false;
    if (a === "home") filter = "all";
    window.scrollTo(0, 0);
    return refresh();
  }
  if (a === "refresh") return refresh();
  if (a === "help") return help();
  if (a === "close") return modal.close();
  if (a === "import" || a === "append") return openImport(a === "append");
  if (a === "choose") {
    picker.value = "";
    return picker.click();
  }
  if (a === "compare") return compare();
  if (a === "assess") return assess();
  if (a === "inspectRow") {
    modal.close();
    filter = "all";
    view = "home";
    selected = id;
    tab = "check";
    show = true;
    render();
    $(".selected")?.scrollIntoView({ block: "center" });
    return;
  }
  if (a === "zoom") return loupe(r);
  if (a === "review") return review(r);
  if (a === "embed") return embed(r);
  if (a === "edit") {
    if (id) selected = id;
    return edit(active());
  }
  if (a === "fill")
    return edit(r, [
      {
        material: r.name.slice(3, -4),
        kind: "自制图形",
        owner: "印证 · 样图组（模拟）",
        source: "tests/prints.cjs · 独立绘制的几何样图",
        proof: "随包绘制脚本与样图清单",
        scope: "本次演示与功能测试",
        license: "自有",
        note: "用 AI 辅助编程生成的测试图，角标与文件声明为模拟。",
      },
    ]);
  if (a === "more") {
    if (collect().length >= 30) throw Error("每件最多 30 项");
    edit(
      S.items.find((t) => t.id === +$("#srcform").dataset.target),
      collect().concat({}),
    );
    modal.scrollTop = modal.scrollHeight;
    return;
  }
  if (a === "remove")
    return edit(
      S.items.find((t) => t.id === +$("#srcform").dataset.target),
      collect().filter((m, i) => i !== id),
    );
  if (a === "decide" || a === "rescan" || a === "read") {
    await request("/api/" + (a === "decide" ? "review" : a), {
      id: a === "decide" ? +modal.dataset.target : r.id,
      value: v,
    });
    modal.close();
    await refresh();
    msg(
      a === "decide"
        ? "已保留初判与复核记录"
        : a === "read"
          ? "从副本重新读取，七字段与文件摘要一致"
          : "已提交本机重新检测",
    );
    return;
  }
  if (a === "filter" || a === "all") {
    filter = v || "all";
    view = "home";
    tab = "check";
    show = false;
    window.scrollTo(0, 0);
  }
  if (a === "regFilter") regFilter = !regFilter;
  if (a === "pick" || a === "openreg") {
    if (a === "openreg") filter = "all";
    view = "home";
    selected = id;
    show = true;
    tab = a === "openreg" ? "source" : "check";
  }
  if (a === "tab") tab = v;
  if (a === "hide") show = false;
  if (a === "prev" || a === "next") {
    let list = visible();
    selected =
      list[(list.findIndex((t) => t.id === r.id) + (a === "prev" ? -1 : 1) + list.length) % list.length].id;
  }
  render();
  if ($(".side")) $(".side").scrollTop = 0;
  if (a === "prev" || a === "next" || a === "openreg") $(".selected")?.scrollIntoView({ block: "nearest" });
}
async function save(form) {
  if (form.id === "addform") return upload(form);
  const d = Object.fromEntries(new FormData(form));
  let e = form.id === "embedform";
  if (e && !d.label) throw Error("请选择对应内容属性");
  const target = +form.dataset.target;
  await request(
    e ? "/api/embed" : "/api/save",
    e ? { ...d, id: target, authorized: d.authorized === "on" } : { id: target, materials: collect() },
  );
  if (view === "home" && filter === "todo" && !e) filter = "all";
  selected = target;
  modal.close();
  await refresh();
  msg(e ? "新副本已生成，七字段已从文件读回" : "来源登记已保存");
  if (e && $(".side")) $(".side").scrollTop = $(".side").scrollHeight;
}
document.addEventListener("click", (e) => {
  let el = e.target.closest("[data-act]");
  if (el) action(el).catch(alertError);
});
modal.addEventListener("submit", (e) => {
  e.preventDefault();
  let b = e.target.querySelector("[type=submit]");
  b.disabled = true;
  if (e.target.id === "providerForm") {
    saveProvider(e.target)
      .catch(alertError)
      .finally(() => (b.disabled = false));
    return;
  }
  if (e.target.id === "guideform") {
    b.disabled = false;
    askGuide(e.target.elements.question.value);
    return;
  }
  save(e.target)
    .catch(alertError)
    .finally(() => (b.disabled = false));
});
modal.addEventListener("cancel", (e) => {
  if (loading) e.preventDefault();
});
document.addEventListener("change", (e) => {
  if (e.target.id === "batches") {
    window.scrollTo(0, 0);
    refresh(+e.target.value);
  }
  if (e.target === picker) {
    queue = [...picker.files];
    listFiles();
  }
});
document.addEventListener("keydown", (e) => {
  if (modal.open || view !== "home" || !active() || e.target.tagName === "SELECT") return;
  if (["ArrowRight", "ArrowLeft"].includes(e.key)) {
    e.preventDefault();
    action({ dataset: { act: e.key === "ArrowRight" ? "next" : "prev" } });
  }
  if (e.key === "Escape") {
    show = false;
    render();
  }
});
document.addEventListener("dragover", (e) => {
  e.preventDefault();
  if (!modal.open && e.dataTransfer.types.includes("Files")) $("#drop").hidden = false;
});
document.addEventListener("dragleave", (e) => {
  if (!e.relatedTarget) $("#drop").hidden = true;
});
document.addEventListener("drop", (e) => {
  e.preventDefault();
  $("#drop").hidden = true;
  if (loading) return;
  const files = [...e.dataTransfer.files];
  if (!files.length) return;
  if (modal.open) {
    if ($("#addform")) {
      queue = files;
      listFiles();
    }
    return;
  }
  openImport(false, files);
});
const directBatch = Number(new URLSearchParams(location.search).get("batch"));
if(location.hash==="#judge")view="judge";if(location.hash==="#release")view="release";
if (location.hash === "#trace") {
  view = "trace";
  traceTable = true;
}
document.addEventListener('error',event=>{
 const t=event.target;
 if(t instanceof HTMLImageElement&&t.getAttribute("src")?.startsWith('/image?')&&!t.dataset.tried){
   t.dataset.tried="1";setTimeout(()=>{if(t.isConnected)t.src=t.src+'&retry=1'},450);
 }
},true);
refresh(directBatch || +(sessionStorage.getItem("yz-batch") || 0)).catch(alertError);
