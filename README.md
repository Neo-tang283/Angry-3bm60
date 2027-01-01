# Angry-3bm60

<details>
<summary>中文</summary>

把炮弹装进弹弓，对准BVVD的脸——用战雷玩家最熟悉的物理，发泄最朴素的愤怒。这是一款炮弹打击BVVD的泄愤小游戏，灵感来自愤怒的小鸟，讽刺拉满，怒火管够。

## 快速开始

**方式一:exe(免安装)**

整个 `dist/angry3bm60/` 文件夹拷走,双击里面的 `angry3bm60.exe`。
exe 旁边必须带着 `data/`(`shells.csv`、`shells_intro.csv`、`armors.csv`)、`levels.json`、`pic/`、`sound/` 这几样数据文件(默认已放好)。改 CSV 不用重新打包,改完重开游戏即生效。

**方式二:直接运行源码**

需要 Python 3.10+(开发环境 3.12)和唯一第三方依赖 pygame:

```bash
pip install -r requirements.txt
python angry3bm60.py
```

数据文件(`data/` 下三个 CSV、`pic/`、`sound/`、`font/`)与脚本同目录即可;`levels.json` 没有会自动生成默认关卡。字体随包放在 `font/`(微软雅黑常规/粗体),缺失时自动回退到系统字体。BGM/音效文件缺失会自动跳过,不影响游戏。

## 游玩操作

| 操作 | 按键/鼠标 |
|---|---|
| 主菜单开始 | 空格 / 回车 / 点按钮 |
| 主菜单设置 | 点带小齿轮的"设置"按钮 → "界面语言/language"与"成员组语音"两个下拉菜单(存 `settings.json`) |
| 选关 | 滚轮翻页,点卡牌进入;ESC 回菜单 |
| 换弹 | 滚轮 / 数字键 1-9(本关弹舱内序号)/ 点底部弹药图标 |
| 瞄准 | 按住弹弓上的炮弹拖拽(最大拉距=满初速) |
| 发射 | 松开鼠标(拉距太小视为取消) |
| 导弹制导 | 发射后移动鼠标,导弹朝鼠标转向(鼠标在弹尾一侧时不转) |
| 攻顶导弹起爆 | 飞行中**再次点击**=指令起爆,向下射流击顶 |
| 看弹种详情 | 点右上角大图标 |
| 重开本关 | R |
| 胜利后下一关 | N |
| 返回选关 | ESC 或左下角"返回"按钮 |
| 结算画面 | 下部按钮: 退出 / 重试本关 / 下一关(仅胜利时) |
| BGM 开关 | 右下角音符按钮 |

胜利条件:清光本关全部 BVVD。弹药打光还有漏网 = 失败。胜负要等场上全部结算完才宣布:炮弹落地/出界、待殉爆弹药架闪完、爆炸扇形与闪光、飘字、以及所有坠落/滑动/推挤静止之后。

- **摧毁单位提示**:每当有 BVVD 阵亡(任何形式:爆炸/压死/砸死/互砸/弹药架压死),屏幕中央往上 1/5 处突然出现"摧毁单位"(白字红描边,不加粗,37px),停留 1.5 秒后用 0.5 秒渐隐。
- **成员组语音**:只要有 BVVD 阵亡,过 1 秒后随机播放一条 `sound/crew/<语种>/` 下的语音(当前有 `de`、`en`、`ru`:target1~9);播放过程中再有 BVVD 阵亡不会叠加新一轮,播放完之后又有阵亡才再播。语种在主菜单"设置"里选。
- **界面多语言**:主菜单"设置"里"界面语言/language"可选 `zh-中文` / `en-English` / `ru-Русский`,界面文字、炮弹简介与特性、装甲显示名都会按当前语言切换(炮弹名称保持不变);缺译文时回退中文。
- **任务完成/失败**:屏幕上下三分、距顶 1/3 处显示"任务完成"/"任务失败"(白字,不加粗,无描边,37px),等"摧毁单位"提示渐隐完再出现;失败时下面换行用约一半字号再写一行"胜败乃兵家常事，但是下一次我们会赢回来的"。结算画面下部有三个按钮:**退出**(退出箭头图标,回选关,同 ESC)、**重试本关**、**下一关**(仅胜利时显示);R / N 快捷键仍然有效。
- **左下角返回按钮**:全模式常驻(相当于 ESC):选关/设置→主菜单,作战→选关,编辑器→先关弹药面板/退出改名,再回主菜单。

## 关卡设计操作

主菜单进"关卡设计"。工具切换:数字键 **1 装甲 / 2 BVVD / 3 弹药架 / 4 钉子 / 5 删除**(或点工具栏按钮)。

