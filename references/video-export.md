# 导出：格式、体积、画幅

用哪条命令渲染、渲完怎么校验，看 `modules/motion.md`「导出和校验」。这里只管渲出成片之后的事。动画有问题先改动画再导出，导出后再改要全部重来。

## 默认给什么

一条 60fps MP4（H.264，CRF 18）就够发大多数平台。用户要嵌进网页、README、聊天，再加 GIF：

```bash
bash "$HD/scripts/convert-formats.sh" 成片.mp4            # 同目录出 成片-60fps.mp4 和 成片.gif（960 宽，15fps）
bash "$HD/scripts/convert-formats.sh" 成片.mp4 600        # GIF 宽度改 600
```

- 成片本来就是 60fps 时，只取 GIF，另一个文件不用交付。
- 源是 25fps（`render-video.js` 实时录的）时，那份 60fps 只是复制帧，兼容好但不会更顺。想要真的顺，用逐帧渲染重渲。`--minterpolate` 会补中间帧，复杂画面有拖影，而且 macOS 自带播放器可能打不开，交付前要在目标播放器里试。

## 常见要求

| 用户说 | 怎么做 |
|---|---|
| 太大了 | MP4：`ffmpeg -i in.mp4 -c:v libx264 -crf 24 -c:a copy out.mp4`；GIF：宽度降到 600，或建议改用 MP4 |
| GIF 太糊 | 宽度提到 1280；渐变多的画面 GIF 只有 256 色，本来就会起条纹，建议 MP4 |
| 要竖屏 | 重排构图，不是裁切。画布改成 1080×1920 后重做布局再渲 |
| 要透明底 | HyperFrames 加 `--format mov`（剪辑用）或 `--format webm`（网页用），页面不铺底色。MP4 不支持透明 |
| 真 60fps | HyperFrames `--fps 60`，或 Stage 用 `render-video-seek.js --fps=60` |
| 片头有一段空白 | 实时录才会出现：页面没报就绪。照 `motion-stage.md` 末尾的模板补上，或手动 `--trim=秒` |

`render-video-seek.js` 其他参数：`--concurrency=4` 同时开几页截图，机器吃力就调小；`--settle=2` 每帧等几拍再截，画面复杂、有残影时调大；`--keep-chrome` 保留播放条等控件。

## 交付时说清楚

每个文件一行：名字、尺寸、帧率、时长、大小、有没有声音。文件放在项目目录里，中间稿和截图不混进交付文件夹。
