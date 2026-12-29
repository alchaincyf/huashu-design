"""pptx_kit.py — 原生 PPTX 的底层工具：只管尺寸、字体、裁切、图表的脏活，不带配色和版式。

复制到项目里，在 build.py 里 from pptx_kit import Kit。配色、字号、每页怎么排都由方向卡决定；
这里故意没有「标准内容页」这种函数，有了它每份 PPT 就会长一样。单位一律英寸，画布 13.333×7.5。

  k = Kit(colors=dict(dk1='…', lt1='…', dk2='…', lt2='…', accent1='…', accent2='…'), latin='Arial', ea='Microsoft YaHei',
          title=dict(x=.7, y=.55, w=11.9, h=.9, size=30, bold=True))
  s = k.slide('结论写成一句话', notes='这一页要讲的话')
  k.image(s, '素材/封面.jpg', 7.7, 0, 5.633, 7.5, focus=(.5, .3), alt='…')
  k.text(s, .7, 2, 5, 1.2, [[('146', dict(size=96, bold=True)), ('万', dict(size=32))]], color='accent1')
  k.chart(s, 'column', ['一月', '二月'], {'损耗率': (.112, .068)}, .7, 1.6, 6.6, 5, colors=['accent1'], fmt='0.0%', highlight={0: 'lt2'})
  k.save('汇报.pptx')

颜色写主题名（dk1 lt1 dk2 lt2 accent1…6）或六位色值。尽量用主题名：对方在「设计 → 变体 → 颜色」里能一次换掉整份。
依赖：pip install python-pptx pillow
"""
import copy
import re

from PIL import Image
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE as X, XL_LABEL_POSITION as LP, XL_TICK_LABEL_POSITION as TL, XL_TICK_MARK as TM
from pptx.enum.dml import MSO_PATTERN, MSO_THEME_COLOR as T
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from pptx.oxml import parse_xml
from pptx.oxml.ns import nsdecls, qn
from pptx.util import Inches as I, Pt

THEME = dict(dk1=T.TEXT_1, lt1=T.BACKGROUND_1, dk2=T.TEXT_2, lt2=T.BACKGROUND_2, **{f'accent{i}': getattr(T, f'ACCENT_{i}') for i in range(1, 7)})
ALIGN = dict(left=PP_ALIGN.LEFT, center=PP_ALIGN.CENTER, right=PP_ALIGN.RIGHT)
ANCHOR = dict(top=MSO_ANCHOR.TOP, middle=MSO_ANCHOR.MIDDLE, bottom=MSO_ANCHOR.BOTTOM)
CHART = dict(column=X.COLUMN_CLUSTERED, bar=X.BAR_CLUSTERED, stacked=X.COLUMN_STACKED, stacked_bar=X.BAR_STACKED, line=X.LINE)


def paint(color_format, c):
    if c in THEME:
        color_format.theme_color = THEME[c]
    else:
        color_format.rgb = RGBColor.from_string(c.lstrip('#').upper())


def fill(obj, c):
    """obj 是形状、图表系列的 format、背景；c=None 表示不填。"""
    if c is None:
        obj.fill.background()
    else:
        obj.fill.solid()
        paint(obj.fill.fore_color, c)


