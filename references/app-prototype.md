# App 原型

做 iOS、Android、移动 App 的界面原型时读。微信小程序先读 `references/modules/miniprogram.md`，这里的形态先行、真图、展示板照用；上架宣传图走 `references/modules/appstore.md`。

App 原型是演示现场：用户会点、会把它发给别人看。所以交出去的是**一块有构图的展示板，上面 4–6 台手机每一台都能点**。这个形态不用问用户；他明说「只要静态图」或「只走一条流程」时再改。

## 先定主屏形态，再画屏

动手前先回答：**这个 App 管的那件事，在现实里长什么样？** 一天是一条有长短的时间线，潮水是一条曲线，相机是一台有拨杆的机器。两届 App Store Awards 入围作品里做得出色的，主屏几乎都不是「导航栏＋卡片列表＋底部五个 tab」，而是从那个形状里长出来的。

构思候选时翻 `references/app-paradigms.md`（八条范式，总览图 `assets/style-specimens/sheet-paradigm.jpg`）。现实参照用真 App：`python3 "$HD/scripts/appstore_shots.py" <id 或名字…>` 取商店截图拼成参考板，id 在那份文件末尾。

每张方向卡写清这六件，三个方向至少三件不一样：

| 定什么 | 问自己 |
|---|---|
| 主屏形态 | 列表、一个场景、一个大数、一面内容墙，还是一条时间线？ |
| 签名处 | 用户每天碰得最多的那一下，在这里长成什么只有这里才有的样子？ |
| 数据的形状 | 最重要的那份数据是胶囊、环、曲线、水位，还是就该是一张表？ |
| 颜色回答什么 | 彩色在这个 App 里只用来分清哪一件事？ |
| 嗓音 | 字体和文案是谁在说话？按钮和空状态写的是这个产品才会说的话吗？ |
| 密度 | 卖点是智能、数据、上下文感知（AI 工具、健康、记账、Tracker）时，每屏放得出几处这个产品才算得出来的信息：推断、关联、对话片段？其他类型少一层容器往往更好 |

签名处值得花掉一半的力气：把它做到能单独截图发出去，其余地方朴素一点没关系。用力平均的界面，看完记不住任何一屏。

## 屏里的内容

- **用用户给的真东西。** 他给了人名、店名、价格、课表，屏里出现的就是这些，几屏之间对得上：首页的订单点进详情还是那一单，合计等于各项相加。没给的按题材编一套合理的，交付时说一句哪些是示例；头像、名字别用「张三」「User 1」。
- **该是图的地方放真图**：菜品、商品、场景、角色、地图上的地点。来源顺序见 `references/materials.md`。先问「去掉这张图，信息少了吗」——笔记列表的封面、设置页的风景 banner 去掉没有损失，就别加，那是装饰。
- **状态画得出来**：空状态、加载、已完成、出错，挑跟主流程有关的做成能切到的状态。用户最先点的往往是你没做的那个按钮。

## 每台手机都是一个小状态机

`references/react-setup.md` 有单文件起手模板。骨架：

```jsx
function AppPhone({ initial }) {            // 每台一份独立状态，起始落在自己负责的那一屏
  const [screen, setScreen] = useState(initial);
  const [sheet, setSheet] = useState(null); // 弹层
  return (
    <IosFrame>
      {screen === 'today' && <Today onOpen={setSheet} onTab={setScreen} />}
      {screen === 'log' && <Log onTab={setScreen} />}
      {sheet && <Sheet item={sheet} onClose={() => setSheet(null)} />}
    </IosFrame>
  );
}

<Showboard layout="hero" theme={{ /* 这个方向自己的底色、字色、点缀、字体 */ }}
  title="App 名" lede="一两句：这个方向的形态从哪来"
  screens={[
    { label: '今天', note: '打开第一眼看到什么', main: true, node: <AppPhone initial="today" /> },
    { label: '记录', note: '…', node: <AppPhone initial="log" /> },
    // 4–6 台，覆盖核心功能面；再多的屏从 tab 或列表点进去
  ]} />
```

能点的东西要有反应：tab 切得过去，开关拨得动，列表项点得开，加减数字会变，弹层关得掉。

## 展示板是这个方向的第一张海报

五六台等大手机等距排一排，盲选里不管界面多好，用户的评价都是「太规整，太无聊了」。`assets/showboard.jsx` 有三种算好位置的摆法，三个方向各用一种，构图自然就不同：

| `layout` | 构图 | 适合 |
|---|---|---|
| `hero` | 最能代表这个 App 的那一屏放大，其余缩小错落在旁边 | 几乎都适用 |
| `flow` | 按真实任务顺序摆，连线上写「点了哪里」（`screens[i].via`） | 有一条主流程：下单、记录、出差 |
| `closeup` | 一个组件放大两三倍放中间 | 签名处值得凑近看 |

组件只是起点，按这个方向改：底板用使用语境（真图、题材的颜色、材质），暗色方向用暗底板；标题区用这个方向自己的字体。单台显示宽度不小于 300px，再小就看不清字。

## 设备外壳

iPhone 用 `assets/ios_frame.jsx`，Android 用 `assets/android_frame.jsx`：整段贴进页面，屏组件放进去，内容自动从状态栏下面开始。不要自己画灵动岛、状态栏、底部横条——岛是固定的 124×36，自己画的十有八九压住时间或第一行内容。整屏一个颜色或顶上是照片时传 `screenBg`，否则顶上会留一条白。要别的机型就改组件里的常量。

## 做完看什么

1. 三个方向：`python3 "$HD/scripts/hd.py" drafts dir-1.html dir-2.html dir-3.html --kind app`，逐张打开截图。
2. 选定打磨完、交付前用 Playwright 真点一遍：每台手机切一次 tab、进一次详情、开关一次弹层，确认 `pageerror` 为 0。静态截图看不出点了没反应。
3. 收工：`python3 "$HD/scripts/hd.py" finish <文件> --kind app --project <项目名>`。
