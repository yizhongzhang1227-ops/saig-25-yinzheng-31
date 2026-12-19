# 印证 3.1　｜　第 25 题公开评审入口

SAIG-047 · T04 · 江岸区墨以文化 · AIGC 作品标识和版权自查工具

海报角落看得见“AI 生成”，文件里也一定有吗？用《江上落日》和《玉兰时节》交叉查看两种反例，再把带声明的副本重新导入，核对编号与来源。

**[下载第 25 题实机演示 · MP4 · 3 分 26 秒](https://raw.githubusercontent.com/yizhongzhang1227-ops/saig-25-yinzheng-31/review/SAIG-25.mp4)**　[讲稿](voice.txt)

| 片段 | 核查内容 |
|---|---|
| 00:54–01:36 | 二十张自制图片先封存初判，再导入答案。查看画面提示及已有文件声明。 |
| 01:36–02:14 | 写入新副本、查后台、下载、重导入并读回七字段。 |
| 02:14–02:42 | 同件作品登记两项素材，导出 CSV，查询本机后台日志。 |
| 02:42–03:26 | 整改建议、排版预览、边界和模型引用。 |

### 代码与演示材料

- [交付源码及安装说明](https://github.com/yizhongzhang1227-ops/saig-25-yinzheng-31/tree/fd35242e344b368ec9a6d4ded793109dea9fb61b) · Git `fd35242e344b368ec9a6d4ded793109dea9fb61b`
- [下载可运行原包](https://raw.githubusercontent.com/yizhongzhang1227-ops/saig-25-yinzheng-31/review/source.zip)　[带图版](https://raw.githubusercontent.com/yizhongzhang1227-ops/saig-25-yinzheng-31/review/illustrated.zip)　[宣传图](poster.png)
- [AI 使用与引用](AI.md)　[验证结果与限制](TEST.md)　[模拟素材台账](https://raw.githubusercontent.com/yizhongzhang1227-ops/saig-25-yinzheng-31/review/sources.csv)　[带七字段的模拟副本](https://raw.githubusercontent.com/yizhongzhang1227-ops/saig-25-yinzheng-31/review/marked.png)
- [二十张独立测试图与答案](https://github.com/yizhongzhang1227-ops/saig-25-yinzheng-31/tree/fd35242e344b368ec9a6d4ded793109dea9fb61b/samples)

Mac 需 Python 3.12 与 Xcode 命令行工具。解压后先运行「准备印证组件.command」，再运行「启动印证.command」。在导师验收选择 samples 内的 20 个图片文件，封存初判后核对。也可直接在作品自查中点「样图对照」。本机运行，无需账号。模型及信任列表单独安装。

### 五张原始界面

[前端一　封存与核分](shots/1.png) · [前端二　文字定位](shots/2.png) · [前端三　副本读回](shots/3.png)

[后台一　SQLite 副本核对](shots/4.png) · [后台二　登记与导出日志](shots/5.png)

后台视图取自本次演示隔离库的只读查询，供复核使用。公开版的附加图集选用本题自制模拟图，照片、标识和登记信息不作真实权属或生成证明。