class Kit:
    def __init__(self, colors=None, latin='Arial', ea='Microsoft YaHei', title=None, number=None, margin=.7, gutter=.2, template=None):
        self.p = Presentation(template) if template else Presentation()
        self.margin, self.gutter = margin, gutter
        if template:                                            # 用对方的母版：只删示例页，颜色字体都跟模板走
            for sid in list(self.p.slides._sldIdLst):
                self.p.part.drop_rel(sid.rId)
                self.p.slides._sldIdLst.remove(sid)
            def slots(lay):
                kinds = [str(ph.placeholder_format.type).split()[0] for ph in lay.placeholders]
                return [k for k in kinds if k not in ('DATE', 'FOOTER', 'SLIDE_NUMBER')]
            layouts = list(self.p.slide_layouts)                # 默认版式挑空占位符最少的：「仅标题」和「空白」，不是封面
            self.blank = min(layouts, key=lambda l: len(slots(l)))
            self.titled = min((l for l in layouts if {'TITLE', 'CENTER_TITLE'} & set(slots(l))), key=lambda l: len(slots(l)), default=self.blank)
        else:
            self.p.slide_width, self.p.slide_height = I(13.333), I(7.5)
            self._theme(colors, latin, ea)
            self._layouts(title or {}, number)
        self.W, self.H = self.p.slide_width / 914400, self.p.slide_height / 914400

    def _theme(self, colors, latin, ea):
        part = self.p.slide_master.part.part_related_by(RT.THEME)
        x = part.blob.decode('utf8')
        for k, c in colors.items():
            x = re.sub(rf'<a:{k}>.*?</a:{k}>', f'<a:{k}><a:srgbClr val="{c.lstrip("#").upper()}"/></a:{k}>', x, flags=re.S)
        x = re.sub(r'<a:latin typeface="[^"]*"[^>]*/>\s*<a:ea typeface="[^"]*"/>', f'<a:latin typeface="{latin}"/><a:ea typeface="{ea}"/>', x)
        x = re.sub(r'<a:font script="Hans" typeface="[^"]*"/>', f'<a:font script="Hans" typeface="{ea}"/>', x)
        part._blob = x.encode('utf8')

    def _layouts(self, title, number):
        """只留「标题」和「空白」两个版式；标题是真占位符，大纲视图和母版改字号都有效。"""
        keep = {5: '标题', 6: '空白'}
        for i, lay in reversed(list(enumerate(self.p.slide_layouts))):
            if i in keep:
                lay.name = keep[i]
            else:
                self.p.slide_layouts.remove(lay)
        self.titled, self.blank = self.p.slide_layouts
        geo = dict(x=self.margin, y=.55, w=13.333 - 2 * self.margin, h=.9, size=30, color='dk1', bold=True, align='left', anchor='top') | title
        num = dict(x=13.333 - self.margin - 1, y=6.95, w=1, h=.3, size=12, color='dk1', bold=False, align='right', anchor='middle') | (number or {})
        for lay in (self.p.slide_master, self.titled, self.blank):
            for ph in list(lay.placeholders):
                kind = str(ph.placeholder_format.type)
                if 'SLIDE_NUMBER' in kind and number is not None:
                    self._placeholder(ph, num)
                elif 'TITLE' in kind:
                    self._placeholder(ph, geo)
                elif lay is not self.p.slide_master or 'BODY' not in kind:
                    ph._element.getparent().remove(ph._element)

    def _placeholder(self, ph, g):
        ph.left, ph.top, ph.width, ph.height = I(g['x']), I(g['y']), I(g['w']), I(g['h'])
        c = g['color']
        clr = f'<a:schemeClr val="{dict(dk1="tx1", lt1="bg1", dk2="tx2", lt2="bg2").get(c, c)}"/>' if c in THEME else f'<a:srgbClr val="{c.lstrip("#").upper()}"/>'
        body = ph._element.txBody
        bp = body.find(qn('a:bodyPr'))
        for child in list(bp):
            bp.remove(child)
        for side in ('lIns', 'rIns', 'tIns', 'bIns'):
            bp.set(side, '0')
        bp.set('anchor', dict(top='t', middle='ctr', bottom='b')[g['anchor']])
        ls = body.find(qn('a:lstStyle'))
        for child in list(ls):
            ls.remove(child)
        ls.append(parse_xml(f'<a:lvl1pPr {nsdecls("a")} marL="0" indent="0" algn="{dict(left="l", center="ctr", right="r")[g["align"]]}"><a:lnSpc><a:spcPct val="105000"/></a:lnSpc>'
                            f'<a:spcBef><a:spcPts val="0"/></a:spcBef><a:buNone/><a:defRPr sz="{int(g["size"] * 100)}" b="{int(g["bold"])}" cap="none"><a:solidFill>{clr}</a:solidFill></a:defRPr></a:lvl1pPr>'))

    # ── 网格：12 栏，span 相加不必等于 12，用来对齐不是用来填满 ──
    def col(self, start, span):
        """第 start 栏起、跨 span 栏 → (x, w)。start 从 1 数。"""
        one = (self.W - 2 * self.margin - 11 * self.gutter) / 12
        return self.margin + (start - 1) * (one + self.gutter), span * one + (span - 1) * self.gutter

    # ── 页 ──
    def slide(self, title=None, notes='', bg=None, layout=None, number=None, title_at=None):
        """title_at=(x, y, w, h) 让这一页的标题挪位；bg 是颜色，铺图用 image()；number 默认只在有标题的页放页码。"""
        lay = layout or (self.titled if title else self.blank)
        s = self.p.slides.add_slide(lay)
        if title and s.shapes.title is not None:
            s.shapes.title.text = title.replace('\n', '\v')
            if title_at:
                t = s.shapes.title
                t.left, t.top, t.width, t.height = map(I, title_at)
        if bg:
            fill(s.background, bg)
        if number if number is not None else title:
            for ph in lay.placeholders:
                if 'SLIDE_NUMBER' in str(ph.placeholder_format.type):
                    s.shapes._spTree.append(copy.deepcopy(ph._element))
        if notes:
            s.notes_slide.notes_text_frame.text = notes
        return s

    # ── 字 ──
    def text(self, s, x, y, w, h, paras, size=18, color='dk1', bold=False, align='left', anchor='top', line=1.15, after=0, wrap=True, name=None):
        """paras：字符串，或段落列表；段落可以是字符串，或 [(文字, dict(size=, color=, bold=, latin=, ea=)), …] 混排。"""
        t = s.shapes.add_textbox(I(x), I(y), I(w), I(h))
        if name:
            t.name = name
        self.write(t.text_frame, paras, size, color, bold, align, anchor, line, after, wrap)
        return t

    def write(self, f, paras, size, color, bold=False, align='left', anchor='top', line=1.15, after=0, wrap=True, inset=0):
        f.word_wrap, f.vertical_anchor = wrap, ANCHOR[anchor]
        f.margin_left = f.margin_right = f.margin_top = f.margin_bottom = I(inset)
        for i, para in enumerate([paras] if isinstance(paras, str) else paras):
            g = f.paragraphs[0] if i == 0 else f.add_paragraph()
            g.alignment, g.line_spacing, g.space_after = ALIGN[align], line, Pt(after)
            for r in ([para] if isinstance(para, (str, tuple)) else para):
                txt, o = (r, {}) if isinstance(r, str) else r
                run = g.add_run()
                run.text = txt
                run.font.size, run.font.bold = Pt(o.get('size', size)), o.get('bold', bold)
                paint(run.font.color, o.get('color', color))
                rpr = run._r.get_or_add_rPr()
                rpr.set('lang', 'zh-CN')
                for tag in ('latin', 'ea'):                      # 不指定就跟主题字体走，中英文各走各的
                    if o.get(tag):
                        rpr.append(rpr.makeelement(qn(f'a:{tag}'), {'typeface': o[tag]}))

    # ── 图形 ──
    def box(self, s, x, y, w, h, color='accent1', line=None, weight=1, shape=MSO_SHAPE.RECTANGLE, text=None, name=None, **kw):
        b = s.shapes.add_shape(shape, I(x), I(y), I(w), I(h))
        return self._finish(b, color, line, weight, text, name, kw)

    def poly(self, s, points, color='accent1', line=None, weight=1, closed=True, name=None):
        """自由形状：[(x, y), …]。斜切的色块、数据画成的地形、箭头带都靠它。"""
        fb = s.shapes.build_freeform(I(points[0][0]), I(points[0][1]), scale=1.0)
        fb.add_line_segments([(I(a), I(b)) for a, b in points[1:]], close=closed)
        return self._finish(fb.convert_to_shape(), color, line, weight, None, name, {})

    def _finish(self, b, color, line, weight, text, name, kw):
        fill(b, color)
        fill(b.line, line)
        if line:
            b.line.width = Pt(weight)
        for e in b._element.iter(qn('a:effectRef')):             # 去掉主题自带的阴影
            e.set('idx', '0')
        if name:
            b.name = name
        if text:
            self.write(b.text_frame, text, **(dict(size=18, color='lt1', align='center', anchor='middle', inset=.1) | kw))
        return b

    def pattern(self, shape, name, fg, bg):
        """图案填充：name 用 MSO_PATTERN 的成员名，如 WIDE_UPWARD_DIAGONAL、PERCENT_20。区分「预计」和「已发生」不用靠换色。"""
        shape.fill.patterned()
        shape.fill.pattern = getattr(MSO_PATTERN, name)
        paint(shape.fill.fore_color, fg)
        paint(shape.fill.back_color, bg)

    def rule(self, s, x1, y1, x2, y2, color='dk1', weight=1, dash=None):
        ln = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, I(x1), I(y1), I(x2), I(y2))
        paint(ln.line.color, color)
        ln.line.width = Pt(weight)
        if dash:
            ln.line.dash_style = dash
        return ln

    def image(self, s, path, x, y, w, h, focus=(.5, .5), alt=''):
        """裁满 w×h 不变形；focus 是要留在画面里的那个点（0–1）。裁切是原生的，对方可以在 PowerPoint 里重新挪。"""
        pic = s.shapes.add_picture(str(path), I(x), I(y), I(w), I(h))
        with Image.open(path) as im:
            iw, ih = im.size
        keep = (w / h) / (iw / ih)
        if keep < 1:
            a = min(max(focus[0] - keep / 2, 0), 1 - keep)
            pic.crop_left, pic.crop_right = a, 1 - keep - a
        else:
            a = min(max(focus[1] - 1 / keep / 2, 0), 1 - 1 / keep)
            pic.crop_top, pic.crop_bottom = a, 1 - 1 / keep - a
        pic._element.nvPicPr.cNvPr.set('descr', alt)
        return pic

    # ── 原生图表：右键「编辑数据」能改 ──
    def chart(self, s, kind, cats, series, x, y, w, h, colors, fmt='General', size=16, label_size=None, label_colors=None, color='dk1',
              labels=True, highlight=None, gap=45, vmax=None, vmin=0, legend=False, name=None):
        """kind：column / bar / stacked / stacked_bar / line。series：{系列名: 数值}；highlight：{第几个数据点: 颜色}（只对第一个系列）。
        默认样式全部去掉：没有网格线、数值轴、边框，数字直接标在图上；要参考线就自己用 rule() 画一条有意义的。"""
        cd = CategoryChartData(number_format=fmt)
        cd.categories = cats
        for n, v in series.items():
            cd.add_series(n, v)
        gf = s.shapes.add_chart(CHART[kind], I(x), I(y), I(w), I(h), cd)
        gf.name = name or '图表'
        c = gf.chart
        c.has_title, c.has_legend = False, legend
        c.font.size = Pt(size)
        paint(c.font.color, color)
        va, ca, plot = c.value_axis, c.category_axis, c.plots[0]
        va.visible = va.has_major_gridlines = False
        va.minimum_scale, va.maximum_scale = vmin, vmax
        ca.major_tick_mark, ca.tick_label_position = TM.NONE, TL.LOW
        ca.format.line.fill.background()
        if 'bar' in kind:
            ca.reverse_order = True                              # 条形图默认倒着排，第一项会跑到最下面
        if kind != 'line':
            plot.gap_width = gap
            plot.overlap = 100 if 'stacked' in kind else 0
        for i, ser in enumerate(plot.series):
            c0 = colors[i % len(colors)]
            if kind == 'line':
                ser.smooth = False
                paint(ser.format.line.color, c0)
                ser.format.line.width = Pt(3)
                ser.marker.style = -4142
            else:
                fill(ser.format, c0)
                for j, hc in (highlight or {}).items() if i == 0 else ():
                    fill(ser.points[j].format, hc)
            if labels:
                d = ser.points[len(cats) - 1].data_label if kind == 'line' else ser.data_labels   # 折线只标最后一个点
                d.position = LP.RIGHT if kind == 'line' else LP.CENTER if 'stacked' in kind else LP.OUTSIDE_END
                if kind == 'line':
                    v = list(ser.values)[-1]
                    d.text_frame.text = f'{v:.{len(fmt.split(".")[1].rstrip("%")) if "." in fmt else 0}%}' if fmt.endswith('%') else f'{v:,.10g}'
                    font = d.text_frame.paragraphs[0].runs[0].font
                else:
                    d.show_value, d.number_format, d.number_format_is_linked = True, fmt, False
                    font = d.font
                font.size, font.bold = Pt(label_size or size + 4), True
                paint(font.color, (label_colors or [c0 if kind == 'line' else color])[i % len(label_colors or [0])])
        return c

    def save(self, path, title=''):
        self.p.core_properties.title, self.p.core_properties.author = title, ''
        self.p.save(path)