- **画装甲板**:装甲工具下按住拖拽,拖拽方向=板角度,松开成板(拖太短不生成)。滚轮调等效厚度:≥20mm 时 ±10,<20mm 时 ±1。
- **厚度换算滑条**:编辑器最左侧竖直滑条(圆形滑块),调本关的 mm→px 换算系数(0.01–0.3,默认 0.1):装甲显示/碰撞厚度 = 厚度mm × 此系数;每关独立保存,拖动即时生效。
- **选材质**:点材质条,或鼠标压在材质条上滚轮横滚。
- **贴爆反**:选爆反材质后**点击**即可,自动吸附(贴装甲板表面平行 / 贴 BVVD 表面切向)。
- **放 BVVD**:点击放置,滚轮调半径(10-30)。
- **放弹药架**:弹药架工具下按住拖拽,**起点-终点连线为对角线**画出长方形,松开成架。滚轮调装药量(1g-5kg):>1kg 每 1kg 步进、>200g 每 100g、>20g 每 10g、<20g 每 1g(与装甲厚度同款策略)。
- **放钉子**:钉子工具下**点击**放一颗钉子(固定点)。经过该点的装甲板/弹药架(连同与它固定连接的整组)被钉住不再坠落,并可作为静态支撑托住别的板/架;对 BVVD 无效(不碰撞、不支撑、不阻挡)。删除工具下点钉子可删。
- **删除**:点击要删的 BVVD、装甲板或弹药架。
- **弹舱**:点"弹药"按钮打开面板——左栏=全部弹种,点击=加 1 发;右栏=本关弹舱,点击=删 1 发;两栏滚轮滚动。左栏弹种上悬停 ≥2 秒弹出该弹信息卡。
- **改名**:点"改名"按钮,支持中文输入法,最长 20 字符;回车或点输入框外=确认,ESC=取消。
- **保存**:S 随时保存(改弹舱/改名/新建也会自动保存)。
- **清空本关**:X。
- **关卡槽位**:关卡数无上限,点槽位切换,槽位行上滚轮横滚;顶部完整显示 4 个槽位,还有前后关卡时在左右边缘露出相邻槽位一小条(可点,点中自动滚到完整可见);"新建"按钮固定在槽位行右侧。
- **退出**:ESC(先关弹药面板,再退模式)。

## 自定义 BGM 与音效

**BGM 怎么轮播**:游戏启动时扫描 `sound/` 文件夹,文件名以 `bgm-` 开头(大小写不限)、后缀为 `.mp3` / `.wav` / `.ogg` 的全部认作 BGM,**按文件名字母顺序**播放;一首放完自动切下一首,播到列表末尾再从头循环(不是随机)。音量固定压在 0.5(给音效让位),右下角音符按钮随时开关。

**加/换自己的歌**:

1. 把音频文件放进 `sound/` 文件夹;
2. 改名成 `bgm-开头`,比如 `bgm-我的歌.mp3`——**前缀 `bgm-` 必须保留**,丢了就不会被识别(后缀随意,三种都认);
3. 不想再播某首:把文件名前缀 `bgm-` 删掉,或直接挪出 `sound/`,下次启动生效。

文件名就是播放顺序,想让哪首先放就把 `bgm-` 后面那段按字母排前面(如 `bgm-01a.mp3`、`bgm-02b.mp3`)。损坏/读不了的文件会被自动跳过,不会卡住队列。

**音效**:`sound/soundeffect/` 里的文件按**文件名(不含扩展名)**对应事件,同规则支持 mp3/wav/ogg:`launch`=发射、`boom`=爆炸、`penetrate`=击穿、`nonpen`=未穿/跳弹、`bvvdboom`=BVVD 阵亡。换掉同名文件即换音效。

**成员组语音**:`sound/crew/<语种>/` 文件夹下的全部 mp3/wav/ogg 会在启动时加载,每次触发随机播一条。当前有 `de`(target1~8)、`en`(target1~8)、`ru`(target1~9)。以后加语种:直接在 `sound/crew/` 下建新文件夹(如 `cn/`)放音频即可,主菜单"设置"的下拉菜单会自动扫描 `sound/crew/` 下的所有子文件夹并按字母顺序列出(默认取第一个,设置存 `settings.json`)。

## 弹种是什么、怎么打

每发弹的核心数据是三样:**动能穿深**(pen,撞击时硬穿的毫米数)、**爆炸穿深**(jet_pen,起爆时的威力)、**爆炸扇形角**(boom_ang,伤害朝哪个方向铺开)。

| 类别 | 代表弹 | 效果 |
|---|---|---|
| AP / APBC 实心穿甲 | M79、BR-240SP | 纯动能,全靠穿深硬穿,没有后效 |
| APC / APCBC / APHEBC / APHE 穿甲榴弹 | PzGr 39、M62、BR-471 | 动能穿甲+少量装药:引信要撞上**不薄于 fuze_mm** 的板才打火(薄板直接穿过继续飞),穿透后在板后内爆一个全圆(0-360°)小爆炸 |
| APCR / APDS / APFSDS 硬芯/脱壳/钢针 | PzGr 40、M392A2、3BM60 | 高速高穿深纯动能;APCR 钝头转正为负值(大角度更容易跳) |
| HE 榴弹 | 3OF45、M107 | 装药巨大,引信瞬发,全圆爆炸;爆炸半径∝装药量立方根(封顶 8m)。穿不透厚板但隔板炸人、清裸奔 BVVD 一大片 |
| HESH 碎甲 | T152 | 糊在装甲表面瞬爆,半圆(−90°~90°)爆炸,爆炸穿深极高,吃"爆炸等效" |
| HEAT / HEAT-FS 破甲 | M456、M830 | 金属射流:窄扇(−10°~10°)高穿深;每穿一层板穿深**减半**,贯穿后掉速少 |
| ATGM 导弹 | MILAN、TOW-2 | 发射后鼠标制导;撞击起爆射流 |
| 串联破甲(jet_n=2) | 9M117M1、TOW-2A | 两股射流先后炸:前股开洞(比如引爆爆反),后股对着"开洞后的构型"再判一次,专治爆反 |
| ATGM-T 攻顶 | TOW-2B | 飞行中再次点击指令起爆,固定向下扇形(*75°-105°),从头顶砸 |

