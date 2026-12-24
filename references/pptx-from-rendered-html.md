# 视觉稿 HTML → 可编辑 PPTX

已经有一份 HTML 视觉稿，又要一份能改字的 PPTX 时用。从零做 PPT 不走这里，直接写原生文件（`references/editable-pptx.md`）。

脚本读的是浏览器渲染完之后每个元素的坐标，不是源码，所以 HTML 不用改：flex、居中、自动换行、裸文字都已经算成了绝对位置。

## 用法

```bash
# 一页一个文件（默认架构），按文件名排序
python3 "$HD/scripts/pptx_from_rendered.py" --slides slides -o deck.pptx

# 所有页在一个 HTML 里
python3 "$HD/scripts/pptx_from_rendered.py" deck.html -o deck.pptx --selector ".slide"

# 套对方的模板
python3 "$HD/scripts/pptx_from_rendered.py" --slides slides -o deck.pptx --template 模板.pptx --layout "内页" --skip-class logo
```

`--notes notes.json` 写进演讲备注，格式和 deck_index 的 `speaker-notes` 一样；`--font-ea`、`--font-latin` 指定交付字体；`--dump-json` 把量到的清单存下来查位置。依赖 playwright（含 chromium）、python-pptx、Pillow。

## 转过去之后什么能改

| HTML 里的 | PPTX 里是 | 能不能改 |
|---|---|---|
| 文字 | 文本框，按 `<br>` 分段，一段一个框 | 能改字、改色、改字号 |
| 纯色块、描边、圆角卡片 | 原生形状 | 能 |
| `<img>` | 图片，`object-fit: cover` 变成原生裁切 | 能换图、能挪裁切 |
| svg、canvas、渐变、CSS 背景图 | 透明底 PNG | 不能改里面的内容 |

所以**图表转过去是图片**。用户说了要改数据，就把那几页用 `pptx_kit.py` 重画成原生图表，别拿截图交差，也要在交付时说清楚哪些是图。

## 套对方的模板

说「你没用我们的模板」的人，要的通常是两件事：logo 是最新版；他改母版时，你做的页跟着变。脚本拿他的文件当底：删掉示例页，母版、版式、主题色一个不动，每页套上指定版式。

- logo 之类的公共元素交给版式出，页面上那份用 `--skip-class logo` 跳过，不然改母版时会出现两个。
- 画布大小跟模板走，脚本按宽度自动换算。自己改成别的尺寸，对方一合并就会被整体缩放。
- 有的版式里藏着一个铺满全屏的同色矩形，会把下面的东西全挡住，脚本会删掉它并报出来。

## 检查

跑完会自动核对：每页渲染后的文字和 PPTX 里的逐页比，缺了就报「丢字校验」和缺的那几个字。用了 `--skip-class` 的会被报缺，那是预期的。

再看图：`python3 "$HD/scripts/polish.py" shot deck.pptx`，和 HTML 版并排对一遍，重点看标题最后一个字有没有掉行、上下两行有没有贴在一起、渐变和背景图在不在。

- macOS 的快速预览（qlmanage）不能拿来判断，它的行距比 PowerPoint 宽容，文字重叠会被它放过去。
- 最后那一眼最好在 PowerPoint 或 WPS 里看。自己开不了就告诉用户没在 PowerPoint 里核过，请他翻一遍。

## 字体

HTML 用本机有的字体排，PPTX 里写对方电脑上有的（默认微软雅黑），两边分开写。中文每个字一样宽，换字体基本不影响折行；西文为主的稿子字宽差得多，换完要重新看一遍。不要为了 PPTX 把 HTML 的字体改成本机没有的，预览和 PDF 会当场跑版。

## 改这个脚本前

几处看着多余的处理都是修过的坑，别顺手删：提取时做空白折叠（不然源码里的缩进会变成真换行）；行数按 y 区间聚类，不按 top 去重（同一行大小字混排会被数成好几行）；按 `<br>` 拆框（一个框只有一套行距，大小字放一起会叠住）；单行文字关掉自动换行、不设精确行距（字宽差一点最后一个字就会掉行）；核对文字用 `innerText`，不用脚本自己导出的清单（提取时漏掉的字，两边都没有，永远比不出来）。
