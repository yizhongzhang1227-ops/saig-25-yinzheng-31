# 印证 3.1 · 第 25 题 AI 使用与素材说明

本题技术说明及引用与提交版本 fd35242e344b368ec9a6d4ded793109dea9fb61b 对应。录屏中使用隔离样例库与本机推理。讲解由 macOS Tingting 合成，系统未披露权重编号。Codex 辅助开发，ImageGen 首页图已作画面标注，底层模型版本未披露。网页中出现的标记仅为模拟测试。后台两图由只读辅助页查询本次写入的 SQLite 与本机服务。

[源码和运行说明](https://github.com/yizhongzhang1227-ops/saig-25-yinzheng-31/tree/fd35242e344b368ec9a6d4ded793109dea9fb61b)

[模型、预处理、权重和论文](https://github.com/yizhongzhang1227-ops/saig-25-yinzheng-31/blob/main/docs/鉴别模型.md)

[OpenAI 开发工具](https://openai.com/codex/) · [图像工具说明](https://platform.openai.com/docs/guides/image-generation) · [macOS 语音功能](https://support.apple.com/guide/mac-help/mh27448/mac)

以下为仓库对应编号。

## 模型与技术依据

| 功能 | 实际技术 | 使用范围 |
|---|---|---|
| 读取画面文字 | Apple Vision VNRecognizeTextRequest Revision 3，accurate，系统内置 [1] | 运行时启用。修订号指请求接口，模型名称和权重版本未公开。按整图及上下边缘分次识别。 |
| 文字判断、元数据、版权台账 | 本地规则（含证据判读及逐图建议），Python 容器解析、XMP 读写和 SQLite | 不调用生成模型。选用的 SynthID 核验与台账相互独立。 |
| 测试图与文档 | 使用 Codex 辅助开发，几何测试图由随包绘制程序生成 | 开发与测试使用。10 张有字与 10 张无字是模拟对照，禁止当作真实作品权属证明。 |
| 问印证 · 下一步建议 | SAIG 分发的 DeepSeek V4.1 Flash 1214，调用名为 `deepseek-v4.1-flash-1214` [10] | 仅选操作，输出需通过本地白名单。模型服务不可用时回退本机。 |
| 首页与宣传图 | OpenAI ImageGen 内置生图工具 | 用于首页插画、宣传图和样稿中的插画底图，运行时不调用。具体模型版本或权重未公开。图上保留 AI 生成字样。 |

1. [Apple Vision 修订版 3](https://developer.apple.com/documentation/vision/vnrecognizetextrequestrevision3)和[文字识别说明](https://developer.apple.com/documentation/vision/recognizing-text-in-images)。
2. [《人工智能生成合成内容标识办法》](https://www.cac.gov.cn/2025-03/14/c_1743654684782215.htm)，重点参见第二、四至六、十条。
3. [GB 45438—2025](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=F32EA2A561F1886CD8D606513512D547)及[标准全文](https://www.xiongan.gov.cn/20250617/99e8309670814bdba91b3bcbfaca4e6c/2025061799e8309670814bdba91b3bcbfaca4e6c_38598ff9004470443c9195f1655adb29a0.pdf)，第 5.2、6.1 节及附录 E。
4. [TC260-PG-20259A 图片文件实践指南](https://www.tc260.org.cn/tc260/sjzn/202508/7227bfecdf344c14abc647fbbcf69edf/files/37774d2b3149456ba7179a81bc07d3d5.pdf)，全国网络安全标准化技术委员会秘书处，第 6 节及附录 B。

5. [C2PA SDK](https://github.com/contentauth/c2pa-python)、[官方信任列表](https://github.com/c2pa-org/conformance-public/tree/main/trust-list)和[签名动作定义](https://spec.c2pa.org/specifications/specifications/2.5/specs/ContentCredentials.html)。
6. [SD 参考实现](https://github.com/CompVis/stable-diffusion/blob/main/scripts/txt2img.py)、[SDXL 参考实现](https://github.com/huggingface/diffusers/blob/main/src/diffusers/pipelines/stable_diffusion_xl/watermark.py)与 [invisible-watermark](https://github.com/ShieldMnt/invisible-watermark)。
7. [OpenAI Verify](https://openai.com/research/verify/)、[内容溯源 API](https://developers.openai.com/api/docs/guides/content-provenance)和 [SynthID](https://deepmind.google/models/synthid/)。托管模型版本及具体权重未披露。
8. [imdet 模型卡](https://huggingface.co/Deckard618/imdet/tree/17e493fd263f9195999d01dde1eee78ea8956638/pe_tiny)、[Perception Encoder 论文](https://arxiv.org/abs/2504.13181)。部署权重和完整处理方法见 docs/鉴别模型.md。
9. [CapCheck ViT-B/16 模型与许可](https://huggingface.co/onnx-community/ai-image-detection-ONNX/tree/e3cfe99f2841930a040a6281682c10c989965603)，量化 ONNX，修订 e3cfe99f2841。
10. [赛事模型调用与验证](https://github.com/yizhongzhang1227-ops/saig-25-yinzheng-31/blob/main/docs/问印证模型说明.md)、[DeepSeek Chat Completions 接口格式](https://api-docs.deepseek.com/api/create-chat-completion/)。版本依据赛事适配器标识，服务端权重未独立核验。