**引信灵敏度(fuze_mm)**:撞上的板厚度 ≥ 灵敏度才起爆;灵敏度 ≤1mm 的瞬发弹永不跳弹,大口径穿甲榴弹(9-19mm)打薄板/木头可能不炸直接穿过去。

**跳弹(rico)**:入射角超过"表值×系数"必然跳弹。打 BVVD 的跳弹角单独打折(更容易跳)。

**爆炸怎么判**:起爆点朝扇形角均匀射出 36 条射线,每条逐层扣装甲等效(每穿一层再减半);射线扫到 BVVD 即杀,爆心圆内全杀,中间隔板能挡住(躲板后=活)。爆炸半径∝装药立方根,再小的装药也保底 1.5m。

## 装甲特性

| 装甲 | 特性 |
|---|---|
| 轧压均质 | 基准装甲钢,厚度倍率 0.9(同样等效厚度画出来最薄) |
| 铸造 | 厚度倍率 1.0 |
| 木头 | 厚度倍率 10——同等效下实厚是钢的 10 倍;但**爆炸等效只有 0.1 倍,基本不挡爆炸** |
| 爆反(ERA) | 固定 50mm 块体(不随厚度滚轮变);**被任何弹种命中即引爆自身报废**=替宿主挡一发;贴附在装甲板表面或 BVVD 表面;没有重量,不参与任何物理(不托板、不下坠、不支撑);对爆炸/射流按 5 倍爆炸等效参与判定 |

其他规则:

- 装甲板会被大威力爆炸**整块炸毁消失**(射流逐层削到尽头也断);悬停可看"材质 等效mm"标注,已炸毁的板不再显示。
- 板断了会**往下塌**,塌下来砸到 BVVD(或别的板)速度够大会**砸死**。
- BVVD 之间、板与 BVVD 之间有库仑摩擦(陡坡会滑,缓坡能停),可以搭斜坡让它们自己滚下去。

## 弹药架

独立于装甲/BVVD 的军绿色弹药箱(顶盖+四角加固件+提手+铆钉)。装药量是唯一变量(1g-5kg),决定默认尺寸(200g→36px 基准,1kg→80px,5kg→180px 封顶);编辑器里拖拽画出的长方形宽高以拖拽对角线为准。

- **殉爆判定**:炮弹**剩余动能穿深 > 弹药架当前剩余抗穿深**(初始 `RACK_KE_TH`=20mm,随挡下递减)或**剩余爆炸穿深 > `RACK_HE_TH`**(10mm)→ 进入待殉爆状态:随机等待 0.30-0.50 秒、期间红色闪烁两次后殉爆消失,按装药量放一次全圆爆炸(0-360 写死),半径=中心起算半径(∝装药立方根,与 HE 弹同款公式,封顶 8m)+ 0.5×弹药架对角线长度(从箱体边缘起算),爆炸穿深按 HE 经验关系 `32×装药kg^(1/3)` 反推。
- **挡下**:动能穿深不超过当前抗穿深、爆炸穿深不超过 10mm → 不殉爆,弹药架挡下炮弹并扣除本次动能穿深;剩余抗穿深 > 初始值一半时箱体变淡黄,≤ 一半时变淡红。爆炸穿深不足时不扣值、不变色。
- **重力碰撞**:与装甲板同款竖直刚体求解器;落地速度超过 `CRUSH_SPD`(9.0,与 BVVD 砸死同款)也会殉爆。
- **与装甲碰撞**:架可以落在装甲板上被托住(不穿板);关卡初始与架重叠的板视为固定连接(同装甲板叠合口径),一起坠落不互相挤开;上方板高速砸下(相对速度>CRUSH_SPD)架殉爆。
- **与 BVVD 碰撞**:架顶面可以托住 BVVD;架压到 BVVD 头顶 1/3 圆弧=压死(与板压头同款)。
- 殉爆爆炸会杀 BVVD、炸板,隔板保护同样生效(躲板后=活);爆炸波及其他弹药架时同样按穿深路径判定连锁殉爆。

## 钉子

钉子 = 固定在关卡某一点的锚点(编辑器 4 号工具,点击放置)。经过该点的装甲板/弹药架被钉住:整块(及与它固定连接的整组)不再坠落,并且可以作为静态支撑托住落在上面的其他板/架。对 BVVD 无效——不碰撞、不支撑、不阻挡,钉在 BVVD 身上也照常坠落。钉子对装甲板/弹药架是"整组固定"而非单点铰接(当前物理只有竖直平移,没有转动自由度)。

