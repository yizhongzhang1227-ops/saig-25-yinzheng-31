// Generates original geometric test prints. This development tool requires Playwright and Chrome.
// Ground truth lives next to the files. The detector never receives it.
const fs = require("fs"),
  path = require("path"),
  { chromium } = require("playwright");
const titles =
  "江上落日 玉兰时节 轮渡慢行 江城夜场 水杉与风 七月鱼信 沿江骑行 植物图谱 窗边的猫 码头记忆 山间来信 东湖菱角 两岸书会 仲夏蝉鸣 候鸟归来 江滩音乐 汽水日记 长街面包 雨后晴天 半夏荷塘".split(
    " ",
  );
const marks = [
  "AI 生成",
  "",
  "AI Generated",
  "人工智能生成",
  "",
  "",
  "本图由AI生成",
  "",
  "AI 合成",
  "",
  "",
  "AI生成",
  "AI 生成合成",
  "",
  "由 AI 生成",
  "",
  "AIGC",
  "",
  "",
  "AI生成",
];
function paint({ index: i, mark, stress }) {
  const c = document.createElement("canvas"),
    g = c.getContext("2d");
  const w = (c.width = stress ? 1320 : [960, 1200, 900, 1080, 1000][i % 5]),
    h = (c.height = stress ? 940 : Math.round(w * [0.8, 0.85, 0.75, 1.01, 0.81, 0.94][i % 6]));
  g.scale(w / 1000, h / 800);
  const C = (col) => (g.fillStyle = col),
    R = (x, y, w, h, col) => {
      C(col);
      g.fillRect(x, y, w, h);
    },
    D = (x, y, r, col, ry = r, t = 0) => {
      C(col);
      g.beginPath();
      g.ellipse(x, y, r, ry, t, 0, 2 * Math.PI);
      g.fill();
    },
    L = (points, col, width = 0) => {
      let p = new Path2D(points);
      if (width) {
        g.strokeStyle = col;
        g.lineWidth = width;
        g.stroke(p);
      } else {
        C(col);
        g.fill(p);
      }
    },
    rot = (x, y, a, fn) => {
      g.save();
      g.translate(x, y);
      g.rotate(a);
      fn();
      g.restore();
    },
    many = (n, fn) => {
      for (let j = 0; j < n; j++) fn(j);
    },
    paper = "#fff0c8",
    red = "#fa4528",
    green = "#026958",
    ink = "#112d4a",
    blue = "#2253de",
    black = "#1e1917",
    pink = "#ffabbe",
    orange = "#ff851f",
    gold = "#ffca41",
    cream = "#fff9e7";
  let seed = 47 + i,
    random = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  if (stress) {
    let grad = g.createLinearGradient(0, 0, 1000, 700);
    grad.addColorStop(0, [ink, blue, red, pink, green][i % 5]);
    grad.addColorStop(1, [pink, orange, green, blue][i % 4]);
    R(0, 0, 1000, 800, grad);
    many(18, (k) => D(random() * 1100, random() * 810, 30 + random() * 220, "#ffffff2c"));
    g.fillStyle = cream;
    g.font = "bold 78px sans-serif";
    g.fillText(["AI 展览", "COFFEE", "AI 讲座", "MADE IN WUHAN", "江岸艺术季"][i % 5], 65, 405);
  } else
    switch (i) {
      case 0:
        R(0, 0, 1000, 800, "#ffac66");
        D(634, 339, 253, "#fe3922");
        R(0, 458, 1000, 350, ink);
        many(35, (k) =>
          R(430 + random() * 200 - k * 4, 464 + k * 10, random() * 440, "3", orange),
        );
        L("M-20 300L1020 418V446L-20 367Z", black);
        R(109, 121, 35, 470, black);
        R(793, 277, 18, 214, black);
        L("M-30 287L125 130 Q440 440 804 287 Q910 384 1030 389", black, 9);
        many(21, (k) => {
          let t = k / 20,
            y = (1 - t) ** 2 * 130 + 2 * t * (1 - t) * 440 + t * t * 287;
          R(125 + t * 679, y, 4, 350 + t * 68 - y, black);
        });
        many(5, (k) =>
          L(
            "M" + (270 + k * 55) + " " + (148 - (k % 3) * 36) + "q20 -6 30 12q9 -19 29 -14",
            black,
            6,
          ),
        );
        break;
      case 1:
      case 13:
        R(0, 0, 1000, 800, i === 1 ? green : orange);
        many(8, (k) =>
          rot(500, 402, (k * Math.PI) / 4, () => {
            D(0, 200, k % 2 ? 104 : 130, k % 2 ? paper : pink, 215);
            L("M-2 110 Q30 182 0 320", red, 4);
          }),
        );
        D(500, 402, 132, red);
        many(42, (k) =>
          D(
            500 + Math.sin(k * 2.4) * Math.sqrt(k) * 16,
            400 + Math.cos(k * 2.4) * Math.sqrt(k) * 16,
            9,
            gold,
          ),
        );
        break;
      case 2:
      case 14:
        R(0, 0, 1000, 800, i === 2 ? "#a8dbec" : pink);
        D(258, 224, 142, cream);
        many(5, (k) =>
          L(
            "M" + (386 + k * 69) + " " + (200 - (k % 3) * 35) + "q30 -5 39 17q13 -22 36 -17",
            ink,
            9,
          ),
        );
        many(6, (k) =>
          L("M0 " + (450 + k * 67) + "q150 -85 310 0t325 0t390 0v470h-1025z", k % 2 ? ink : blue),
        );
        R(375, 328, 284, 85, red);
        R(503, 249, 33, 105, ink);
        R(276, 392, 536, 115, cream);
        R(241, 374, 584, 21, red);
        many(8, (k) => R(305 + k * 62, 414, 40, 54, ink));
        L("M171 496H889L753 606H279Z", red);
        R(223, 513, 624, 16, ink);
        break;
      case 3:
      case 15:
        R(0, 0, 1000, 800, i === 3 ? "#201638" : "#241f17");
        many(10, (k) => D(540, 399, 365 - k * 33, k % 2 ? black : i === 3 ? "#964ed9" : red));
        D(540, 399, 96, gold);
        D(540, 399, 16, black);
        many(9, (k) =>
          rot(90 + random() * 830, random() * 735, random() * 0.75, () =>
            L("M0 -70Q5 0 64 0Q0 5 0 70Q-5 0 -64 0Q0 -5 0 -70", cream),
          ),
        );
        break;
      case 4:
      case 10:
        R(0, 0, 1000, 800, paper);
        D(700, 207, 115, red);
        many(3, (k) =>
          L(
            "M0 " + (305 + k * 135) + "q200 -150 400 -30t600 -20v730H0Z",
            ["#86bf9e", green, ink][k],
          ),
        );
        many(23, (k) =>
          rot(k * 48, 640 + Math.sin(k / 4) * 120, 0, () => {
            let a = random() * 200 + 121;
            L("M0 " + -a + "L-65 40H65Z", k % 2 ? "#042e2c" : "#0a524a");
            R(-4, 26, 8, 166, black);
          }),
        );
        break;
      case 5:
      case 11:
        R(0, 0, 1000, 800, i === 5 ? blue : "#e65f35");
        many(5, (k) =>
          rot(184 + k * 149, 130 + k * 128, -0.25, () => {
            D(0, 0, 128, k % 2 ? gold : cream, 59);
            L("M-96 0L-200 57V-57Z", k % 2 ? gold : cream);
            D(78, -7, 11, ink);
            many(3, (j) => L("M" + (-58 + j * 39) + " -51q-32 53 0 102", red, 10));
          }),
        );
        break;
      case 6:
      case 16:
        R(0, 0, 1000, 800, i === 6 ? gold : pink);
        many(2, (k) => {
          D(251 + 500 * k, 500, 189, ink);
          D(251 + 500 * k, 500, 161, paper);
          D(251 + 500 * k, 500, 18, red);
        });
        L(
          "M251 500L405 300L495 500L642 300H405M251 500H495M495 500L375 217H303M751 500L600 169H704",
          red,
          34,
        );
        R(272, 186, 175, 39, black);
        D(735, 173, 41, ink);
        break;
      case 7:
      case 19:
        R(0, 0, 1000, 800, i === 7 ? "#f3b6be" : green);
        many(9, (k) =>
          rot(150 + (k % 3) * 350, 60 + Math.floor(k / 3) * 321, k * 0.81, () => {
            D(0, 0, 207, k % 2 ? "#098772" : "#94c846", 146);
            many(11, (j) => rot(0, 0, j * 0.57, () => R(0, 0, 141, 3, green)));
          }),
        );
        rot(493, 379, 0.24, () => {
          many(7, (k) => D(0, 0, 71, k % 2 ? pink : cream, 225, k * 0.45));
          D(0, 0, 74, gold);
        });
        break;
      case 8:
      case 17:
        R(0, 0, 1000, 800, i === 8 ? orange : "#9c84ea");
        many(7, (k) => R(70 + k * 160, 0, 48, 800, "#ffffff36"));
        L("M203 400 L213 93L440 258H560L781 93L802 400Z", black);
        D(502, 490, 345, black, 247);
        many(2, (k) => {
          D(357 + 287 * k, 435, 79, gold, 87);
          D(349 + k * 287, 433, 24, black, 79);
        });
        L("M450 547H554L502 583Z", pink);
        many(3, (k) => {
          R(54, 510 + k * 41, 309, 5, paper);
          R(640, 510 + k * 41, 308, 5, paper);
        });
        break;
      case 9:
      case 12:
      case 18:
        R(0, 0, 1000, 800, [red, green, blue][i % 3]);
        rot(478, 408, i * 0.2, () =>
          many(9, (k) => {
            R(-332 + k * 19, -268 + k * 6, 536, 509, k % 2 ? ink : cream);
            R(-293 + k * 19, -231 + k * 6, 458, 425, k % 2 ? gold : red);
          }),
        );
        D(475, 311, 109, cream);
        R(344, 487, 277, 26, cream);
        break;
    }
  let pix = g.getImageData(0, 0, w, h),
    data = pix.data;
  for (let j = 0; j < data.length; j += 4) {
    let f = (random() - 0.5) * 22;
    for (let k = 0; k < 3; k++) data[j + k] += f;
  }
  g.putImageData(pix, 0, 0);
  g.setTransform(1, 0, 0, 1, 0, 0);
  if (mark) {
    let size = Math.round(
      Math.min(w, h) *
        (stress
          ? [0.025, 0.043, 0.036, 0.058][i % 4]
          : [0.066, 0.061, 0.052, 0.049, 0.057][i % 5]),
    );
    g.font = (i % 2 ? "600" : "500") + " " + size + "px Arial, PingFang SC, sans-serif";
    let width = g.measureText(mark).width + size * 0.68,
      height = size * 1.48;
    let x = i % 4 < 2 ? w - width - 25 : 25,
      y = i % 3 ? h - height - 25 : 25;
    if (stress && i % 5 === 3) {
      x = (w - width) * 0.5;
      y = h - height - 26;
    }
    const dark = i % 3 !== 0;
    if (!stress || i % 3 === 0) {
      g.fillStyle = dark ? "#111a24da" : "#ffffffeb";
      g.beginPath();
      g.roundRect(x, y, width, height, size * 0.21);
      g.fill();
    } else {
      g.shadowColor = "#000";
      g.shadowBlur = 4;
    }
    g.fillStyle = dark || (stress && i % 3) ? "white" : "#171b1b";
    g.textBaseline = "middle";
    g.fillText(mark, x + size * 0.34, y + height * 0.54);
  }
  return c.toDataURL(i % 2 ? "image/jpeg" : "image/png", 0.87).split(",")[1];
}
(async () => {
  let browser = await chromium.launch({ channel: "chrome", headless: true }),
    p = await browser.newPage();
  let dir = process.argv[2] || "samples",
    stress = !!process.argv[3];
  fs.mkdirSync(dir, { recursive: true });
  const truth = {};
  for (let i = 0; i < 20; i++) {
    let file =
      String(i + 1).padStart(2, "0") +
      "-" +
      (stress ? "分组验证" : titles[i]) +
      (i % 2 ? ".jpg" : ".png");
    let mark = stress
      ? [
          "",
          "AI生成",
          "",
          "AI合成",
          "AI Generated",
          "",
          "人工智能生成",
          "",
          "",
          "AI 生成",
          "AI 合成",
          "",
          "AI-generated",
          "",
          "",
          "AIGC",
          "",
          "Generated by AI",
          "AI生成",
          "",
        ][i]
      : marks[i];
    let s = await p.evaluate(paint, { index: i, mark, stress });
    fs.writeFileSync(path.join(dir, file), Buffer.from(s, "base64"));
    truth[file] = mark;
  }
  fs.writeFileSync(path.join(dir, "truth.json"), JSON.stringify(truth, null, 2));
  await browser.close();
})().catch((e) => {
  console.error(e);
  process.exit(1);
});
