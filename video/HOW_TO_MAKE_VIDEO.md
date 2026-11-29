# 从文档到视频：操作说明

两条产线共用同一套幻灯片图片，只是喂给 CapCut 的文案语言不同。

```
slides_zh.md ──marp──> slides_zh/*.png ──┐
                                           ├─ CapCut 图文成片（中文配音） → B站
script_zh.md ─────────────────────────────┘

slides_en.md ──marp──> slides_en/*.png ──┐
                                           ├─ CapCut 图文成片（英文配音） → YouTube
script_en.md ─────────────────────────────┘
```

## 第一步：把 Marp 幻灯片导出成图片

```bash
npm install -g @marp-team/marp-cli   # 只需装一次

cd bbt/video
marp slides_zh.md --images png --allow-local-files -o slides_zh/
marp slides_en.md --images png --allow-local-files -o slides_en/
```

会得到 `slides_zh/01.png, 02.png, ...` 和 `slides_en/01.png, 02.png, ...`，
每张对应脚本里的一场。想先看效果可以加 `--pdf` 导出 PDF 翻一遍，或者
`marp slides_zh.md -o preview.html --watch` 在浏览器里实时预览。

如果有截图类的"画面建议"（比如 `bbt_report_价格.md` 的表格截图），提前截好图，
存到 `bbt/video/assets/`，在对应幻灯片页用 `![](assets/xxx.png)` 引用后再导出
——不然导出的就是没有截图的纯文字页。

## 第二步：CapCut（剪映国际版）图文成片

1. 打开 CapCut → 创建 → **图文成片**（CapCut 叫 "Image to Video" / 剪映叫"图文成片"）。
2. 中文版：导入 `slides_zh/*.png`（按 01→11 顺序），每张图对应粘贴 `script_zh.md`
   里同一场的正文（不含【画面建议】那行）。英文版同理，用 `slides_en/*.png` +
   `script_en.md`。
3. 选配音：中文选一个自然的女声/男声（CapCut 内置 TTS，试 2-3 个挑最自然的，
   避开那种一听就是机器人的默认音色）；英文同理，建议选美式或英式其中一个
   风格一致的声音，不要中途换。
4. 每场之间留 0.3-0.5 秒静音过渡，图文成片工具通常会自动按文字量配时长，检查
   一下别出现"字还没读完图就切了"的情况，手动拖一下时长条。
5. 片头片尾：开头留5秒标题卡（已经是 slide 1），结尾第11场留出字幕空间放
   GitHub 链接（CapCut 里加一个文字贴纸，把链接打在视频里，别只放简介，
   防止有人跳过简介）。
6. 导出：横屏 1920x1080，中文版导出给 B 站，英文版导出给 YouTube。

## 第三步：如果中/英 TTS 听感不自然

- 中文备选：剪映桌面版的"配音"功能音色更多；或者用 Microsoft Edge 内置的
  `edge-tts`（命令行免费 TTS，中文效果通常比很多 app 内置的好）：
  ```bash
  pip install edge-tts
  edge-tts --voice zh-CN-XiaoxiaoNeural --file script_zh_scene1.txt --write-media out.mp3
  ```
- 英文备选：Gamma / Pictory 这类工具的英文 TTS 普遍比中文成熟，如果 CapCut
  英文配音不满意，可以把 `script_en.md` 的文案导进 Pictory，出片后把音轨或
  整个视频导出，再按需要补中文字幕版。

## 第四步：发布前检查清单

- [ ] 中文版配音和幻灯片同步，没有读串场
- [ ] 英文版配音发音正常，专有名词（Bollinger、CAGR、Hurst）没有读错
- [ ] 结尾的 GitHub 链接在视频画面里可见，不是只写在简介
- [ ] B 站视频加简介/标签：量化、回测、布林带、成长股
- [ ] YouTube 视频加 description/tags：quant, backtesting, Bollinger Bands, growth stocks
- [ ] 两版视频标题呼应同一个问题（中文例如"量化能帮你挑成长股吗？"，英文
      "Can a Quant Indicator Help You Pick Growth Stocks?"）







**npx @marp-team/marp-cli slides_en.md --images png --image-scale 2 -c marp.config.mjs**