## 修改游戏变量获得更多体验

所有手感系数集中在 `angry3bm60.py` 顶部"游戏手感系数"区(约 36-64 行),改完重开即生效:

| 变量 | 默认 | 作用 / 调节方向 |
|---|---|---|
| `G_MULT` | 1400 | 重力放大:越大弹道越弯、下坠越猛 |
| `SLOWMO` | 30 | 慢放倍率:越小越慢(50=更慢动作,10=接近实时) |
| `MAX_DRAG` / `POWER_BASE` | 80 / 1.0 | 拉弓距离与力度:决定满拉初速手感 |
| `RICO_K` / `RICO_K_PIG` | 0.9 / 0.7 | 强制跳弹角系数:越小越容易跳(1.0=完全按表) |
| `FRICTION_MU` | 0.17 | BVVD 摩擦:0.17≈9.6° 以下坡自锁;想 15° 坡停稳调 0.27 |
| `CRUSH_SPD` | 9.0 | 砸死速度阈值:调小=塌板更容易砸死;弹药架落地超此速度也殉爆 |
| `BLAST_FILL_K` / `BLAST_MAX_M` / `BLAST_MIN_M` | 4 / 8 / 1.5 | 爆炸半径:装药立方根系数 / 上限 / 保底 |
| `ARMOR_HP_K` | 1.6 | 板结构强度:只有射流能削,越大越抗炸断 |
| `CHEM_PIERCE_SLOW` | 0.8 | 化学能贯穿后每层掉速比 |
| `PENE_KEEP_FRAC` / `PENE_LOSS_K` | 0.20 / 1.3 | 动能穿透速度衰减:穿深富余越多掉速越少 |
| `JET_T` / `JET_GROW` | 40 / 12 | 射流扇形渐隐总帧数 / 伸展用帧数:越大越慢镜头 |
| `JET_SEQ_GAP` | 10 | 串联两股射流的起始帧差:调小更连贯,≥JET_T 时前股画完才出后股 |
| `JET_RAYS` | 36 | 扇形采样射线数:影响判定精细度 |
| `RACK_KE_TH` / `RACK_HE_TH` | 20 / 10 | 弹药架初始抗动能穿深 / 爆炸射流殉爆阈值(mm):动能穿深>当前抗穿深或爆炸穿深>阈值=殉爆;动能不足则挡下并扣抗穿深(>半黄/≤半红) |
| `BOOM_T` | 22 | 爆炸闪光动画帧数 |
| `GUIDE_TURN` / `GUIDE_ACC` / `GUIDE_MAXSP` / `GUIDE_LIFE` | 3.5 / 0.05 / 5.0 / 390 | 导弹转向速度 / 加速 / 极速 / 自毁时间 |
| `MM2PX` | 0.1 | 装甲尺寸比例默认值:1mm=多少像素(每关可在编辑器左侧滑条单独调,存 `levels.json` 的 `mm2px`) |
| `PROX_R_M` | 2.5 | 近炸引信半径(预留功能,当前弹表未启用) |

**改数据表**:数据都在 `data/` 文件夹——弹种在 `shells.csv`,炮弹简介与短特性在 `shells_intro.csv`(按炮弹名映射,列为 `name,en,zh,ru,trait_en,trait_zh,trait_ru`,简介每格用 `|` 分行),装甲在 `armors.csv`(末尾 `zh,ru,en` 三列为显示名),字段说明都写在各自表头的注释行里。要点:

- `pen` 只管动能穿深;**所有爆炸威力统一填 `jet_pen`**(榴弹/碎甲填爆炸威力、破甲填静破甲、纯动能填 NULL)。
- `boom_ang` 格式:`0-360` 全圆(榴弹/内爆)、`-90-90` 半圆(碎甲)、`-10-10` 窄扇(射流)、`*` 前缀=固定水平坐标系不随装甲法线转(攻顶 `*75-105`)。
- `jet_n` = 爆炸次数:0=不爆、1=一次、2=串联、3=三连。
- 新增弹种只需在 `shells.csv` 加一行、在 `shells_intro.csv` 加一行简介/特性、在 `pic/` 放同名图标;弹种图标按"炮口朝上"绘制,发射时自动旋转。

> ⚠️ **别用 Excel 改这些 CSV**:Excel 会把 `-90-90` 这类单元格当公式算成 `-180`。用记事本/VS Code 改,或把单元格先设为文本格式。改完检查爆炸扇形角是否还解析得回原值。

## 文件结构

```
angry3bm60.py          主程序(所有逻辑+可调常数)
data/shells.csv        弹种表(54弹, 表头含字段说明)
data/shells_intro.csv  炮弹简介与特性多语言表(按炮弹名映射)
data/armors.csv        装甲表(4种, 含 zh/ru/en 显示名)
levels.json            关卡存档(编辑器读写)
settings.json          设置存档(界面语言/成员组语音语种, 改设置时生成)
pic/                   图标资源
sound/                 BGM 与音效(sound/crew/<语种>/ 成员组语音: de/en/ru)
font/                  字体
```

