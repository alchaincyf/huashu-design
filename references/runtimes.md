# 在不同的 agent 环境里

> 开工命令（`hd.py start`）认出你在哪，就自动打印下面对应的那一节，不用整份读。没认出来、或脚本跑不了时，自己找到那一节看；都对不上就看 `generic`。
> 这里只写环境差异。设计怎么做，各环境完全一样。

## claude

- 提问和选方向用 AskUserQuestion（不在手边就先用 ToolSearch 加载）。对话框弹出时用户可能看不到你前面的正文：先发三张截图的路径和说明，再把每个选项写成单独能看懂的一句（方向名＋它的想法＋文件名），第四项放「混搭」；要重来他会自己填。子代理里没有这个工具，选方向只能由主代理做
- 三版初稿在同一条消息里并行派三个子代理。它们看不到这段对话，也不知道本 skill 已经在跑，委派词照 `references/directions.md` 的模板写，否则可能各自再出三版
- 看图用 Read 打开 PNG，一次一屏；整页长图缩小了看不出问题
- 渲染、导出、取图这类超过半分钟的命令放后台跑，等的时候先写页面。macOS 没有 `timeout` 命令，别拿它包
- 自己不带生图，要图就按开工命令列的来源走

## codex

- 自带生图（image_gen）。图默认落在 Codex 自己的目录，选中的复制进项目 `assets/img/` 再引用
- 没有结构化提问工具时，三方向用一段编号清单摆出来，结束回合等用户回复
- 沙箱不许写主目录时，偏好和外观账会改记到工作区的 `.huashu-design/`，脚本会打印记在了哪

## buddy

WorkBuddy / CodeBuddy。

- 截图、体检照常用 `python3` 跑脚本，会自己换到 WorkBuddy 自带的、装了 playwright 的 Python；别改用 `npx playwright`，它会停在安装确认上
- 自带的 ImageGen 要先用 ToolSearch 加载。它的图右下角有关不掉的「AI生成 / WORKBUDDY」标识，按规定不能裁，界面里的照片先走其他来源
- 做微信小程序时，定稿后可以在当前会话直接做成真的小程序：`references/modules/miniprogram.md`「交给 WorkBuddy」

## doubao

- 自带生图。工具返回的是图片网址时立刻下载到 `assets/img/`，页面只引用本地副本，临时网址会过期
- 没有结构化提问工具时，三方向用一段编号清单摆出来，结束回合等用户回复

## dsh

DeepSeek Harness。

- 桌面端工具清单里有 `load_workspace_dependencies`：先调用它，下文的 `python3`、`node` 都换成它返回的那两个（自带 python-pptx、Pillow），不要 `pip install`，也别找系统 Python。没有这个工具（网页版、无头版）就用系统的，缺包按开工命令给的提示装
- 以插件装上时，`playwright`、`pptxgenjs`、`pdf-lib` 已随插件装好，`scripts/*.mjs` 直接能跑。浏览器先用 Playwright 自带的，没有就借用户的 Chrome / Edge；都没有先问用户要不要下载（`npx playwright install chromium`，一百多 MB）
- PPT 照样走原生 PPTX（`assets/pptx_kit.py` 只要 python-pptx）。桌面端没有 Python 版 playwright：已有的 HTML 稿转 PPTX 用 `export_deck_pptx.mjs`，HTML deck 的截图用 `gen_deck_thumbs.mjs` 出每页缩略图再逐张读
- 写不了主目录时，偏好和外观账会改记到工作区的 `.huashu-design/`
- 三方向用 `ask_user_question` 让用户挑；返回超时或 pending 都算还没选
- 模型看不了图时：`references/polish-loop.md`「没有看图能力时」

## generic

- 有结构化提问工具就用它选方向，没有就把三个方向写成编号清单，结束回合等回复
- 不能开子代理就串行做三版：每版开工前只看 spec 和自己那张方向卡，别参考已经做完的，否则三版会越做越像
- Python 或 playwright 装不上：用环境自己的浏览器截图，逐屏看；体检跑不了，就自己核对字号下限、对比度和横向溢出
- 看不了图、上下文吃紧：走 `references/steady-track.md`