</details>

<details>
<summary>English</summary>

Load a shell into the slingshot and aim it at BVVD's face — using the physics War Thunder players know best to vent the most primal anger. This is a stress-relief game about hitting BVVD with shells, inspired by Angry Birds, packed with satire and plenty of rage.

## Quick Start

**Option 1: exe (no install)**

Copy the whole `dist/angry3bm60/` folder and double-click `angry3bm60.exe` inside it.
The exe needs these data files next to it: `data/` (`shells.csv`, `shells_intro.csv`, `armors.csv`), `levels.json`, `pic/`, `sound/` (already in place by default). Editing the CSVs does not require repackaging — just restart the game.

**Option 2: run from source**

Requires Python 3.10+ (developed on 3.12) and one third-party dependency, pygame:

```bash
pip install -r requirements.txt
python angry3bm60.py
```

Data files (the three CSVs under `data/`, `pic/`, `sound/`, `font/`) just need to be in the same directory as the script; `levels.json` is generated with a default level if missing. Fonts ship in `font/` (Microsoft YaHei Regular/Bold) and fall back to system fonts if missing. Missing BGM/SFX files are skipped automatically and do not affect gameplay.

## Controls

| Action | Key / Mouse |
|---|---|
| Start from main menu | Space / Enter / click button |
| Main menu settings | Click the "Settings" button with the small gear → two dropdowns: "Interface Language/language" and "Crew Voice", saved to `settings.json` |
| Level select | Scroll wheel to page, click a card to enter; ESC back to menu |
| Switch shell | Scroll wheel / number keys 1-9 (index in this level's ammo bay) / click ammo icons at the bottom |
| Aim | Hold and drag the shell on the slingshot (max pull = full muzzle velocity) |
| Fire | Release mouse (too short a pull cancels) |
| Missile guidance | After launch, move the mouse; the missile steers toward it (does not turn when the mouse is behind the tail) |
| Top-attack missile detonation | **Click again** in flight = command detonation, firing a downward jet onto the top |
| Shell details | Click the large icon at top right |
| Restart level | R |
| Next level after victory | N |
| Back to level select | ESC or the "Back" button at bottom left |
| Result screen | Bottom buttons: Exit / Retry / Next Level (victory only) |
| BGM toggle | Music note button at bottom right |

Victory condition: destroy every BVVD in the level. Out of ammo with survivors left = defeat. Victory/defeat is only declared after everything on the field has settled: shells landed/left the screen, pending-detonation ammo racks finished flashing, explosion fans and flashes, floating text, and all falling/sliding/pushing has come to rest.

- **Target destroyed notice**: whenever a BVVD dies (by any means: explosion/crushed/smashed/mutual smashing/ammo rack crush), "Target destroyed" suddenly appears 1/5 of the screen height above center (white text with red outline, not bold, 37px), stays for 1.5 seconds, then fades out over 0.5 seconds.
- **Crew voice**: whenever a BVVD dies, after 1 second a random voice line from `sound/crew/<language>/` plays (currently `de`, `en`, `ru`: target1~9); if more BVVD die while it is playing, no new round stacks — it only plays again after the current one finishes. The language is chosen in "Settings" on the main menu.
- **UI multi-language**: in "Settings", "Interface Language/language" offers `zh-中文` / `en-English` / `ru-Русский`. UI text, shell intros and traits, and armor display names all switch with the current language (shell names stay unchanged); missing translations fall back to Chinese.
- **Mission accomplished / failed**: "Mission accomplished" / "Mission failed" appears 1/3 of the screen height from the top (white text, not bold, no outline, 37px), after the "Target destroyed" notice has finished fading. On failure, a line at roughly half the font size below reads "We've lost, but next time victory will be ours." The result screen has three buttons at the bottom: **Exit** (exit-arrow icon, back to level select, same as ESC), **Retry**, and **Next Level** (victory only); R / N hotkeys still work.
- **Bottom-left back button**: always present in every mode (equivalent to ESC): level select/settings → main menu, battle → level select, editor → close ammo panel / exit rename first, then back to main menu.

## Level Editor Controls

Enter "Level Editor" from the main menu. Tool switching: number keys **1 Armor / 2 BVVD / 3 Ammo Rack / 4 Nail / 5 Delete** (or click the toolbar buttons).

- **Draw armor plates**: with the Armor tool, hold and drag — drag direction = plate angle, release to create (too short a drag creates nothing). Scroll wheel adjusts equivalent thickness: ±10 when ≥20mm, ±1 when <20mm.
- **Thickness scale slider**: vertical slider at the far left of the editor (round knob) sets this level's mm→px coefficient (0.01–0.3, default 0.1): displayed/collision thickness = thickness mm × this coefficient; stored per level, applies immediately while dragging.
- **Choose material**: click the material bar, or scroll the wheel while hovering over it to scroll horizontally.
- **Attach ERA**: select the ERA material and **click**; it snaps automatically (parallel to armor plate surface / tangent to BVVD surface).
- **Place BVVD**: click to place, scroll wheel adjusts radius (10-30).
- **Place ammo rack**: with the Ammo Rack tool, hold and drag — **the start-to-end line is the diagonal** of the rectangle; release to create. Scroll wheel adjusts charge weight (1g-5kg): >1kg steps by 1kg, >200g by 100g, >20g by 10g, <20g by 1g (same strategy as armor thickness).
- **Place nail**: with the Nail tool, **click** to place a nail (fixed point). Armor plates/ammo racks passing through that point (along with their whole fixed-connected group) are pinned and no longer fall, and can act as static supports for other plates/racks; has no effect on BVVD (no collision, no support, no blocking). Click a nail with the Delete tool to remove it.
- **Delete**: click the BVVD, armor plate, or ammo rack to delete.
- **Ammo bay**: click the "Ammo" button to open the panel — left column = all shell types, click = add 1; right column = this level's ammo bay, click = remove 1; both columns scroll with the wheel. Hover ≥2 seconds over a shell type in the left column to pop up its info card.
- **Rename**: click the "Rename" button, supports Chinese IME, max 20 characters; Enter or clicking outside the input box = confirm, ESC = cancel.
- **Save**: S saves at any time (ammo bay/rename/new level also auto-save).
- **Clear level**: X.
- **Level slots**: unlimited number of levels; click a slot to switch, scroll wheel on the slot row to scroll horizontally; 4 slots are fully shown at the top, and when there are previous/next levels a sliver of the adjacent slot peeks out at the left/right edge (clickable; clicking auto-scrolls it fully into view); the "+ New" button is fixed at the right end of the slot row.
- **Exit**: ESC (closes ammo panel first, then exits the mode).

## Custom BGM and SFX

**How BGM rotates**: at startup the game scans `sound/`, and every file whose name starts with `bgm-` (case-insensitive) with a `.mp3` / `.wav` / `.ogg` extension is treated as BGM, played in **alphabetical order by filename**; when one ends the next starts, and after the last it loops from the beginning (not random). Volume is fixed at 0.5 (leaving room for SFX); the music note button at bottom right toggles it anytime.

**Add/replace your own songs**:

1. Put the audio file into `sound/`;
2. Rename it to start with `bgm-`, e.g. `bgm-mysong.mp3` — **the `bgm-` prefix is mandatory**, without it the file is ignored (any of the three extensions works);
3. To stop playing a song: remove the `bgm-` prefix or move it out of `sound/`; takes effect next launch.

The filename is the play order: to play a song first, make the part after `bgm-` sort earlier alphabetically (e.g. `bgm-01a.mp3`, `bgm-02b.mp3`). Corrupt/unreadable files are skipped automatically and do not stall the queue.

**SFX**: files in `sound/soundeffect/` map to events by **filename (without extension)**, same mp3/wav/ogg support: `launch` = fire, `boom` = explosion, `penetrate` = penetration, `nonpen` = non-penetration/ricochet, `bvvdboom` = BVVD death. Replace the file with the same name to change the sound.

**Crew voice**: all mp3/wav/ogg files under `sound/crew/<language>/` are loaded at startup, and one random line plays per trigger. Currently `de` (target1~8), `en` (target1~8), `ru` (target1~9). To add a language later: just create a new folder under `sound/crew/` (e.g. `cn/`) and put audio in it; the "Crew Voice" dropdown in "Settings" scans all subfolders of `sound/crew/` and lists them alphabetically (defaults to the first, stored in `settings.json`).

## Shell Types: What They Are and How They Hit

Each shell's core data is three things: **kinetic penetration** (pen, mm hard-penetrated on impact), **explosive penetration** (jet_pen, power on detonation), and **explosion fan angle** (boom_ang, which direction the damage spreads).

| Category | Representative shells | Effect |
|---|---|---|
| AP / APBC solid shot | M79, BR-240SP | Pure kinetic, relies entirely on penetration, no post-penetration effect |
| APC / APCBC / APHEBC / APHE armor-piercing HE | PzGr 39, M62, BR-471 | Kinetic penetration + small charge: the fuze only triggers on plates **not thinner than fuze_mm** (thin plates are passed straight through); after penetration it detonates a full-circle (0-360°) small explosion behind the plate |
| APCR / APDS / APFSDS hard-core / sabot / dart | PzGr 40, M392A2, 3BM60 | High-speed, high-penetration pure kinetic; APCR has negative normalization for blunt noses (ricochets more easily at high angles) |
| HE | 3OF45, M107 | Huge charge, instant fuze, full-circle explosion; blast radius ∝ cube root of charge (capped at 8m). Cannot penetrate thick plates but kills through partitions and clears large areas of unarmored BVVD |
| HESH | T152 | Detonates instantly on the armor surface, semi-circle (−90°~90°) explosion, very high explosive penetration, uses "explosive equivalent" |
| HEAT / HEAT-FS | M456, M830 | Shaped-charge jet: narrow fan (−10°~10°) with high penetration; each plate penetrated **halves** penetration; little velocity loss after penetration |
| ATGM | MILAN, TOW-2 | Mouse-guided after launch; impact detonation jet |
| Tandem HEAT (jet_n=2) | 9M117M1, TOW-2A | Two jets detonate in sequence: the first opens a hole (e.g. triggers ERA), the second judges again against the "holed configuration" — specifically for defeating ERA |
| ATGM-T top attack | TOW-2B | Click again in flight for command detonation, fixed downward fan (*75°-105°), strikes from above |

**Fuze sensitivity (fuze_mm)**: detonates only if the plate hit is ≥ sensitivity thick; shells with sensitivity ≤1mm never ricochet, and large-caliber APHE (9-19mm) may pass straight through thin plates/wood without detonating.

**Ricochet (rico)**: if the incidence angle exceeds "table value × coefficient", ricochet is guaranteed. The ricochet angle against BVVD is discounted separately (ricochets more easily).

**How explosions are judged**: 36 rays are cast evenly across the fan angle from the detonation point, each deducting armor equivalent layer by layer (halved after each layer); a ray that reaches a BVVD kills it, everything within the blast circle dies, and intervening plates block it (hiding behind a plate = alive). Blast radius ∝ cube root of charge, with a floor of 1.5m even for the smallest charge.

## Armor Properties

| Armor | Properties |
|---|---|
| Rolled homogeneous | Baseline armor steel, thickness multiplier 0.9 (drawn thinnest for the same equivalent thickness) |
| Cast | Thickness multiplier 1.0 |
| Wood | Thickness multiplier 10 — actual thickness is 10× steel for the same equivalent; but **explosive equivalent is only 0.1×, basically no blast protection** |
| ERA | Fixed 50mm block (does not change with the thickness wheel); **detonates and destroys itself when hit by any shell** = absorbs one hit for its host; attaches to armor plate surfaces or BVVD surfaces; weightless, participates in no physics (does not support plates, does not fall, does not hold anything up); judged at 5× explosive equivalent against explosions/jets |

Other rules:

- Armor plates can be **blown apart and disappear** by powerful explosions (jets eroding layer by layer to the end also break them); hover to see the "material equivalent mm" label; destroyed plates are no longer shown.
- When a plate breaks it **collapses downward**; if it hits a BVVD (or another plate) fast enough it **crushes** it.
- There is Coulomb friction between BVVDs and between plates and BVVDs (steep slopes slide, gentle slopes hold), so you can build ramps to let them roll down on their own.

## Ammo Racks

Army-green ammo crates independent of armor/BVVD (lid + corner reinforcements + handle + rivets). Charge weight is the only variable (1g-5kg) and determines the default size (200g → 36px baseline, 1kg → 80px, 5kg → 180px cap); the rectangle drawn by dragging in the editor takes the drag diagonal as its width/height.

- **Sympathetic detonation check**: if the shell's **remaining kinetic penetration > the rack's current remaining resistance** (initial `RACK_KE_TH`=20mm, decreasing as it absorbs hits) or **remaining explosive penetration > `RACK_HE_TH`** (10mm) → the rack enters pending detonation: waits a random 0.30-0.50 seconds, flashes red twice, then detonates and disappears, releasing one full-circle explosion (0-360 hardcoded) by charge weight, radius = center-based radius (∝ cube root of charge, same formula as HE, capped at 8m) + 0.5 × rack diagonal (measured from the box edge), explosive penetration derived from the HE empirical relation `32 × charge_kg^(1/3)`.
- **Absorbed**: kinetic penetration ≤ current resistance and explosive penetration ≤ 10mm → no detonation; the rack absorbs the shell and deducts this kinetic penetration; when remaining resistance > half the initial value the box turns pale yellow, ≤ half turns pale red. If explosive penetration is insufficient, no value is deducted and no color change.
- **Gravity collision**: same vertical rigid-body solver as armor plates; landing faster than `CRUSH_SPD` (9.0, same as BVVD crush) also detonates it.
- **Collision with armor**: racks can rest on armor plates and be supported (do not pass through); plates overlapping a rack at level start are treated as fixed-connected (same convention as overlapping armor plates) and fall together without pushing each other apart; a plate slamming down from above (relative speed > CRUSH_SPD) detonates the rack.
- **Collision with BVVD**: the rack top can support a BVVD; the rack pressing onto the top 1/3 arc of a BVVD's head = crush (same as plate-on-head).
- Detonation explosions kill BVVD and blow up plates, with the same partition protection (hiding behind a plate = alive); when the blast reaches other ammo racks they likewise chain-detonate via the penetration path.

## Nails

A nail = an anchor fixed at a point in the level (editor tool 4, click to place). Armor plates/ammo racks passing through that point are pinned: the whole piece (and its whole fixed-connected group) no longer falls, and can act as a static support for other plates/racks resting on it. Has no effect on BVVD — no collision, no support, no blocking; a nail on a BVVD still lets it fall normally. For plates/racks a nail is "whole-group fixation" rather than a single-point hinge (current physics only has vertical translation, no rotational degree of freedom).

## Tweaking Game Variables for a Different Feel

All feel coefficients are grouped at the top of `angry3bm60.py` in the "游戏手感系数" section (around lines 36-64); changes take effect on restart:

| Variable | Default | Role / tuning direction |
|---|---|---|
| `G_MULT` | 1400 | Gravity multiplier: larger = more curved trajectory, heavier drop |
| `SLOWMO` | 30 | Slow-motion factor: smaller = slower (50 = slower motion, 10 = near real-time) |
| `MAX_DRAG` / `POWER_BASE` | 80 / 1.0 | Draw distance and power: determines full-draw muzzle velocity feel |
| `RICO_K` / `RICO_K_PIG` | 0.9 / 0.7 | Forced ricochet angle coefficient: smaller = ricochets more easily (1.0 = exactly per table) |
| `FRICTION_MU` | 0.17 | BVVD friction: 0.17 ≈ self-locking on slopes below 9.6°; set 0.27 to hold on a 15° slope |
| `CRUSH_SPD` | 9.0 | Crush speed threshold: smaller = collapsing plates crush more easily; ammo racks landing above this speed also detonate |
| `BLAST_FILL_K` / `BLAST_MAX_M` / `BLAST_MIN_M` | 4 / 8 / 1.5 | Blast radius: cube-root-of-charge coefficient / cap / floor |
| `ARMOR_HP_K` | 1.6 | Plate structural strength: only jets can erode it, larger = more resistant to blast breakage |
| `CHEM_PIERCE_SLOW` | 0.8 | Speed retention ratio per layer after chemical penetration |
| `PENE_KEEP_FRAC` / `PENE_LOSS_K` | 0.20 / 1.3 | Kinetic penetration velocity decay: more penetration surplus = less speed loss |
| `JET_T` / `JET_GROW` | 40 / 12 | Total frames for jet fan fade-out / frames for extension: larger = slower slow-motion |
| `JET_SEQ_GAP` | 10 | Starting-frame gap between tandem jets: smaller = more continuous, ≥JET_T means the second jet appears only after the first finishes drawing |
| `JET_RAYS` | 36 | Fan sampling ray count: affects judgment precision |
| `RACK_KE_TH` / `RACK_HE_TH` | 20 / 10 | Ammo rack initial kinetic resistance / explosive jet detonation threshold (mm): kinetic penetration > current resistance or explosive penetration > threshold = detonation; insufficient kinetic is absorbed and deducts resistance (>half yellow / ≤half red) |
| `BOOM_T` | 22 | Explosion flash animation frames |
| `GUIDE_TURN` / `GUIDE_ACC` / `GUIDE_MAXSP` / `GUIDE_LIFE` | 3.5 / 0.05 / 5.0 / 390 | Missile turn rate / acceleration / max speed / self-destruct time |
| `MM2PX` | 0.1 | Armor size scale default: pixels per 1mm (each level can override it with the editor's left slider, stored as `mm2px` in `levels.json`) |
| `PROX_R_M` | 2.5 | Proximity fuze radius (reserved feature, not enabled in the current shell table) |

**Editing data tables**: all data lives in the `data/` folder — shell types in `shells.csv`, shell intros and short traits in `shells_intro.csv` (mapped by shell name, columns `name,en,zh,ru,trait_en,trait_zh,trait_ru`, each intro cell uses `|` for line breaks), armor in `armors.csv` (the last three columns `zh,ru,en` are display names); field descriptions are in the comment lines of each table header. Key points:

- `pen` only handles kinetic penetration; **all explosive power goes in `jet_pen`** (HE/HESH put blast power, HEAT puts static penetration, pure kinetic puts NULL).
- `boom_ang` format: `0-360` full circle (HE/internal burst), `-90-90` semi-circle (HESH), `-10-10` narrow fan (jet), `*` prefix = fixed horizontal coordinate system that does not rotate with the armor normal (top attack `*75-105`).
- `jet_n` = number of explosions: 0 = none, 1 = one, 2 = tandem, 3 = triple.
- To add a shell type, just add a row in `shells.csv`, a row in `shells_intro.csv` for intro/trait, and a same-named icon in `pic/`; shell icons are drawn "muzzle up" and rotate automatically on launch.

> ⚠️ **Do not edit these CSVs with Excel**: Excel treats cells like `-90-90` as formulas and computes them to `-180`. Use Notepad/VS Code, or set cells to text format first. After editing, check that the explosion fan angles still parse back to the original values.

## File Structure

```
angry3bm60.py          Main program (all logic + tunable constants)
data/shells.csv        Shell table (54 shells, header includes field descriptions)
data/shells_intro.csv  Shell intro & trait multi-language table (mapped by shell name)
data/armors.csv        Armor table (4 types, with zh/ru/en display names)
levels.json            Level save (read/written by the editor)
settings.json          Settings save (UI language / crew voice language, created when settings change)
pic/                   Icon assets
sound/                 BGM and SFX (sound/crew/<language>/ crew voice: de/en/ru)
font/                  Fonts
```

</details>

---

**致谢 / Acknowledgments / Благодарности**

感谢 **chumachechiy zëbr** 帮助俄文部分翻译工作。

Thanks to **chumachechiy zëbr** for helping with the Russian translation.

Спасибо **chumachechiy zëbr** за помощь с переводом на русский язык.
