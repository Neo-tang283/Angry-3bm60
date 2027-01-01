# -*- coding: utf-8 -*-
"""愤怒的3bm60 (angry3bm60)
装甲 = 可旋转长方形(中心+长度+厚度+倾角, 严格矩形绘制)
关卡模式 = 选关 → 逐关作战(胜利按N进下一关) ; 关卡设计模式 = 拖拽画板/放置BVVD, 存 levels.json
弹种数据 = data/shells.csv + data/shells_intro.csv (真实单位): 名称/参数/多语言简介
装甲数据 = data/armors.csv: 内部键/参数/多语言显示名
图标 = pic/ 文件夹: 炮弹图都朝上画; 选择栏图标=弹+损伤/爆炸层+装甲层三层合成
音频 = sound/bgm-*.wav 循环播放(按字母顺序) ; sound/soundeffect/ 音效
"""
import os
import math
import json
import random
import re
import sys
import pygame

# 数据文件定位: 源码运行=按脚本位置; 打包exe=按exe位置(数据放exe旁边, 关卡存档可写不丢)
if getattr(sys, "frozen", False):
    BASE = os.path.dirname(os.path.abspath(sys.executable))
else:
    BASE = os.path.dirname(os.path.abspath(__file__))
PIC = os.path.join(BASE, "pic")                    # 图标资源文件夹
DATA = os.path.join(BASE, "data")                  # 炮弹/炮弹介绍/装甲数据文件夹
SHELLS_PATH = os.path.join(DATA, "shells.csv")
SHELLS_INTRO_PATH = os.path.join(DATA, "shells_intro.csv")
ARMORS_PATH = os.path.join(DATA, "armors.csv")

# ================= 真实世界常数 =================
G_REAL = 9.81              # 真实重力加速度(m/s²)
PX_PER_M = 30.0            # 显示比例: 每米像素数(900px宽 = 30m战场)
SLOWMO = 30.0              # 慢放倍率: 游戏时间流速 = 现实/SLOWMO
TIME_SCALE = 1.0 / (60.0 * SLOWMO)   # 每帧模拟的现实秒数
SPEED_K = PX_PER_M * TIME_SCALE      # 换算: 1 m/s → 0.0167 px/帧

# ================= 游戏手感系数(为观感而设, 非现实值, 可调) =================
G_MULT = 1400              # 重力放大系数: 真实重力在屏内几乎没有弧线, 放大以获得弹道观感
GRAVITY = G_REAL * PX_PER_M * TIME_SCALE**2 * G_MULT   # 派生: 游戏重力(px/帧²)
GUIDED_G_K = 0.15          # 导弹有动力+升力, 只承受此比例的重力(其余被推进器抵消)
DIST_K = 40.0              # 穿深衰减距离压缩: 屏内飞行1m按40m实弹距离计
MAXD_M = 1200.0            # 穿深衰减参考距离(m): 飞行此距离衰减到最低
BLAST_MAX_M = 8.0          # 爆炸半径上限(m)
BLAST_FILL_K = 4.0         # 爆炸半径∝装药量立方根: 半径(m) = 装药kg^(1/3) × 此系数(封顶BLAST_MAX_M)
CRUSH_SPD = 9.0            # 砸死速度阈值(px/帧): BVVD间/装甲间相对撞击超过此速即砸死
PIG_G = 0.4                # BVVD坠落重力加速度(px/帧²), 与装甲板坠落同款
BLAST_MIN_M = 1.5          # 凡有装药(或破甲射流)的保底爆炸半径(m): 再小的装药也至少炸这么一圈
JET_KILL_M = 0.30          # 扇形射线对BVVD的杀伤半径(m, 射流直径量级)
ARMOR_HP_K = 1.6           # 装甲结构强度系数: 板血量 = 厚度mm × 此值(只有射流能削)
CHEM_PIERCE_SLOW = 0.8     # 化学能贯穿装甲后的速度保留比(逐层穿板每层乘一次)
PENE_KEEP_FRAC = 0.20      # 穿透无衰减阈值: 等效厚度<穿深此比例则穿出无速度损失
PENE_LOSS_K = 1.3          # 速度衰减斜率: 等效厚度每多穿深1%, 速度多损失1.3%
MM2PX = 0.1                # 装甲尺寸换算系数默认值: 1mm → 0.1px (装甲显示/碰撞厚度 = 厚度mm×此值)
                           # 每关可单独调(levels.json 的 mm2px 字段), 关卡设计左侧滑条修改
MM2PX_MIN = 0.01           # 关卡滑条下限
MM2PX_MAX = 0.3            # 关卡滑条上限
# 关卡设计左侧厚度换算滑条(竖直, 圆形滑块): 上端=MM2PX_MAX, 下端=MM2PX_MIN
MM2PX_SLIDER_X = 22        # 滑条轨道x(最左边)
MM2PX_SLIDER_TOP = 190     # 轨道上端y(最大值)
MM2PX_SLIDER_BOT = 520     # 轨道下端y(最小值)
MM2PX_SLIDER_R = 9         # 圆形滑块半径(px)
FRICTION_MU = 0.17         # BVVD摩擦系数μ: 摩擦力≤μ·法向支撑力, 与切向驱动反向
                           # (库仑摩擦: tan(坡角)≤μ即静止; 0.17≈9.6°以下坡自锁)
PIG_TISSUE_MM = 18         # BVVD软组织等效装甲(mm, 按r=18基准, 随r等比缩放)
ERA_BODY_PX = 6            # (旧名保留未用) 爆反块体几何厚由 ERA_BODY_MM 换算
PROX_R_M = 2.5             # 近炸引信触发半径(m): 靠近任何物体此范围内自爆
PROX_R = PROX_R_M * PX_PER_M          # 近炸触发半径(px)
FAN_COL = (255, 140, 0)    # 爆炸/射流扇形统一颜色(深黄橙): 不再按弹种分色
RICO_K = 0.9               # 强制跳弹角系数(打装甲板): 判定用跳弹角=表值×此系数。
                           # 例: 表72°×0.9=64.8°→72°的弹按64.8°判(更易跳); 1.0=按表判
RICO_K_PIG = 0.7           # 强制跳弹角系数(打BVVD): 同款算法只对BVVD生效, 单独可调
RACK_KE_TH = 20.0          # 弹药架初始抗动能穿深(mm): 炮弹剩余动能穿深>弹药架当前抗穿深才殉爆
RACK_HE_TH = 10.0          # 弹药架爆炸射流殉爆阈值(mm): 穿过沿途装甲后的剩余爆炸穿深>10才殉爆

# ================= 布局与节奏 =================
W, H = 900, 600            # 逻辑分辨率恒900×600(世界坐标=关卡基准坐标)
WIN_W, WIN_H = 900, 600    # 窗口物理尺寸(可自由拖拽, 画面等比缩放适配)
GROUND = H - 75            # 地面y坐标(地平线上移: 距底部75px, 底部留给UI)
RES_X = 0                  # 关卡900宽基准坐标系→屏幕的水平平移量
RES_Y = 0                  # 垂直平移量(新地面线-旧地面线525)
ANCHOR = (150, GROUND - 90)  # 弹弓锚点(发射原点)
MAX_DRAG = 80              # 最大拉弓距离(px), 满拉弓=初速v0
POWER_BASE = 1.0           # 拉距→速度基准系数(满拉弓速度 = MAX_DRAG × 此值, px/帧)
NUM_SHOTS = 10             # 总弹药数(关卡未指定时)
LEVEL_NAME_MAX = 20        # 关卡名最大字符数(显示时按方框宽度自动缩字)
SLOT_PITCH = 130           # 编辑器顶部关卡槽位步进(槽宽120 + 间隔10)
SLOT_W = 120               # 单个关卡槽位宽
SLOT_VISIBLE = 4           # 完整可见的关卡槽位数
SLOT_VIEW_W = int(SLOT_PITCH * 4.2)   # 槽位窗口宽 = 4.2 个槽位(右侧/左侧露出部分下一槽)
EDIT_SCROLL = 60           # 编辑器弹药面板滚轮步进(px/格, 行高30 → 一次滚2行)
GUIDE_TURN = 3.5           # 导弹每帧最大转向角(度)
GUIDE_ACC = 0.05           # 导弹每帧加速量(px/帧²)
GUIDE_MAXSP = 5.0          # 导弹最大速度(px/帧 ≈ 300 m/s)
GUIDE_LIFE = 390           # 导弹自毁帧数
JET_T = 40                 # 金属射流显示帧数(放慢: 40帧≈0.67秒渐隐)
JET_GROW = 12              # 射流伸展到全长所用帧数(放慢)
JET_SEQ_GAP = 10           # 串联多股射流的渲染起始帧差(股n起始帧=-JET_SEQ_GAP×n)
JET_RAYS = 36              # 扇形爆炸采样射线数(全扇均匀, 用于逐层炸甲/杀BVVD)
BOOM_T = 22                # 爆炸动画帧数
# 屏幕中央提示("摧毁单位"/"任务完成"/"任务失败"): 突然出现, 停留后渐隐(帧@60fps)
KILL_BANNER_HOLD = 90      # "摧毁单位"停留 1.5 秒
KILL_BANNER_FADE = 30      # 之后 0.5 秒渐渐消失
BANNER_FONT_SIZE = 37      # 屏幕中央提示字号(常规体不加粗; 原44px缩小约1/6)
CREW_VOICE_DELAY = 60      # BVVD阵亡后延迟播放成员组语音(帧@60fps = 1秒)
# 成员组语音语种不写死: 启动时扫 sound/crew/ 下的子文件夹(按字母顺序)作为下拉菜单选项

JET_KILL = JET_KILL_M * PX_PER_M      # 扇形射线杀伤半径(px)
BLAST_MAX = BLAST_MAX_M * PX_PER_M    # 爆炸半径上限(px)

# ================= 图标分层规则(pic文件夹三层合成) =================
# 选择栏/右上角大图标 = 第1层炮弹 + 第2层损伤/爆炸 + 第3层装甲(Armor)
# 第2层规则(用户定): 有装药→爆炸图标(按装药分档), 无装药→损伤图标
DAMAGE_LAYER = [(4.0, "Damage.png"), (-1e9, "Damage small.png")]
#   无装药弹按弹头质量分档(图片只有两级): ≥4kg用Damage.png, <4kg用Damage small.png
EXPLOSION_LAYER = [(3.0, "Explosion big.png"), (0.15, "Explosion middle.png"), (-1e9, "Explosion small.png")]
#   装药>3kg大爆炸层, ≥0.15kg(150g)中爆炸层, 更少装药小爆炸层
ARMOR_LAYER = [(450, "Armor big.png"), (250, "Armor middle.png"), (100, "Armor small.png"), (-1e9, "Armor vsmall.png")]
#   穿深(动能穿深或射流穿深)≥450大甲层, ≥250中甲, ≥100小甲, 其余超小甲
# 带等号的说明图: 选择栏/右上角/详细面板统一用它 (实际飞行的弹丸用等号前的名称图渲染)
DETAIL_OVERRIDE = {"HEAT-FS": "Heat=Heat tank.png", "HEAT": "Heat=Heat tank.png",
                   "ATGM-T": "Atgm=Atgm top attack.png"}

# ================= 颜色 =================
SKY = (135, 206, 235)      # 天空色
BROWN = (120, 80, 40)      # 地面色
WHITE = (255, 255, 255)
BLACK = (30, 30, 30)
YELLOW = (250, 210, 60)    # UI高亮色
STEEL = (125, 130, 142)    # 装甲板主色
STEEL_HI = (175, 180, 192) # 装甲板高光
STEEL_LO = (70, 72, 80)    # 装甲板描边
PANEL = (245, 242, 230)    # 参数面板底色
GRID = (150, 190, 215)     # 编辑器网格点
C_RED = (200, 40, 40)
C_BLUE = (50, 90, 200)
C_ORANGE = (230, 120, 20)
C_HOVER = (255, 150, 30)   # 悬停高亮橙(板高亮+厚度标注)
# 弹药箱配色(军绿箱体, 比UI黄更沉稳): 箱体/顶盖/描边/铆钉/弹药条
RACK_BODY = (108, 118, 72)     # 军绿箱体
RACK_LID = (128, 138, 90)      # 顶盖(略亮, 上浅下深立体感)
RACK_EDGE = (52, 58, 36)       # 深橄榄描边/角件/铆钉
RACK_AMMO = (40, 44, 28)       # 弹药条(深绿黑, 箱内弹药)


# 弹种数据从 data/shells.csv 读取: SHELLS=按文件顺序的列表, SHELL_DICT=按名称的字典
# 字段说明见 data/shells.csv 文件头注释; 炮弹简介在同目录 shells_intro.csv
def load_shell_intros():
    """读 data/shells_intro.csv → ({炮弹名: {语言: [简介行]}}, {炮弹名: {语言: 短特性}})。
    intro 列 en/zh/ru 每格用 | 分行; trait_en/trait_zh/trait_ru 为单行短特性。"""
    import csv
    intros, traits = {}, {}
    with open(SHELLS_INTRO_PATH, encoding="utf-8-sig", newline="") as f:
        rows = [r for r in csv.reader(f) if r and not r[0].startswith("#")]
    if not rows:
        return intros, traits
    header = [c.strip().lower() for c in rows[0]]
    name_i = header.index("name")
    for r in rows[1:]:
        if len(r) <= name_i:
            continue
        name = r[name_i].strip()
        if not name:
            continue
        langs, trs = {}, {}
        for i, col in enumerate(header):
            if col == "name" or i >= len(r):
                continue
            txt = r[i].strip()
            if not txt:
                continue
            if col.startswith("trait_"):
                trs[col[len("trait_"):]] = txt
            else:
                langs[col] = [line.strip() for line in txt.split("|") if line.strip()]
        intros[name] = langs
        traits[name] = trs
    return intros, traits


def load_shells():
    """读 data/shells.csv + shells_intro.csv(真实单位) → 游戏数据(内部 px/帧)。
    换算: v0(m/s)→满拉弓出速px/帧; 穿深/装药保持真实单位。"""
    import csv
    out = []
    with open(SHELLS_PATH, encoding="utf-8-sig", newline="") as f:
        rows = [r for r in csv.reader(f)
                if r and not r[0].startswith("#") and r[0] != "name"]
    for r in rows:
        (name, typ, img, v0, pen, fill, mass, jet_pen, rico, normalize,
         fuze_mm, jet_n, boom_ang) = r
        v0_ms = float(v0)
        d = dict(name=name, typ=typ, img=img,
                 v0=f"{v0_ms:g} m/s",                          # 参数卡显示
                 v0_ms=v0_ms,
                 pen=None if pen in ("", "NULL") else float(pen),    # 动能穿深 mm
                 fill=None if fill in ("", "NULL") else float(fill), # 装药 kg
                 mass=None if mass in ("", "NULL") else float(mass), # 弹头质量 kg
                 jet_pen=None if jet_pen in ("", "NULL") else float(jet_pen),  # 爆炸穿深 mm
                 normalize=float(normalize),                   # 转正角(度)
                 fuze_mm=None if fuze_mm in ("", "NULL") else float(fuze_mm),  # 引信灵敏度 mm
                 jet_n=int(jet_n) if jet_n not in ("", "NULL") else 1,   # 爆炸次数(0=不爆/1=一次/2=串联/3=三连)
                 guided=typ in ("ATGM", "ATGM(TC)", "ATGM-T"),  # 导弹可鼠标引导
                 top_attack=typ == "ATGM-T")                   # 攻顶弹: 再次点击指令起爆向下射流
        if rico not in ("", "NULL"):
            d["rico"] = float(rico)                            # 强制跳弹角
        # 爆炸半径∝装药量立方根(用户定), 封顶BLAST_MAX_M;
        # 破甲弹无装药时扇形射程随爆炸穿深(jet_pen/70m, 同旧射流长度口径)
        fill_kg = d["fill"] or 0
        r_fan = (fill_kg ** (1.0 / 3.0)) * BLAST_FILL_K if fill_kg else 0.0
        if d["jet_pen"]:
            r_fan = max(r_fan, d["jet_pen"] / 70.0, BLAST_MIN_M)
        d["blast"] = min(BLAST_MAX_M, r_fan) * PX_PER_M
        # 爆炸穿深(用户口径): 代码不按弹种挑字段, 任何炮弹都把表读一遍按数据判定 —
        # 爆炸威力统一填jet_pen栏(榴弹63.1/碎甲203/破甲400/装药穿甲内爆3.5/纯动能NULL→0),
        # pen栏只管动能穿深。数值为0的弹照样走爆炸判定流程, 只是结果=不发生爆炸
        d["boom_pen"] = d["jet_pen"] or 0
        # 爆炸扇形角(度): "a-b"=以接触点装甲法线(飞行方向一侧)为0°顺时针展开;
        # 带*前缀=改用水平向右为0°(不随装甲法线旋转, 如攻顶 *75-105);
        # 爆炸与射流统一: 都是"爆炸穿深×爆炸角度", 全圆=0-360(内爆类已显式落表,
        # 未填的旧表兜底仍默认0-360)
        ba = (boom_ang or "").strip()
        if ba == "NULL":
            ba = ""
        m2 = re.match(r"^(\*?)(-?\d+(?:\.\d+)?)-(-?\d+(?:\.\d+)?)$", ba)
        if m2:
            d["boom_world"] = m2.group(1) == "*"    # 水平坐标系(不随法线转)
            d["boom_ang"] = (float(m2.group(2)), float(m2.group(3)))
        elif d["fill"]:
            d["boom_ang"] = (0.0, 360.0)
            d["boom_world"] = False
        else:
            d["boom_ang"] = None
            d["boom_world"] = False
        # 弹道尾迹色按种类
        d["color"] = {"APFSDS": (120, 220, 255), "APCR": (200, 230, 255),
                      "HE": (255, 220, 70), "HESH": (255, 200, 90),
                      "HEAT": (190, 90, 255), "HEAT-FS": (190, 90, 255),
                      "ATGM": (90, 220, 110), "ATGM(TC)": (30, 160, 70),
                      "ATGM-T": (200, 60, 60),
                      "SAP": (255, 170, 80), "APHE": (255, 150, 60),
                      "APHEBC": (255, 150, 60), "APHECBC": (230, 90, 40),
                      "APC": (200, 110, 30), "APCBC": (200, 110, 30),
                      "APDS": (170, 200, 230)}.get(typ, (200, 200, 200))
        d["spd"] = v0_ms * SPEED_K / (MAX_DRAG * POWER_BASE)   # 出速→拉弓倍率
        # 重力倍率: 弹头越重弹道越沉(质量15kg→1.25, 4.5kg→0.85), 导弹恒0.25
        if d["guided"]:
            d["grav"] = 0.25
        elif d["mass"]:
            d["grav"] = max(0.6, min(1.3, 0.7 + d["mass"] / 40.0))
        else:
            d["grav"] = 1.0
        out.append(d)
    # 简介/短特性按炮弹名映射; 每种语言存在 *_by_lang, 缺语言由显示函数回退中文。
    intros, traits = load_shell_intros()
    for d in out:
        d["intro_by_lang"] = intros.get(d["name"], {})
        d["trait_by_lang"] = traits.get(d["name"], {})
        d["intro"] = d["intro_by_lang"].get("zh", [])
        d["trait"] = d["trait_by_lang"].get("zh", "")
    return out


SHELLS = load_shells()
SHELL_DICT = {d["name"]: d for d in SHELLS}   # 按弹种名称随时读取/修改数据


def load_armors():
    """读 data/armors.csv → 装甲类型字典(内部名称→数据)。
    核心字段: name, mul, color, hits, snap, ke_pen, he_pen, trait, intro;
    语言列(zh,ru,en, 可扩展) → names[语言代码] = 显示名。"""
    import csv
    core = {"name", "mul", "color", "hits", "snap", "ke_pen", "he_pen", "trait", "intro"}
    out = {}
    with open(ARMORS_PATH, encoding="utf-8-sig", newline="") as f:
        rows = [r for r in csv.reader(f) if r and not r[0].startswith("#")]
    if not rows:
        return out
    header = [c.strip().lower() for c in rows[0]]
    for r in rows[1:]:
        if len(r) < len(header):
            r = r + [""] * (len(header) - len(r))
        g = {col: r[i].strip() for i, col in enumerate(header) if col and i < len(r)}
        name = g.get("name", "")
        if not name:
            continue
        m = g.get("mul", "")
        fixed = m.startswith("*")            # *前缀: 显示厚固定, 不参与计算
        mul_v = float(m.lstrip("*"))
        names = {col: g[col] for col in header if col and col not in core and g.get(col)}
        out[name] = dict(name=name, mul=mul_v, mul_fixed=mul_v if fixed else None,
                         k=1.0,               # 旧字段兼容(不再使用)
                         color=tuple(int(c) for c in g.get("color", "").split(",")),
                         hits=int(g.get("hits", "-1")),
                         snap=bool(int(g.get("snap", "0"))),   # 吸附=不参与坠落
                         ke_pen=None if g.get("ke_pen", "") in ("", "NULL") else float(g["ke_pen"]),
                         he_pen=None if g.get("he_pen", "") in ("", "NULL") else float(g["he_pen"]),
                         trait="特性: " + g.get("trait", ""),
                         intro=g.get("intro", "").split("|"),
                         names=names)
    return out


ARMORS = load_armors()        # 装甲类型表(data/armors.csv)
ARMOR_ORDER = list(ARMORS)    # 编辑器按此顺序切换类型


# ================= 创意工坊: 炮弹/装甲 导入导出 =================
# 导出文件扩展名(不用 .csv), 内容仍是 CSV 格式(UTF-8 带 BOM, CRLF, 逗号分隔)。
# 炮弹 .3bms / 装甲 .3bma / 关卡 .3bml(关卡导入导出暂未开放, 扩展名先定好)。
# 炮弹导出 = shells.csv 的 13 列 + shells_intro.csv 的 6 列(三种语言简介/短特性)合并成一张表;
# 装甲导出 = armors.csv 的 12 列(含 zh/ru/en 显示名与 trait/intro)。
SHELL_EXPORT_EXT = "3bms"
ARMOR_EXPORT_EXT = "3bma"
LEVEL_EXPORT_EXT = "3bml"
EXPORT_EXT = SHELL_EXPORT_EXT      # 默认扩展名(兼容旧引用)


def export_ext(kind):
    """kind = "shells" | "armors" | "levels" → 对应导出扩展名。"""
    return {"shells": SHELL_EXPORT_EXT, "armors": ARMOR_EXPORT_EXT,
            "levels": LEVEL_EXPORT_EXT}.get(kind, SHELL_EXPORT_EXT)

SHELL_EXPORT_COLS = ["name", "type", "img", "v0", "pen", "fill", "mass", "jet_pen",
                     "rico", "normalize", "fuze_mm", "jet_n", "boom_ang"]
SHELL_INTRO_COLS = ["en", "zh", "ru", "trait_en", "trait_zh", "trait_ru"]
SHELL_EXPORT_HEADER = SHELL_EXPORT_COLS + ["intro_en", "intro_zh", "intro_ru",
                                           "trait_en", "trait_zh", "trait_ru"]
ARMOR_EXPORT_COLS = ["name", "mul", "color", "hits", "snap", "ke_pen", "he_pen",
                     "trait", "intro", "zh", "ru", "en"]
_SHELL_BOOM_RE = re.compile(r"^(\*?)(-?\d+(?:\.\d+)?)-(-?\d+(?:\.\d+)?)$")


def _read_raw_table(path):
    """读CSV数据文件 → (小写表头列表, 原始数据行); 跳过 # 注释行/空行。文件不存在/空表→(None, [])。"""
    import csv
    if not os.path.exists(path):
        return None, []
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = [r for r in csv.reader(f) if r and not r[0].startswith("#")]
    if not rows:
        return None, []
    return [c.strip().lower() for c in rows[0]], rows[1:]


def _comment_block(path):
    """取CSV文件开头的注释行(保留原样, 写回数据文件时原样保留)。"""
    lines = []
    if not os.path.exists(path):
        return lines
    with open(path, encoding="utf-8-sig", newline="") as f:
        for line in f:
            s = line.strip()
            if not s:
                continue
            if s.startswith("#") or s.startswith('"#'):
                lines.append(line.rstrip("\r\n"))
            else:
                break
    return lines


def _csv_text(rows, quote_all=False):
    """行列表 → CSV文本(CRLF换行; quote_all=True时所有字段加引号)。"""
    import csv
    import io
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\r\n",
                   quoting=csv.QUOTE_ALL if quote_all else csv.QUOTE_MINIMAL)
    for r in rows:
        w.writerow(r)
    return buf.getvalue()


def _write_data_file(path, comment_lines, header, rows, quote_all=False):
    """写回数据文件: 保留原注释头 + 表头 + 数据行(UTF-8 带 BOM, CRLF)。"""
    text = "".join(ln + "\r\n" for ln in comment_lines) + _csv_text([header] + rows, quote_all)
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        f.write(text)


def _is_null(s):
    return str(s).strip().upper() in ("", "NULL")


def _num_ok(s):
    if _is_null(s):
        return True
    try:
        float(s)
        return True
    except ValueError:
        return False


def list_export_names(kind):
    """导出选择界面用: 按数据文件顺序列出可导出条目名(去重)。kind = "shells" | "armors"。"""
    path = SHELLS_PATH if kind == "shells" else ARMORS_PATH
    header, rows = _read_raw_table(path)
    out = []
    seen = set()
    for r in rows:
        if r and r[0] and r[0] not in seen:
            seen.add(r[0])
            out.append(r[0])
    return out


def build_shells_export_text(names=None):
    """生成炮弹导出文件内容(CSV格式文本) → (text, 条目数)。数据取自 data/ 下的当前数据文件。
    names=None=导出全部; 否则只导出名单内的条目(保持数据文件顺序)。"""
    header, srows = _read_raw_table(SHELLS_PATH)
    if header is None:
        raise ValueError("shells.csv not found")
    want = None if names is None else set(names)
    iheader, irows = _read_raw_table(SHELLS_INTRO_PATH)
    icols = iheader or (["name"] + SHELL_INTRO_COLS)
    imap = {}
    for r in irows:
        if not r:
            continue
        d = {c: (r[i] if i < len(r) else "") for i, c in enumerate(icols)}
        if d.get("name"):
            imap[d["name"]] = d
    out = []
    for r in srows:
        if not r:
            continue
        r13 = (list(r) + [""] * 13)[:13]
        if want is not None and r13[0] not in want:
            continue
        d = imap.get(r13[0], {})
        out.append(r13 + [d.get(c, "") for c in SHELL_INTRO_COLS])
    comments = [
        "# 愤怒的3bm60 炮弹导出文件 (CSV 格式, 扩展名 ." + SHELL_EXPORT_EXT + ")",
        "# Angry 3bm60 shell export (CSV format, extension ." + SHELL_EXPORT_EXT + ")",
        "# Columns: " + ",".join(SHELL_EXPORT_HEADER),
    ]
    text = "".join(c + "\r\n" for c in comments) + _csv_text([SHELL_EXPORT_HEADER] + out)
    return text, len(out)


def build_armors_export_text(names=None):
    """生成装甲导出文件内容(CSV格式文本) → (text, 条目数)。
    names=None=导出全部; 否则只导出名单内的条目(保持数据文件顺序)。"""
    header, rows = _read_raw_table(ARMORS_PATH)
    if header is None:
        raise ValueError("armors.csv not found")
    cols = header
    want = None if names is None else set(names)
    out = []
    for r in rows:
        if not r:
            continue
        if want is not None and (r[0] if r else "") not in want:
            continue
        out.append((list(r) + [""] * len(cols))[:len(cols)])
    comments = [
        "# 愤怒的3bm60 装甲导出文件 (CSV 格式, 扩展名 ." + ARMOR_EXPORT_EXT + ")",
        "# Angry 3bm60 armour export (CSV format, extension ." + ARMOR_EXPORT_EXT + ")",
        "# Columns: " + ",".join(cols),
    ]
    text = "".join(c + "\r\n" for c in comments) + _csv_text([cols] + out)
    return text, len(out)


def parse_shells_import(path):
    """解析炮弹导入文件 → (items, 无效行数)。item = {name, row(13列原始数据), intro(7列简介表行)}。
    表头缺核心列/文件空 → 抛 ValueError。"""
    header, rows = _read_raw_table(path)
    if header is None:
        raise ValueError("empty file")
    miss = [c for c in SHELL_EXPORT_COLS if c not in header]
    if miss:
        raise ValueError("missing columns: " + ",".join(miss))
    ix = {c: header.index(c) for c in header if c}

    def cell(r, col):
        i = ix.get(col)
        return r[i].strip() if i is not None and i < len(r) else ""

    def intro_cell(r, col):
        v = cell(r, col)
        if v == "" and col in ("en", "zh", "ru"):
            v = cell(r, "intro_" + col)    # 导出格式列名: intro_en/intro_zh/intro_ru
        if v == "" and col.startswith("intro_"):
            lang = col[len("intro_"):]
            if lang in ix:           # 兼容 shells_intro.csv 式列名(en/zh/ru)
                v = r[ix[lang]].strip() if ix[lang] < len(r) else ""
        return v

    items, invalid = [], 0
    for r in rows:
        if not r or not any(c.strip() for c in r):
            continue
        core = [cell(r, c) for c in SHELL_EXPORT_COLS]
        name, typ, img, v0, pen, fill, mass, jet_pen, rico, norm, fuze, jet_n, boom = core
        ok = bool(name and typ and img)
        if ok:
            try:
                ok = float(v0) > 0
            except ValueError:
                ok = False
        if ok:
            ok = (not _is_null(norm)) and all(
                _num_ok(x) for x in (pen, fill, mass, jet_pen, rico, norm, fuze))
        if ok and not _is_null(jet_n):
            try:
                int(jet_n)
            except ValueError:
                ok = False
        if ok and not _is_null(boom) and not _SHELL_BOOM_RE.match(boom):
            ok = False
        if not ok:
            invalid += 1
            continue
        core = [name, typ, img] + [
            ("NULL" if _is_null(x) else x)
            for x in (v0, pen, fill, mass, jet_pen, rico, norm, fuze, jet_n, boom)]
        intro = [intro_cell(r, c) for c in SHELL_INTRO_COLS]
        items.append({"name": name, "row": core, "intro": [name] + intro,
                      "intro_cols": SHELL_INTRO_COLS})
    return items, invalid


def parse_armors_import(path):
    """解析装甲导入文件 → (items, 无效行数)。item = {name, row(12列)}。"""
    header, rows = _read_raw_table(path)
    if header is None:
        raise ValueError("empty file")
    req = ARMOR_EXPORT_COLS[:9]            # name..intro 必填; zh/ru/en 可选
    miss = [c for c in req if c not in header]
    if miss:
        raise ValueError("missing columns: " + ",".join(miss))
    ix = {c: header.index(c) for c in header if c}

    def cell(r, col):
        i = ix.get(col)
        return r[i].strip() if i is not None and i < len(r) else ""

    items, invalid = [], 0
    for r in rows:
        if not r or not any(c.strip() for c in r):
            continue
        vals = {c: cell(r, c) for c in ARMOR_EXPORT_COLS}
        name = vals["name"]
        ok = bool(name)
        if ok:
            try:
                ok = float(vals["mul"].lstrip("*")) > 0
            except ValueError:
                ok = False
        if ok:
            try:
                cc = [int(x) for x in vals["color"].split(",")]
                ok = len(cc) == 3 and all(0 <= v <= 255 for v in cc)
            except ValueError:
                ok = False
        if ok:
            try:
                int(vals["hits"])
            except ValueError:
                ok = False
        if ok:
            try:
                ok = int(vals["snap"]) in (0, 1)
            except ValueError:
                ok = False
        if ok:
            ok = all(_num_ok(vals[c]) for c in ("ke_pen", "he_pen"))
        if not ok:
            invalid += 1
            continue
        for c in ("ke_pen", "he_pen"):
            if _is_null(vals[c]):
                vals[c] = "NULL"
        items.append({"name": name, "row": [vals[c] for c in ARMOR_EXPORT_COLS]})
    return items, invalid


def ws_import_session(kind, items, invalid=0):
    """导入会话: 读入当前数据文件原始行, 逐条应用(新增/覆盖/跳过), 最后 commit 写回。
    每行按当前文件的表头对齐(导入文件列序/列数不同也能按列名写回正确位置)。"""
    st = {"kind": kind, "items": items, "invalid": invalid, "i": 0,
          "added": 0, "overwritten": 0, "skipped": 0, "pending": False}
    if kind == "shells":
        h, srows = _read_raw_table(SHELLS_PATH)
        ih, irows = _read_raw_table(SHELLS_INTRO_PATH)
        sh = h or SHELL_EXPORT_COLS
        sih = ih or (["name"] + SHELL_INTRO_COLS)
        st["rows"] = [_ws_fit_row(r, sh) for r in srows if r]
        st["index"] = {r[0]: k for k, r in enumerate(st["rows"]) if r}
        st["intro_rows"] = [_ws_fit_row(r, sih) for r in irows if r]
        st["intro_index"] = {r[0]: k for k, r in enumerate(st["intro_rows"]) if r}
        st["sh"], st["sih"] = sh, sih
    else:
        h, arows = _read_raw_table(ARMORS_PATH)
        ah = h or ARMOR_EXPORT_COLS
        st["rows"] = [_ws_fit_row(r, ah) for r in arows if r]
        st["index"] = {r[0]: k for k, r in enumerate(st["rows"]) if r}
        st["ah"] = ah
    return st


def _ws_fit_row(r, header):
    """把一行原始数据按文件表头补齐/截断到表头列数。"""
    r = list(r)
    return (r + [""] * len(header))[:len(header)]


def _ws_remap(row, src_cols, dst_header):
    """按列名把 src_cols 顺序的行 映射到 目标文件表头顺序的行。"""
    by = {c: (row[i] if i < len(row) else "") for i, c in enumerate(src_cols)}
    return [by.get(c, "") for c in dst_header]


def _ws_apply(st, it, overwrite):
    nm = it["name"]
    if st["kind"] == "shells":
        new_row = _ws_remap(it["row"], SHELL_EXPORT_COLS, st["sh"])
        new_intro = _ws_remap(it["intro"], ["name"] + it.get("intro_cols", SHELL_INTRO_COLS),
                              st["sih"])
    else:
        new_row = _ws_remap(it["row"], ARMOR_EXPORT_COLS, st["ah"])
    if nm in st["index"]:
        st["rows"][st["index"][nm]] = new_row
        if st["kind"] == "shells":
            if nm in st["intro_index"]:
                st["intro_rows"][st["intro_index"][nm]] = new_intro
            else:
                st["intro_index"][nm] = len(st["intro_rows"])
                st["intro_rows"].append(new_intro)
        st["overwritten"] += 1
    else:
        st["index"][nm] = len(st["rows"])
        st["rows"].append(new_row)
        if st["kind"] == "shells":
            st["intro_index"][nm] = len(st["intro_rows"])
            st["intro_rows"].append(new_intro)
        st["added"] += 1


def ws_import_next(st):
    """推进到下一条: 不重名直接应用并继续; 遇到重名返回该条(需用户决定覆盖/跳过); 全部完成返回 None。"""
    while st["i"] < len(st["items"]):
        it = st["items"][st["i"]]
        if it["name"] in st["index"]:
            st["pending"] = True
            return it
        _ws_apply(st, it, False)
        st["i"] += 1
    st["pending"] = False
    return None


def ws_import_decide(st, overwrite):
    """处理当前重名条目: True=覆盖, False=停止导入这一个(跳过, 继续后面的)。"""
    it = st["items"][st["i"]]
    if overwrite:
        _ws_apply(st, it, True)
    else:
        st["skipped"] += 1
    st["i"] += 1
    st["pending"] = False


def ws_import_commit(st):
    """把会话结果写回 data/ 数据文件(保留原注释头), 返回 (新增, 覆盖, 跳过)。"""
    if st["kind"] == "shells":
        header, _ = _read_raw_table(SHELLS_PATH)
        header = header or SHELL_EXPORT_COLS
        _write_data_file(SHELLS_PATH, _comment_block(SHELLS_PATH), header, st["rows"])
        iheader, _ = _read_raw_table(SHELLS_INTRO_PATH)
        iheader = iheader or (["name"] + SHELL_INTRO_COLS)
        _write_data_file(SHELLS_INTRO_PATH, _comment_block(SHELLS_INTRO_PATH), iheader,
                         st["intro_rows"], quote_all=True)
    else:
        header, _ = _read_raw_table(ARMORS_PATH)
        header = header or ARMOR_EXPORT_COLS
        _write_data_file(ARMORS_PATH, _comment_block(ARMORS_PATH), header, st["rows"])
    return st["added"], st["overwritten"], st["skipped"]


FILE_DIALOG = None   # 文件选择对话框钩子(测试可替换为 callable(save, title, init_name, ext)->path|None)


def _pick_file_path(save, title, init_name, ext=EXPORT_EXT):
    """弹系统文件对话框(保存/打开 .3bms/.3bma); 取消返回 None。无 tkinter 时返回 None。"""
    if FILE_DIALOG is not None:
        return FILE_DIALOG(save, title, init_name, ext)
    try:
        import tkinter as tk
        from tkinter import filedialog
        root = tk.Tk()
        root.withdraw()
        try:
            root.attributes("-topmost", True)
        except Exception:
            pass
        try:
            ftypes = [(ext.upper() + " (*." + ext + ")", "*." + ext), ("All files", "*.*")]
            if save:
                p = filedialog.asksaveasfilename(
                    parent=root, title=title, initialdir=BASE, initialfile=init_name,
                    defaultextension="." + ext, filetypes=ftypes)
            else:
                p = filedialog.askopenfilename(parent=root, title=title,
                                               initialdir=BASE, filetypes=ftypes)
        finally:
            root.destroy()
        return p or None
    except Exception:
        return None


def load_pic(name, size):
    """加载 pic/ 下图片, 平滑缩放。RGBA透明底。"""
    img = pygame.image.load(os.path.join(PIC, name)).convert_alpha()
    return pygame.transform.smoothscale(img, (size, size))


def safe_load_pic(name, size):
    """load_pic 的容错版: 图片缺失(如导入的炮弹用了不存在的图名)回退默认图, 不崩溃。"""
    try:
        return load_pic(name, size)
    except Exception:
        pass
    for fb in ("Ap tank.png", "Armor vsmall.png"):
        try:
            return load_pic(fb, size)
        except Exception:
            pass
    return pygame.Surface((size, size), pygame.SRCALPHA)


def pick_layer(rules, value):
    """按阈值表(降序)选层: value≥阈值时返回对应图名, 都不满足返回None。
    图名在pic/里不存在的层自动跳到下一档(如还没有Damage big.png就用中档)。"""
    for th, nm in rules:
        if value >= th:
            if os.path.exists(os.path.join(PIC, nm)):
                return nm
            continue
    return None


def compose_icon(d, size, top=False):
    """三层合成图标: 第3层装甲 + 第2层损伤/爆炸 + 第1层炮弹。
    第2层(用户定): 有装药→爆炸图标(按装药分档), 无装药→损伤图标。
    top=True: 顶层换用"="说明图(攻顶弹显示攻顶图标等)。"""
    s = pygame.Surface((size, size), pygame.SRCALPHA)
    # 第3层(底): 装甲层 — 穿深取动能穿深或射流穿深中较大者
    pen_v = max(d["pen"] or 0, d["jet_pen"] or 0)
    armor_nm = pick_layer(ARMOR_LAYER, pen_v)
    if armor_nm:
        s.blit(load_pic(armor_nm, size), (0, 0))
    # 第2层(中): 有装药=爆炸层(按装药分档), 无装药=损伤层(按弹头质量分档)
    if d["fill"]:
        lay = pick_layer(EXPLOSION_LAYER, d["fill"])
    elif d["mass"]:
        lay = pick_layer(DAMAGE_LAYER, d["mass"])   # >8kg大, >4kg中, 其余小
    else:
        lay = None   # 无装药也无质量数据(纯钢针)不画损伤层
    if lay:
        s.blit(load_pic(lay, size), (0, 0))
    # 第1层(顶): 炮弹本体(或"="说明图)
    s.blit(safe_load_pic(DETAIL_OVERRIDE.get(d["typ"], d["img"]) if top else d["img"], size), (0, 0))
    return s


def seg_closest(px, py, x1, y1, x2, y2):
    """点(p)到线段(p1,p2)的最近点坐标。"""
    dx, dy = x2 - x1, y2 - y1
    l2 = dx * dx + dy * dy
    t = 0 if l2 == 0 else max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / l2))
    return x1 + t * dx, y1 + t * dy


def seg_dist(px, py, x1, y1, x2, y2):
    cx, cy = seg_closest(px, py, x1, y1, x2, y2)
    return math.hypot(px - cx, py - cy)


def _cross(ox, oy, ax, ay, bx, by):
    return (ax - ox) * (by - oy) - (ay - oy) * (bx - ox)


def segs_cross(a, b, c, d):
    d1 = _cross(c[0], c[1], d[0], d[1], a[0], a[1])
    d2 = _cross(c[0], c[1], d[0], d[1], b[0], b[1])
    d3 = _cross(a[0], a[1], b[0], b[1], c[0], c[1])
    d4 = _cross(a[0], a[1], b[0], b[1], d[0], d[1])
    return ((d1 > 0 and d2 < 0) or (d1 < 0 and d2 > 0)) and \
           ((d3 > 0 and d4 < 0) or (d3 < 0 and d4 > 0))


def seg_seg_dist(a, b, c, d):
    if segs_cross(a, b, c, d):
        return 0.0
    return min(seg_dist(c[0], c[1], a[0], a[1], b[0], b[1]),
               seg_dist(d[0], d[1], a[0], a[1], b[0], b[1]),
               seg_dist(a[0], a[1], c[0], c[1], d[0], d[1]),
               seg_dist(b[0], b[1], c[0], c[1], d[0], d[1]))


def seg_rect_hit(p0, p1, cx, cy, ln, ang, w, slack=0.0):
    """运动线段(p0→p1)与旋转长方形(中心cx,cy,长ln,角ang°,厚w)的碰撞。
    转到板的局部坐标系做AABB扫掠; 返回(入射点, 法线)或None。"""
    a = math.radians(ang)
    ca, sa = math.cos(a), math.sin(a)
    hl, hw = ln / 2, w / 2

    def to_local(px, py):
        dx, dy = px - cx, py - cy
        return dx * ca + dy * sa, -dx * sa + dy * ca

    l0, l1 = to_local(*p0), to_local(*p1)
    ddx, ddy = l1[0] - l0[0], l1[1] - l0[1]
    tmin, tmax = 0.0, 1.0
    nx = ny = 0.0
    for ax, (o, dd), half in (("x", (l0[0], ddx), hl), ("y", (l0[1], ddy), hw)):
        o, dd = o, dd
        if abs(dd) < 1e-9:
            if o < -half - slack or o > half + slack:
                return None
            continue
        t1, t2 = (-half - slack - o) / dd, (half + slack - o) / dd
        sn = (-1.0, 0.0) if ax == "x" else (0.0, -1.0)
        if t1 > t2:
            t1, t2 = t2, t1
            sn = (1.0, 0.0) if ax == "x" else (0.0, 1.0)
        if t1 > tmin:
            tmin, nx, ny = t1, sn[0], sn[1]
        tmax = min(tmax, t2)
        if tmin > tmax:
            return None
    if nx == 0.0 and ny == 0.0:
        # 线段起点已在扩展板内(穿板中/贴板): 无"从空侧进入"的面 → 不判定。
        # (用户口径: 一次装甲碰撞只有进入侧判一次, 穿出不判;
        #  旧版在此用出射面当命中面, 高速弹下帧段起点仍在板内 → 同一块板
        #  被击穿两次, 钢针速度过快双扣穿深即此根源)
        return None
    # 入射点(局部)→世界
    lx, ly = l0[0] + ddx * tmin, l0[1] + ddy * tmin
    wx = cx + lx * ca - ly * sa
    wy = cy + lx * sa + ly * ca
    # 法线转回世界系
    wnx = nx * ca - ny * sa
    wny = nx * sa + ny * ca
    return (wx, wy), (wnx, wny)


def ricochet(sh, nx, ny):
    """跳弹: 切向保留 TANGENT_K, 法向反弹 NORMAL_K 决定出射方向;
    最后归一化使总速度严格等于入射速度(能量守恒)。"""
    TANGENT_K = 0.7      # 切向(越小出射角越陡)
    NORMAL_K = 1.0        # 法向(反弹陡度)
    sp0 = math.hypot(sh.vx, sh.vy) or 1.0
    dot = sh.vx * nx + sh.vy * ny
    vt_x, vt_y = sh.vx - dot * nx, sh.vy - dot * ny
    vx = vt_x * TANGENT_K - dot * nx * NORMAL_K
    vy = vt_y * TANGENT_K - dot * ny * NORMAL_K
    sp1 = math.hypot(vx, vy) or 1.0
    sh.vx = vx / sp1 * sp0          # 归一化回入射速度
    sh.vy = vy / sp1 * sp0


def ray_seg_len(x0, y0, dx, dy, maxlen, p1, p2):
    """射线与线段交点距离, 无交点返回None。"""
    sx, sy = p1
    rx, ry = p2[0] - sx, p2[1] - sy
    det = rx * dy - dx * ry
    if abs(det) < 1e-9:
        return None
    t = (-(sx - x0) * ry + rx * (sy - y0)) / det
    s = (dx * (sy - y0) - dy * (sx - x0)) / det
    if t > 2 and s >= 0 and s <= 1 and t <= maxlen:
        return t
    return None


class Plate:
    """装甲板: 旋转长方形 = 中心(cx,cy) + 长度ln(px) + 厚度t(mm) + 倾角ang(度)。
    ang=0水平, -90竖直。碰撞=长轴线段±w/2; 绘制=严格矩形四角。
    arn=装甲类型名(ARMORS键): 决定颜色/等效系数/可承受次数。"""

    def __init__(self, cx, cy, ln, t, ang, arn="轧压均质", eq=None, mm2px=None):
        self.cx, self.cy, self.ln, self.t = float(cx), float(cy), float(ln), float(t)
        self.eq = float(eq) if eq is not None else None   # 爆反: 判定用等效厚度(≠块体t)
        self.ang = float(ang)
        self.arn = arn if arn in ARMORS else "轧压均质"
        self.ar = ARMORS[self.arn]
        self.mm2px = MM2PX if mm2px is None else float(mm2px)   # 本关换算系数(缺省=全局默认)
        a = math.radians(self.ang)
        dx, dy = math.cos(a) * self.ln / 2, math.sin(a) * self.ln / 2
        self.p1 = (self.cx - dx, self.cy - dy)
        self.p2 = (self.cx + dx, self.cy + dy)
        # 显示/碰撞厚度: 倍率型 = 动能等效t×mul; *固定型 = mul本身(mm)→px
        # (爆反*50: 块体固定50mm, 不随滚轮等效变 — 用户口径)
        if self.ar["mul_fixed"] is not None:
            disp_mm = self.ar["mul_fixed"]
        else:
            disp_mm = self.t * self.ar["mul"]
        self.w = max(2.0, disp_mm * self.mm2px)
        self.hp = self.maxhp = self.t * ARMOR_HP_K
        # 剩余受击次数(用户口径): -1=无限, 0=已被炸飞(消失), N=还剩N次;
        # 表里其他装甲=-1(无限), 爆反=1(剩一次); consume_hit扣到0即炸飞
        self.hits = self.ar["hits"]
        self.alive = True
        self.vy = 0.0                   # 装甲板竖直速度(px/帧)
        self.frame_dy = 0.0             # 本帧实际位移, 供附着物/调试使用
        self.frame_ay = 0.0             # 本帧速度变化, 供接触物计算相对加速度
        self.ghost = 0                  # 兼容其他即时毁坏效果的旧视觉残留计时
        self.visual_events = []         # [(jet动画对象, 到达比例)]: 射流前沿到达时才隐藏钢板
        self.fixed_overlap = set()      # 关卡初始就重叠的普通装甲: 视为固定连接, 不互相挤开
        self.host = None                        # 吸附型装甲宿主(Plate/Pig), None=自由
        self.hoff = None                        # 相对宿主中心的偏移(px)

    def eff_k(self):
        """兼容旧调用: 动能等效系数(=mul)。"""
        return self.ar["mul"]

    def eff_ke(self):
        """动能穿深等效(mm): 动能弹击穿判定/逐层扣减用。
        爆反=eq字段(滚轮调); 其余=t(编辑器滚轮的动能等效厚度本身, 倍率mul
        只换算实际/显示厚度, 不参与等效 — 同等效下木头实际厚是钢的10倍,
        但动能判定都按等效厚度打, 600穿打100等效木头就该穿)。"""
        if self.eq is not None:
            return self.eq
        return self.t

    def eff_he(self):
        """爆炸穿深等效(mm): 爆炸/射流逐层判定用。data/armors.csv he_pen列=倍数:
        爆炸等效 = 动能等效 × he_pen; NULL(空)=与动能等效相同(倍数1)。"""
        v = self.ar["he_pen"]
        if v is None:
            return self.eff_ke()
        return self.eff_ke() * v             # 爆反×3, 木头×0.1(基本不挡爆炸)

    def eff_mm(self):
        """兼容旧调用(统一判定流引用): 现按弹种语义由调用方选eff_ke/eff_he。"""
        return self.eff_ke()

    def consume_hit(self):
        """挨一发的损耗(用户口径): hits=-1无限不扣; N>0扣1次, 扣到0=被炸飞(alive=False);
        hits=0本身即消失态(表里不出现, 运行中被炸飞后就是这个值)。"""
        if self.hits < 0:
            return
        self.hits -= 1
        if self.hits <= 0:
            self.hits = 0
            self.alive = False

    def closest(self, px, py):
        return seg_closest(px, py, *self.p1, *self.p2)

    def top_edge(self):
        """上端点(供BVVD站立判定)。"""
        return min((self.p1, self.p2), key=lambda e: e[1])

    def draw(self, s, font, hover=False):
        if not self.alive:
            if self.visual_events:
                # 预测本帧射流动画的帧数。下方 jets 绘制段随后会执行同一次 +1，
                # 因此钢板消失与扇形前沿在同一帧生效。
                reached = False
                for jet, arrival in self.visual_events:
                    jet_t = jet[6] + 1
                    if jet_t <= 0:       # 串联后股尚未开始播放
                        continue
                    grow = min(1.0, jet_t / max(1, JET_GROW))
                    front = 0.35 + 0.65 * grow   # 与下方扇形绘制使用完全相同的扩展公式
                    if front >= arrival:
                        reached = True
                        break
                if reached:
                    self.visual_events.clear()
                    return
                # 射流前沿还没到: 暂时保留钢板画面
            elif self.ghost > 0:         # 兼容非扇形旧效果
                self.ghost -= 1
            else:
                return
        # 严格矩形四角(长轴方向±法向半厚), 消除平行四边形观感
        dx, dy = self.p2[0] - self.p1[0], self.p2[1] - self.p1[1]
        L = math.hypot(dx, dy) or 1
        nx, ny = -dy / L, dx / L
        h = self.w / 2
        quad = [(self.p1[0] + nx * h, self.p1[1] + ny * h),
                (self.p2[0] + nx * h, self.p2[1] + ny * h),
                (self.p2[0] - nx * h, self.p2[1] - ny * h),
                (self.p1[0] - nx * h, self.p1[1] - ny * h)]
        base = self.ar["color"]
        fill = C_HOVER if hover else base
        edge = C_HOVER if hover else STEEL_LO
        pygame.draw.polygon(s, fill, quad)
        pygame.draw.polygon(s, edge, quad, 3)
        # 内侧高光条(沿长轴上侧)
        hx1 = self.p1[0] + nx * (h - 4) + dx / L * 6
        hy1 = self.p1[1] + ny * (h - 4) + dy / L * 6
        hx2 = self.p2[0] + nx * (h - 4) - dx / L * 6
        hy2 = self.p2[1] + ny * (h - 4) - dy / L * 6
        pygame.draw.line(s, STEEL_HI if not hover else (255, 230, 160),
                         (hx1, hy1), (hx2, hy2), 2)
        # 铆钉
        n = max(2, int(L // 34))
        for i in range(1, n):
            k = i / n
            rx, ry = self.p1[0] + dx * k, self.p1[1] + dy * k
            pygame.draw.circle(s, (60, 62, 70), (round(rx), round(ry)), 2)
        if self.hp < self.maxhp * 0.6:   # 裂纹
            mx, my = self.cx, self.cy
            pygame.draw.line(s, (40, 40, 46), (mx - dx / L * 14 - nx * h, my - dy / L * 14 - ny * h),
                             (mx + dx / L * 14 + nx * h, my + dy / L * 14 + ny * h), 2)
        if self.hp < self.maxhp:         # 损伤条
            hx = max(self.p1[0], self.p2[0]) + 8
            r = pygame.Rect(hx, min(self.p1[1], self.p2[1]), 5, 30)
            pygame.draw.rect(s, (60, 60, 60), r)
            k = max(0, self.hp / self.maxhp)
            pygame.draw.rect(s, (220, 60, 50) if k < 0.5 else (240, 180, 40),
                             (r.x, r.y, 5, round(30 * k)))
        # 厚度标注移至最上层统一画(main绘制序末尾, 鼠标右侧), 板自身不再画

class Pig:
    def __init__(self, x, r, y=None):
        self.x, self.y, self.r = x, (GROUND - r if y is None else y), r
        self.alive = True
        self.vy = 0.0
        self.vx = 0.0        # 斜板下滑水平速度(沿板加速, 空中惯性缓降)
        self.frame_dx = 0.0  # 本帧实际位移(含弹药架托举修正), 胜负闸门判断静止用
        self.frame_dy = 0.0
        # 图标宽=r*2.2: 图片实体占画布92% → 躯体半宽≈r×1.01, 与碰撞圆对齐
        # (旧r*3导致视觉半径25>碰撞圆18, 看着打中却判偏心跳弹)
        self.icon = pygame.transform.smoothscale(BVVD_IMG, (int(r * 2.2),) * 2)

    def _contact_normal(self, pl, cxp, cyp, dx, dy, dist):
        """取得从装甲接触点指向BVVD圆心的单位法线。
        法线y<0代表装甲位于BVVD下方, 是可以承托BVVD的朝上表面。
        圆心恰在线段上时, 用板法线作为稳定兜底, 避免除零和随机翻面。
        """
        if dist > 1e-6:
            return dx / dist, dy / dist
        a = math.radians(pl.ang)
        nx, ny = -math.sin(a), math.cos(a)
        # 统一优先选朝上的那一侧。
        if ny > 0:
            nx, ny = -nx, -ny
        # 竖直板的法线没有上下分量, 按BVVD所在侧决定推开方向。
        if abs(ny) < 0.08:
            nx, ny = (-1.0, 0.0) if self.x < pl.cx else (1.0, 0.0)
        return nx, ny

    def _find_support(self, plates, tolerance=1.0):
        """寻找真正位于圆心下方的支撑面。
        不用dy符号猜支撑方向, 直接检查接触法线是否朝上; 竖直板只产生侧向碰撞。
        返回(pl,cx,cy,nx,ny,dist,min_dist), 没有支撑则返回None。
        """
        best = None
        for pl in plates:
            if not pl.alive or pl.ar.get("snap") or pl.host is self:
                continue
            cxp, cyp = pl.closest(self.x, self.y)
            dx, dy = self.x - cxp, self.y - cyp
            dist = math.hypot(dx, dy)
            min_dist = self.r + pl.w / 2
            if dist > min_dist + tolerance:
                continue
            nx, ny = self._contact_normal(pl, cxp, cyp, dx, dy, dist)
            if ny >= -0.08:                 # 法线不朝上: 不是支撑面
                continue
            item = (pl, cxp, cyp, nx, ny, dist, min_dist)
            if best is None or ny < best[4]:
                best = item                 # 选择承托方向最明确的一面
        return best

    def contact(self, plates):
        """兼容旧接口: 返回BVVD圆心应处的y坐标和支撑板。
        斜板按接触法线计算, 不再把板厚简单地从y坐标中扣除。
        """
        support = self._find_support(plates, tolerance=2.0)
        if support is not None:
            pl, cxp, cyp, nx, ny, dist, min_dist = support
            return cyp + ny * min_dist, pl
        if self.y + self.r >= GROUND - 2.0:
            return GROUND - self.r, None
        return None, None

    def support(self, plates):
        """兼容旧调用: 只返回支撑时BVVD圆心的y坐标。"""
        return self.contact(plates)[0]

    def contact_forces(self, plates):
        """接触力估算(诊断/兼容接口): 重力沿法线由支撑力抵消,
        摩擦方向优先反对实际切向速度; 静止时才用静摩擦抵消重力切向分量。
        """
        support = self._find_support(plates, tolerance=1.0)
        if support is None:
            if self.y + self.r >= GROUND - 1.0:
                return (0.0, 0.0, [None])
            return (0.0, PIG_G, [])

        pl, cxp, cyp, nx, ny, dist, min_dist = support
        # 支撑板只作竖直运动, 扣除板本身的竖直加速度后再算相对重力。
        g_eff = PIG_G - getattr(pl, "frame_ay", 0.0)
        N = max(0.0, -g_eff * ny)
        tx, ty = -ny, nx
        vt = self.vx * tx + (self.vy - getattr(pl, "vy", 0.0)) * ty
        gt = g_eff * ty
        fmax = FRICTION_MU * N
        if abs(vt) < 0.05 and abs(gt) <= fmax:
            ft = -gt
        else:
            direction = vt if abs(vt) >= 0.05 else gt
            ft = -math.copysign(fmax, direction) if abs(direction) > 1e-9 else 0.0
        ax = N * nx + ft * tx
        ay = PIG_G + N * ny + ft * ty
        return (ax, ay, [pl])

    def _head_crushed(self, pl):
        """普通装甲压到BVVD头顶弧即死亡。
        头顶区域取圆周上方120°(约1/3圆); 吸附装甲在调用前已排除。
        采用装甲真实旋转矩形的最近点, 不用中心线近似。
        """
        qx, qy = _plate_rect_closest(pl, self.x, self.y)
        dx, dy = qx - self.x, qy - self.y  # BVVD圆心→装甲实际接触点
        dist = math.hypot(dx, dy)
        if dist > self.r + 0.75:
            return False
        if dist <= 1e-7:
            return True              # 极端深度重叠: 视为头部受压
        # 上方120°弧: 接触方向与正上方夹角≤60°, 即 dy/dist ≤ -0.5。
        return dy / dist <= -0.5

    def physics(self, plates, floats, pigs=None):
        """BVVD简化刚体碰撞:
        1) 自由状态先积分重力; 接触时用法线投影消除穿透和向内速度;
        2) 只有朝上的接触法线才算支撑, 侧面只推开不托举;
        3) 沿支撑面计算切向速度, 摩擦反向于实际滑动方向;
        4) 砸死按相对接触法线速度判定, 避免把侧擦误判为落砸。
        """
        if not self.alive:
            self.frame_dx = 0.0
            self.frame_dy = 0.0
            return

        # ---- 自由运动 ----
        x0, y0 = self.x, self.y
        self.vy += PIG_G
        self.x += self.vx
        self.y += self.vy

        # ---- BVVD与装甲板碰撞: 多轮位置修正, 减少多个接触面间的残余穿透 ----
        support = None
        for _pass in range(3):
            for pl in plates:
                if not pl.alive or pl.ar.get("snap") or pl.host is self:
                    continue
                # 普通装甲压到头顶上方约1/3圆弧, BVVD直接死亡。
                # snap=1的爆反在上面的过滤条件中排除, 不会触发压头死亡。
                if self._head_crushed(pl):
                    self.alive = False
                    self.frame_dx, self.frame_dy = 0.0, 0.0
                    floats.append([tr("play.float_crushed"), self.x, self.y - 30, 60, C_RED])
                    return
                cxp, cyp = pl.closest(self.x, self.y)
                dx, dy = self.x - cxp, self.y - cyp
                dist = math.hypot(dx, dy)
                min_dist = self.r + pl.w / 2
                if dist >= min_dist:
                    continue
                nx, ny = self._contact_normal(pl, cxp, cyp, dx, dy, dist)
                rel_vx = self.vx
                rel_vy = self.vy - getattr(pl, "vy", 0.0)
                vn = rel_vx * nx + rel_vy * ny
                impact = max(0.0, -vn)
                if ny < -0.08 and impact > CRUSH_SPD:
                    self.alive = False
                    self.frame_dx, self.frame_dy = 0.0, 0.0
                    floats.append([tr("play.float_smashed"), self.x, self.y - 30, 60, C_RED])
                    return

                # 沿接触法线推出, 不再只修改y坐标。
                push = min_dist - dist + 0.001
                self.x += nx * push
                self.y += ny * push
                # 只消除朝向装甲内部的法向速度, 保留切向速度。
                if vn < 0.0:
                    self.vx -= vn * nx
                    self.vy -= vn * ny

        # ---- 选择朝上支撑面, 并精确贴合斜面 ----
        support = self._find_support(plates, tolerance=0.75)
        if support is not None:
            pl, cxp, cyp, nx, ny, dist, min_dist = support
            # 贴到圆心-接触点距离恰好等于圆半径+板半厚, 消除逐帧小幅陷入。
            self.x = cxp + nx * min_dist
            self.y = cyp + ny * min_dist

            tx, ty = -ny, nx
            pvx, pvy = 0.0, getattr(pl, "vy", 0.0)
            vt = self.vx * tx + (self.vy - pvy) * ty
            g_eff = PIG_G - getattr(pl, "frame_ay", 0.0)
            gt = g_eff * ty
            normal_load = max(0.0, -g_eff * ny)
            friction_limit = FRICTION_MU * normal_load

            if abs(vt) < 0.05 and abs(gt) <= friction_limit:
                vt = 0.0                   # 静摩擦足以抵消重力沿斜面分量
            else:
                # 动摩擦反对实际滑动方向; 尚未形成速度时才反对重力驱动方向。
                direction = vt if abs(vt) >= 0.05 else gt
                if abs(direction) > 1e-9:
                    delta = min(abs(vt), friction_limit)
                    vt -= math.copysign(delta, direction)

            self.vx = pvx + tx * vt
            self.vy = pvy + ty * vt
        else:
            # 空中阻力只作用于水平速度, 保留原有手感。
            self.vx *= 0.98

        # ---- 地面碰撞 ----
        if self.y + self.r > GROUND:
            impact = max(0.0, self.vy)
            if impact > CRUSH_SPD:
                self.alive = False
                self.frame_dx, self.frame_dy = 0.0, 0.0
                floats.append([tr("play.float_smashed"), self.x, GROUND - 30, 60, C_RED])
                return
            self.y = GROUND - self.r
            self.vy = 0.0
            # 地面摩擦: 减速而非每帧强行归零。
            self.vx *= 0.85
            if abs(self.vx) < 0.05:
                self.vx = 0.0

        # ---- BVVD互砸: 保留原有相对下落速度杀伤, 普通碰撞则对称分离 ----
        if pigs:
            for q in pigs:
                if q is self or not q.alive:
                    continue
                dx, dy = self.x - q.x, self.y - q.y
                dist = math.hypot(dx, dy)
                min_dist = self.r + q.r
                if dist >= min_dist:
                    continue
                rel_vertical = abs(self.vy - q.vy)
                if rel_vertical > CRUSH_SPD:
                    self.alive = False
                    q.alive = False
                    self.frame_dx, self.frame_dy = 0.0, 0.0
                    floats.append([tr("play.float_smashed"), self.x, self.y - 30, 60, C_RED])
                    break
                nx, ny = (dx / dist, dy / dist) if dist > 1e-6 else (1.0, 0.0)
                push = (min_dist - dist) / 2.0 + 0.001
                self.x += nx * push
                self.y += ny * push
                q.x -= nx * push
                q.y -= ny * push
                rel_n = (self.vx - q.vx) * nx + (self.vy - q.vy) * ny
                if rel_n < 0.0:
                    impulse = -rel_n / 2.0
                    self.vx += impulse * nx
                    self.vy += impulse * ny
                    q.vx -= impulse * nx
                    q.vy -= impulse * ny
                break
        self.frame_dx = self.x - x0
        self.frame_dy = self.y - y0

    def draw(self, s):
        if self.alive:
            s.blit(self.icon, self.icon.get_rect(center=(round(self.x), round(self.y))))


class Rack:
    """弹药架: 独立于装甲(Plate)/BVVD(Pig)的黄色方形实体, 中间黑色横条=存放的弹药。
    装药量charge(kg)是唯一变量, 滚轮分段步进(与装甲厚度同款策略):
      >1kg每1kg步进 / >200g每100g / >20g每10g / <20g每1g。
    殉爆判定(两个游戏性系数, 顶部RACK_KE_TH/RACK_HE_TH):
      动能穿深>弹药架当前剩余抗穿深 → 进入待殉爆状态;
      否则不殉爆, 弹药架抗穿深扣除本次动能穿深。剩余抗穿深>初始值一半为黄,
      <=初始值一半为红。爆炸射流剩余穿深>RACK_HE_TH(10mm)才殉爆;
      不超过阈值不殉爆, 不扣弹药架抗穿深, 不改变颜色。
    爆炸与弹药装药爆炸用同一套代码(fan_damage_g): 爆炸半径∝装药立方根(同弹种),
    爆炸范围0-360写死(全圆)。
    重力碰撞与装甲同款(竖直刚体求解器), 且与装甲/BVVD互相碰撞:
    - 与装甲板: 关卡初始重叠=固定连接(同Plate.fixed_overlap), 否则按SAT最小
      穿透轴分离(质量加权, 只解竖直方向), 可堆叠/可被砸;
    - 与BVVD: 顶面托住BVVD(朝上法线), 侧面推开, 压到头顶1/3圆弧=压死;
    - 受碰撞速度超过CRUSH_SPD(与BVVD受击砸死同款速度)也会殉爆。"""

    def __init__(self, cx, cy, charge_g, size=None, size_h=None):
        self.cx, self.cy = float(cx), float(cy)
        self.charge_g = float(charge_g)     # 装药量(g)
        # 长方形箱体: size=宽(px), size_h=高(px); 缺省=正方形(装药量开方缩放)
        self.size = float(size) if size else self._side(self.charge_g)
        self.size_h = float(size_h) if size_h else self.size
        self.alive = True
        self.damaged = 0.0                  # 累计被弹药架挡下的动能穿深(mm)
        self.ke_resistance = float(RACK_KE_TH)  # 当前剩余抗动能穿深(mm), 初始20, 随命中递减
        self.damage_color = None            # 受损颜色: None=原始绿色, 黄/红=受损程度
        self.cookoff_timer = None           # 待殉爆剩余帧数; None=未进入殉爆
        self.cookoff_total = 0              # 本次随机引信总帧数(用于按总时长均分两次闪烁)
        self.cookoff_elapsed = 0            # 待殉爆已经过帧数(用于红色闪烁)
        self.vy = 0.0                       # 竖直速度(px/帧, 与装甲板同款)
        self.frame_dy = 0.0
        self.frame_ay = 0.0
        self.mass = max(1.0, self.charge_g / 100.0)   # 质量=装药kg×10(装药越大越重)
        self.grounded = False               # 本帧是否被地面/支撑面托住
        self.fixed_overlap = set()          # 关卡初始重叠的装甲: 视为固定连接(同Plate)

    def corners(self, dy=0.0):
        """长方形四角(世界坐标); dy仅用于碰撞预测, 不修改对象。"""
        hw, hh = self.size / 2, self.size_h / 2
        cx, cy = self.cx, self.cy + dy
        return ((cx - hw, cy - hh), (cx + hw, cy - hh),
                (cx + hw, cy + hh), (cx - hw, cy + hh))

    def closest(self, px, py):
        """点到长方形(轴对齐)的最近点。"""
        hw, hh = self.size / 2, self.size_h / 2
        return (max(self.cx - hw, min(self.cx + hw, px)),
                max(self.cy - hh, min(self.cy + hh, py)))

    def top_edge(self):
        """上边中点(供BVVD站立判定)。"""
        return (self.cx, self.cy - self.size_h / 2)

    def support(self, px, py, r, tolerance=1.0):
        """长方形顶面是否承托圆(px,py,r): 返回(cx,cy,nx,ny,dist,min_dist)或None。
        只认朝上法线(托举); 侧面/底面接触返回None(推开由调用方处理)。"""
        hw = self.size / 2
        qx = max(self.cx - hw, min(self.cx + hw, px))
        qy = self.cy - self.size_h / 2            # 顶面
        dx, dy = px - qx, py - qy
        dist = math.hypot(dx, dy)
        min_dist = r + 0.5
        if dist > min_dist + tolerance:
            return None
        if dist < 1e-6:
            return (qx, qy, 0.0, -1.0, dist, min_dist)
        nx, ny = dx / dist, dy / dist
        if ny >= -0.08:                        # 法线不朝上: 不是支撑面
            return None
        return (qx, qy, nx, ny, dist, min_dist)

    @staticmethod
    def _side(charge_g):
        """方形边长(px): 装药量开方缩放(200g→36px基准, 1kg→80px, 5kg→180px封顶)。"""
        return max(24.0, min(180.0, 36.0 * math.sqrt(max(1.0, charge_g) / 200.0)))

    @staticmethod
    def step_g(charge_g):
        """装药量滚轮步进(与装甲厚度同款策略): >1kg每1kg / >200g每100g /
        >20g每10g / <20g每1g。返回步进量(g)。"""
        # 阈值使用 >=，确保恰好到达 20g/200g/1000g 后立即切换档位，
        # 避免出现 20→21→31 或 200→210→310 这样的跨档偏移。
        if charge_g >= 1000.0:
            return 1000.0
        if charge_g >= 200.0:
            return 100.0
        if charge_g >= 20.0:
            return 10.0
        return 1.0

    def boom_d(self):
        """殉爆用的弹种dict: 与弹药装药爆炸同一套代码/同一半径公式,
        爆炸范围0-360写死(全圆, 不随方向)。
        爆炸半径从弹药架边缘起算: 中心起算半径(同HE公式) + 0.5×对角线长度
        (中心到最远角的距离), 即爆炸从箱体边缘再向外扩一个原半径。
        爆炸穿深按HE经验关系 32×装药kg^(1/3) 反推(与弹表HE弹实测吻合:
        3OF45 7.65kg→63.1mm, M107 6.98kg→61.1mm, 均≈32×kg^(1/3))。"""
        fill_kg = self.charge_g / 1000.0
        blast_center = min(BLAST_MAX_M,
                           (fill_kg ** (1.0 / 3.0)) * BLAST_FILL_K
                           if fill_kg else 0.0) * PX_PER_M
        half_diag = 0.5 * math.hypot(self.size, self.size_h)
        return dict(name="弹药架殉爆", typ="RACK", img="", v0="0 m/s",
                    v0_ms=0.0, pen=None, fill=fill_kg, mass=None,
                    jet_pen=None, normalize=0.0, fuze_mm=None, jet_n=1,
                    guided=False, top_attack=False,
                    blast=blast_center + half_diag,
                    boom_pen=32.0 * (fill_kg ** (1.0 / 3.0)),
                    boom_ang=(0.0, 360.0), boom_world=False,
                    color=(255, 140, 0), trait="", intro=[])

    def hit(self, sh, seg_p0, seg_p1):
        """炮弹撞弹药架(运动线段 vs 长方形)。返回:
          "cookoff"=进入待殉爆状态(弹体已消耗) / "blocked"=挡下(弹体已消耗) / None=没碰到。
        判定顺序: 先按运动线段找接触点, 再比较两种剩余穿深:
        1) 动能穿深>弹药架当前剩余抗穿深 → 待殉爆; 否则扣除本次动能穿深;
           剩余抗穿深>初始抗穿深一半时黄色, <=一半时红色。
        2) 爆炸射流剩余穿深>RACK_HE_TH(10mm) → 待殉爆; 否则不殉爆且不扣值、不变色。
        任一条件满足即可殉爆。"""
        if not self.alive:
            return None
        hit = seg_rect_hit(seg_p0, seg_p1, self.cx, self.cy,
                           self.size, 0.0, self.size_h, slack=8)
        if hit is None:
            return None
        (cx, cy), _n = hit
        if self.cookoff_timer is not None:
            return "blocked"               # 待殉爆箱体仍是实体, 后续炮弹不能穿过
        ke = sh.pen()                       # 当前剩余动能穿深(mm), 已扣除此前穿甲消耗
        he = max(0.0, sh.d.get("boom_pen") or 0.0)  # 当前可用爆炸射流穿深(mm)
        # 动能穿深与爆炸射流穿深是两条独立判定路径, 任一超过对应阈值即殉爆。
        if ke > self.ke_resistance or he > RACK_HE_TH:
            return "cookoff"

        # 两种穿深均未达到殉爆条件: 弹药架挡下炮弹。
        # 只有动能穿深会消耗弹药架自身的抗穿深; HE不足时不扣任何值、不改变颜色。
        if ke > 0.0:
            absorbed = min(ke, self.ke_resistance)
            self.ke_resistance = max(0.0, self.ke_resistance - absorbed)
            self.damaged += absorbed
            if self.ke_resistance > (RACK_KE_TH * 0.5):
                self.damage_color = (225, 203, 61)  # #E1CB3D 黄色
            else:
                self.damage_color = (222, 33, 33)   # #DE2121 红色
        return "blocked"

    def draw(self, s, hover=False):
        """弹药箱外观: 军绿箱体; 受损后按剩余穿深变黄/红, 待殉爆时红色闪烁。"""
        if not self.alive:
            return
        hw, hh = self.size / 2, self.size_h / 2
        r = pygame.Rect(round(self.cx - hw), round(self.cy - hh),
                        round(self.size), round(self.size_h))
        if self.cookoff_timer is not None:
            # 两次红色闪烁: 无论随机引信长短, 都均分为红/正常/红/正常四段。
            # 因此始终完整闪两次, 最后一次熄灭后殉爆。
            total = max(1, self.cookoff_total)
            phase = min(3, (self.cookoff_elapsed * 4) // total)
            flashing_red = (phase % 2 == 0)
            if flashing_red:
                body = lid = (255, 0, 0)             # #FF0000
                edge = (105, 0, 0)
            else:
                body = self.damage_color or RACK_BODY
                lid, edge = RACK_LID, RACK_EDGE
        elif hover:
            body, lid, edge = C_HOVER, C_HOVER, C_HOVER
        elif self.damage_color is not None:
            body = self.damage_color
            # 顶盖比主体稍亮, 但保持用户指定的主体颜色。
            lid = tuple(min(255, int(c + (255 - c) * 0.16)) for c in body)
            edge = RACK_EDGE
        else:
            body, lid, edge = RACK_BODY, RACK_LID, RACK_EDGE
        # 箱体(上浅下深: 顶盖条+主体, 立体感)
        pygame.draw.rect(s, body, r)
        lid_h = max(3, int(self.size_h * 0.16))
        pygame.draw.rect(s, lid, pygame.Rect(r.x, r.y, r.w, lid_h))
        pygame.draw.rect(s, edge, r, 3)
        # 四角加固件(深色小方块, 军械箱特征)
        if min(self.size, self.size_h) >= 34:
            cs = max(4, int(min(self.size, self.size_h) * 0.14))   # 角件边长
            for cx_, cy_ in ((r.x, r.y), (r.right - cs, r.y),
                             (r.x, r.bottom - cs), (r.right - cs, r.bottom - cs)):
                pygame.draw.rect(s, edge, pygame.Rect(cx_, cy_, cs, cs))
        # 顶部提手(小矩形把手, 弹药箱特征)
        if self.size >= 40:
            hw_ = max(8, int(self.size * 0.3))
            hh_ = max(3, int(self.size_h * 0.08))
            hx = round(self.cx - hw_ / 2)
            hy = r.y - hh_ + 1
            pygame.draw.rect(s, edge, pygame.Rect(hx, hy, hw_, hh_),
                             border_radius=2)
        # 铆钉(箱体边缘小圆点)
        if min(self.size, self.size_h) >= 46:
            rr = max(2, int(min(self.size, self.size_h) * 0.045))
            inset = max(5, int(min(self.size, self.size_h) * 0.12))
            for rx, ry in ((r.x + inset, r.y + inset),
                           (r.right - inset, r.y + inset),
                           (r.x + inset, r.bottom - inset),
                           (r.right - inset, r.bottom - inset)):
                pygame.draw.circle(s, edge, (rx, ry), rr)
        # 箱体保持干净外观: 不再绘制内部弹药图标/标记。


class Nail:
    """钉子: 固定在关卡某一点的锚点。经过该点的装甲板/弹药架(连同其固定
    连接组)被钉住不再坠落; 对BVVD无效(不碰撞/不支撑/不阻挡)。"""

    def __init__(self, x, y):
        self.x, self.y = float(x), float(y)

    def draw(self, s):
        x, y = round(self.x), round(self.y)
        # 十字定位线
        pygame.draw.line(s, (45, 48, 56), (x - 9, y), (x + 9, y), 2)
        pygame.draw.line(s, (45, 48, 56), (x, y - 9), (x, y + 9), 2)
        # 钉帽(浅灰圆+深色描边)
        pygame.draw.circle(s, (210, 214, 224), (x, y), 5)
        pygame.draw.circle(s, (45, 48, 56), (x, y), 5, 2)
        pygame.draw.circle(s, (45, 48, 56), (x, y), 1)


class Shell:
    def __init__(self, d, sprite):
        self.d = d
        self.sprite = sprite          # pic弹图(朝上), 绘制时旋转
        self.x, self.y = ANCHOR
        self.px, self.py = ANCHOR
        self.vx = self.vy = 0.0
        self.state = "ready"          # ready → aim → fly → done
        self.dist = 0.0
        self.t = 0
        self.ghead = 0.0              # 导弹引导弹轴(不含重力下垂, 防断引导后栽头)
        self.drop = 0.0               # 导弹轨迹下垂量(位置级, 封顶, 不影响弹轴)
        self.trail = []
        self.cooldown = 0             # 穿板冷却帧数(防同一块板反复判定)
        self.cd_plate = None          # 冷却针对的板(只挡本板, 不挡其他板)
        self.worn = 0.0               # 已消耗穿深(mm): 每穿一层板扣其等效厚度
        self.fuz = d.get("fuze_mm")   # 引信余量(mm): 穿甲逐层扣减, ≤0=打火(碰到就炸)
        self.pending_boom = None      # 近炸/自毁挂起爆炸

    def pen(self):
        """当前剩余动能穿深(mm): 总穿深一定, 每穿一层板扣其实际等效厚度;
        叠加飞行距离衰减(dist(px)→实弹距离)。"""
        if self.d["pen"] is None:
            return 0.0
        dist_m = self.dist / PX_PER_M * DIST_K
        decay = min(dist_m / MAXD_M, 1)
        # 衰减比按弹种: APCR存速差衰减快(0.5), APFSDS几乎不衰减(0.15), 其他0.35
        fall = 0.5 if self.d["typ"] == "APCR" else (0.15 if self.d["typ"] == "APFSDS" else 0.35)
        base = self.d["pen"] * (1 - fall * decay)
        return max(0.0, base - self.worn)          # 扣除已消耗的穿深

    def jet_pen_now(self):
        """当前剩余射流穿深(mm): 总穿深一定, 每穿一层板扣其厚度。"""
        return max(0.0, (self.d["jet_pen"] or 0.0) - self.worn)

    def angle(self):
        """弹图朝上绘制, 旋转角=速度方向-90°使弹头指向飞行方向; 静止时朝右。"""
        if self.state == "fly":
            return -math.degrees(math.atan2(self.vy, self.vx)) - 90
        dx, dy = ANCHOR[0] - self.x, ANCHOR[1] - self.y
        if self.state == "aim" and (dx or dy):
            return -math.degrees(math.atan2(dy, dx)) - 90
        return -90.0    # ready态: 弹头朝右(战场方向), 不朝上

    def launch(self, vx, vy):
        m = self.d["spd"]
        self.vx, self.vy = vx * m, vy * m
        self.ghead = math.atan2(self.vy, self.vx)   # 引导弹轴随发射方向初始化
        self.state = "fly"

    def step(self):
        if self.state != "fly":
            return
        self.px, self.py = self.x, self.y
        self.t += 1
        if self.d.get("guided"):
            mx, my = _LOGIC_MOUSE   # 鼠标逻辑坐标(main每帧换算好; 回归测试可注入)
            # 引导条件: 鼠标在弹头那一侧(弹体横轴前方180°半平面)才转向;
            # 鼠标在弹尾一侧180°则直线前飞
            hx, hy = math.cos(self.ghead), math.sin(self.ghead)   # 弹轴(引导基准方向)
            sx, sy = mx - self.x, my - self.y     # 弹→鼠标向量
            fwd = hx * sx + hy * sy               # 前向分量>0 = 鼠标在弹头侧半平面
            if fwd > 0:
                des = math.atan2(sy, sx)
                dd = (des - self.ghead + math.pi) % (2 * math.pi) - math.pi
                lim = math.radians(GUIDE_TURN)
                self.ghead += max(-lim, min(lim, dd))
            sp = min(math.hypot(self.vx, self.vy) + GUIDE_ACC, GUIDE_MAXSP)
            # 速度=弹轴方向×速率; 重力只产生位置级下垂(封顶), 永不改变弹轴
            self.vx, self.vy = math.cos(self.ghead) * sp, math.sin(self.ghead) * sp
            self.drop = min(getattr(self, "drop", 0.0) + GRAVITY * GUIDED_G_K,
                            5.0 * GRAVITY * GUIDED_G_K)
            if self.t > GUIDE_LIFE:
                self.pending_boom = (self.x, self.y)
        else:
            self.vy += GRAVITY * self.d["grav"]
        self.x += self.vx
        self.y += self.vy + (self.drop if self.d.get("guided") else 0.0)
        self.dist += math.hypot(self.vx, self.vy)
        self.trail.append((self.x, self.y))
        if len(self.trail) > 10:
            self.trail.pop(0)

    def draw(self, s):
        for i, (tx, ty) in enumerate(self.trail[:-1]):
            k = (i + 1) / len(self.trail)
            pygame.draw.circle(s, self.d["color"], (round(tx), round(ty)),
                               max(1, int(3 * k)))
        rot = pygame.transform.rotozoom(self.sprite, self.angle(), 1)
        s.blit(rot, rot.get_rect(center=(round(self.x), round(self.y))))


# ================= 关卡持久化(levels.json) =================
LEVELS_PATH = os.path.join(BASE, "levels.json")
SETTINGS_PATH = os.path.join(BASE, "settings.json")   # 主界面"设置"(界面语言/成员组语音语种)


# ================= 界面多语言 =================
# 每种语言一列; 列名就是"设置→界面语言"下拉里的选项(按此顺序自动生成, 不另写列表)。
# 新增语言: 在这里加一列并补齐键名, 设置里就会出现该选项; 缺键回退到第一列中文。
# 代码只引用键名, 显示时按当前列查表。仅界面文字入表; 弹种/装甲的名称、特性、简介仍为 CSV 数据原文。
UI_TEXT = {
    "zh-中文": {
        "window.title": "angry3bm60",
        "menu.title": "愤怒的3bm60",
        "menu.start": "开始作战",
        "menu.workshop": "创意工坊",
        "menu.editor": "关卡设计",
        "menu.settings": "设置",
        "workshop.title": "创意工坊",
        "workshop.import_shells": "导入炮弹",
        "workshop.export_shells": "导出炮弹",
        "workshop.import_armors": "导入装甲",
        "workshop.export_armors": "导出装甲",
        "workshop.import_levels": "导入关卡",
        "workshop.export_levels": "导出关卡",
        "workshop.levels_soon": "关卡导入导出暂未开放",
        "workshop.back_hint": "ESC返回主菜单",
        "workshop.dlg_title": "发现重复条目",
        "workshop.dlg_msg": "「{name}」已存在，是否覆盖？",
        "workshop.dlg_overwrite": "覆盖",
        "workshop.dlg_skip": "停止导入这一个",
        "workshop.msg_imported": "导入完成：新增 {a} · 覆盖 {o} · 跳过 {s} · 无效 {i}",
        "workshop.msg_exported": "已导出 {n} 条 → {name}",
        "workshop.err_format": "文件为空或没有可导入的有效条目",
        "workshop.err_failed": "操作失败：{err}",
        "workshop.sel_title_shells": "选择要导出的炮弹",
        "workshop.sel_title_armors": "选择要导出的装甲",
        "workshop.sel_all": "全选",
        "workshop.sel_none": "全不选",
        "workshop.sel_invert": "反选",
        "workshop.sel_confirm": "确认导出",
        "workshop.sel_back": "返回",
        "workshop.sel_count": "已选 {n} / {t}",
        "workshop.sel_hint": "点击条目勾选/取消 · 滚轮滚动 · ESC返回",
        "workshop.sel_none_err": "请至少选择一条要导出的条目",
        "settings.title": "设置",
        "settings.language": "界面语言",
        "settings.crew_voice": "成员组语音",
        "settings.back_hint": "ESC返回主菜单",
        "select.title": "选择关卡",
        "select.hint": "点击关卡卡牌开始作战 · 滚轮翻页 · ESC返回主菜单",
        "play.hud": "关卡{n}   剩余弹药数：{ammo}   剩余bvvd数：{bvvd}",
        "play.unit_destroyed": "摧毁单位",
        "play.mission_complete": "任务完成",
        "play.mission_failed": "任务失败",
        "play.lose_subtitle": "胜败乃兵家常事，但是下一次我们会赢回来的",
        "play.exit": "退出",
        "play.retry": "重试本关",
        "play.next": "下一关",
        "play.float_blocked": "挡下!",
        "play.float_ricochet": "跳弹!",
        "play.float_no_pen": "未穿!",
        "play.float_crushed": "压死!",
        "play.float_smashed": "砸死!",
        "detail.trait_label": "特性: ",
        "detail.type_speed": "种类: {typ}    初速: {v0}",
        "detail.kinetic_pen": "动能穿深: {pen:g} mm",
        "detail.explosive_pen": "爆炸穿深: {jet:g} mm",
        "detail.filler": "装药: {fill:g} kg",
        "detail.filler_none": "装药: 无",
        "detail.mass": "弹头质量: {mass:g} kg",
        "detail.ricochet_angle": "强制跳弹角: {ra:g}°",
        "detail.ricochet_none": "跳弹: 无",
        "detail.normalization": "转正角: {norm:+g}°",
        "detail.fuze_sensitivity": "引信灵敏度: {fm:g} mm",
        "detail.fuze_instant": "引信: 瞬发",
        "detail.blast_radius": "爆炸半径: {r:g} m",
        "detail.blast_arc": " · 扇形{a:g}~{b:g}°",
        "detail.close_hint": "(点击任意处关闭)",
        "hover.speed": "初速: {v0}",
        "hover.filler": " · 装药: {fill:g}kg",
        "hover.kinetic_pen": "动能穿深: {pen:g}mm",
        "hover.explosive_pen": "爆炸穿深: {jet:g}mm",
        "hover.blast_radius": "爆炸半径: {r:g}m",
        "editor.tool_armor": "1 装甲",
        "editor.tool_bvvd": "2 BVVD",
        "editor.tool_ammo_rack": "3 弹药架",
        "editor.tool_nail": "4 钉子",
        "editor.tool_delete": "5 删除",
        "editor.drag_charge": "装药{g:g}g {w:.0f}×{h:.0f}px",
        "editor.drag_plate": "长{ln}px 厚{t}mm 角{ang}°",
        "editor.era_invalid": "✕ 只能贴在装甲板或BVVD上",
        "editor.thickness_readout": "T={t}mm",
        "editor.charge_readout": "装药量={g:g}g",
        "editor.nail_hint": "钉子: 点击放置 · 钉住经过该点的装甲/弹药架(对BVVD无效)",
        "editor.bvvd_radius": "BVVD半径 r={r}",
        "editor.new": "＋新建",
        "editor.saved": "已保存",
        "editor.rename": "改名",
        "editor.delete_level": "删关",
        "editor.ammo": "弹药",
        "editor.ammo_help": "左: 全部弹种(点击=加入右舱1发) · 右: 本关弹舱(点击=移除) · 滚轮滚动",
        "editor.bay_header": "本关弹舱 ×{n}(点击移除)",
        "editor.deleted_shell": "(已删除弹种)",
        "editor.ammo_footer": "点左加弹 · 点右删弹 · 出战弹药=弹舱实载",
        "editor.rename_hint": "输入新关卡名(最多{n}字) · 回车确认 · ESC取消",
        "editor.help_armor": "装甲工具: 点材质条选类型 · 装甲板类拖拽画 · 爆反点击贴附(贴装甲板/BVVD表面) · 1/2/3/4/5切工具",
        "editor.help_other": "弹药架: 拉斜对角放置 · 滚轮调装药量 · 钉子: 点击放置(钉住经过该点的装甲/弹药架, 对BVVD无效) · S 保存 · X 清空 · ESC返回",
    },
    "en-English": {
        "window.title": "angry3bm60",
        "menu.title": "Angry 3bm60",
        "menu.start": "Start Battle",
        "menu.workshop": "Workshop",
        "menu.editor": "Level Editor",
        "menu.settings": "Settings",
        "workshop.title": "Workshop",
        "workshop.import_shells": "Import Shells",
        "workshop.export_shells": "Export Shells",
        "workshop.import_armors": "Import Armor",
        "workshop.export_armors": "Export Armor",
        "workshop.import_levels": "Import Levels",
        "workshop.export_levels": "Export Levels",
        "workshop.levels_soon": "Level import/export is not available yet",
        "workshop.back_hint": "ESC: back to main menu",
        "workshop.dlg_title": "Duplicate Entry",
        "workshop.dlg_msg": "\"{name}\" already exists. Overwrite it?",
        "workshop.dlg_overwrite": "Overwrite",
        "workshop.dlg_skip": "Skip This One",
        "workshop.msg_imported": "Import done: added {a} · overwritten {o} · skipped {s} · invalid {i}",
        "workshop.msg_exported": "Exported {n} entries → {name}",
        "workshop.err_format": "Empty file or no valid entries to import",
        "workshop.err_failed": "Failed: {err}",
        "workshop.sel_title_shells": "Select Shells to Export",
        "workshop.sel_title_armors": "Select Armor to Export",
        "workshop.sel_all": "Select All",
        "workshop.sel_none": "Select None",
        "workshop.sel_invert": "Invert",
        "workshop.sel_confirm": "Export Selected",
        "workshop.sel_back": "Back",
        "workshop.sel_count": "Selected {n} / {t}",
        "workshop.sel_hint": "Click an entry to toggle · Wheel to scroll · ESC: back",
        "workshop.sel_none_err": "Select at least one entry to export",
        "settings.title": "Settings",
        "settings.language": "Interface Language",
        "settings.crew_voice": "Crew Voice",
        "settings.back_hint": "ESC: Back to main menu",
        "select.title": "Select Level",
        "select.hint": "Click a level card to start · Scroll wheel to turn pages · ESC: Back to main menu",
        "play.hud": "Level {n}   Ammo left: {ammo}   BVVD left: {bvvd}",
        "play.unit_destroyed": "Target destroyed",
        "play.mission_complete": "Mission accomplished",
        "play.mission_failed": "Mission failed",
        "play.lose_subtitle": "We've lost, but next time victory will be ours.",
        "play.exit": "Exit",
        "play.retry": "Retry",
        "play.next": "Next Level",
        "play.float_blocked": "Blocked!",
        "play.float_ricochet": "Ricochet!",
        "play.float_no_pen": "No penetration!",
        "play.float_crushed": "Crushed!",
        "play.float_smashed": "Crushed!",
        "detail.trait_label": "Trait: ",
        "detail.type_speed": "Type: {typ}    Muzzle velocity: {v0}",
        "detail.kinetic_pen": "Kinetic penetration: {pen:g} mm",
        "detail.explosive_pen": "Explosive penetration: {jet:g} mm",
        "detail.filler": "Explosive filler: {fill:g} kg",
        "detail.filler_none": "Explosive filler: none",
        "detail.mass": "Projectile mass: {mass:g} kg",
        "detail.ricochet_angle": "Ricochet angle: {ra:g}°",
        "detail.ricochet_none": "Ricochet: none",
        "detail.normalization": "Normalization: {norm:+g}°",
        "detail.fuze_sensitivity": "Fuze sensitivity: {fm:g} mm",
        "detail.fuze_instant": "Fuze: instant",
        "detail.blast_radius": "Blast radius: {r:g} m",
        "detail.blast_arc": " · Arc {a:g}~{b:g}°",
        "detail.close_hint": "(Click anywhere to close)",
        "hover.speed": "Muzzle velocity: {v0}",
        "hover.filler": " · Filler: {fill:g}kg",
        "hover.kinetic_pen": "Kinetic pen.: {pen:g}mm",
        "hover.explosive_pen": "Explosive pen.: {jet:g}mm",
        "hover.blast_radius": "Blast radius: {r:g}m",
        "editor.tool_armor": "1 Armor",
        "editor.tool_bvvd": "2 BVVD",
        "editor.tool_ammo_rack": "3 Ammo Rack",
        "editor.tool_nail": "4 Nail",
        "editor.tool_delete": "5 Delete",
        "editor.drag_charge": "Charge {g:g}g {w:.0f}×{h:.0f}px",
        "editor.drag_plate": "Len {ln}px  Thick {t}mm  Angle {ang}°",
        "editor.era_invalid": "✕ Can only attach to armor plates or BVVD",
        "editor.thickness_readout": "T={t}mm",
        "editor.charge_readout": "Charge={g:g}g",
        "editor.nail_hint": "Nail: click to place · pins armor plates/ammo racks at this point (not BVVD)",
        "editor.bvvd_radius": "BVVD radius r={r}",
        "editor.new": "+ New",
        "editor.saved": "Saved",
        "editor.rename": "Rename",
        "editor.delete_level": "Delete",
        "editor.ammo": "Ammo",
        "editor.ammo_help": "Left: all shells (click = +1 to right bay) · Right: level bay (click = remove) · Wheel: scroll",
        "editor.bay_header": "Level bay ×{n} (click to remove)",
        "editor.deleted_shell": "(removed type)",
        "editor.ammo_footer": "Click left to add · Click right to remove · Battle ammo = bay contents",
        "editor.rename_hint": "New level name (max {n} chars) · Enter: confirm · ESC: cancel",
        "editor.help_armor": "Armor: pick a material below · drag to draw plates · click to attach ERA (to armor/BVVD) · 1/2/3/4/5 switch tool",
        "editor.help_other": "Ammo rack: drag diagonally · wheel: charge · Nail: click (pins plates/racks; not BVVD) · S: save · X: clear · ESC: back",
    },
    "ru-Русский": {
        "window.title": "angry3bm60",
        "menu.title": "Злой 3bm60",
        "menu.start": "Начать битву!",
        "menu.workshop": "Мастерская",
        "menu.editor": "Мастерская уровней",
        "menu.settings": "Настройки",
        "workshop.title": "Мастерская",
        "workshop.import_shells": "Импорт снарядов",
        "workshop.export_shells": "Экспорт снарядов",
        "workshop.import_armors": "Импорт брони",
        "workshop.export_armors": "Экспорт брони",
        "workshop.import_levels": "Импорт уровней",
        "workshop.export_levels": "Экспорт уровней",
        "workshop.levels_soon": "Импорт/экспорт уровней пока недоступен",
        "workshop.back_hint": "ESC — назад в главное меню",
        "workshop.dlg_title": "Найден дубликат",
        "workshop.dlg_msg": "«{name}» уже существует. Перезаписать?",
        "workshop.dlg_overwrite": "Перезаписать",
        "workshop.dlg_skip": "Пропустить эту запись",
        "workshop.msg_imported": "Импорт завершён: добавлено {a} · перезаписано {o} · пропущено {s} · неверных {i}",
        "workshop.msg_exported": "Экспортировано {n} → {name}",
        "workshop.err_format": "Пустой файл или нет корректных записей для импорта",
        "workshop.err_failed": "Ошибка: {err}",
        "workshop.sel_title_shells": "Выберите снаряды для экспорта",
        "workshop.sel_title_armors": "Выберите броню для экспорта",
        "workshop.sel_all": "Выбрать все",
        "workshop.sel_none": "Снять все",
        "workshop.sel_invert": "Инвертировать",
        "workshop.sel_confirm": "Экспортировать",
        "workshop.sel_back": "Назад",
        "workshop.sel_count": "Выбрано {n} / {t}",
        "workshop.sel_hint": "Клик — выбрать/снять · Колесо — прокрутка · ESC — назад",
        "workshop.sel_none_err": "Выберите хотя бы одну запись для экспорта",
        "settings.title": "Настройки",
        "settings.language": "Язык интерфейса",
        "settings.crew_voice": "Голос экипажа",
        "settings.back_hint": "ESC: Назад в главное меню",
        "select.title": "Выбор уровня",
        "select.hint": "Нажмите на уровень, чтобы начать ·  Прокрутите колесико мыши для смены страниц · ESC: Назад в главное меню",
        "play.hud": "Уровень {n}   Снарядов в запасе: {ammo}   BVVD осталось: {bvvd}",
        "play.unit_destroyed": "Техника уничтожена",
        "play.mission_complete": "Миссия выполнена",
        "play.mission_failed": "Миссия провалена",
        "play.lose_subtitle": "Мы проиграли, но в следующий раз победа будет за нами",
        "play.exit": "Выход",
        "play.retry": "Заново",
        "play.next": "Следующий уровень",
        "play.float_blocked": "Заблокирован!",
        "play.float_ricochet": "Рикошет!",
        "play.float_no_pen": "Не пробил!",
        "play.float_crushed": "Раздавлен!",
        "play.float_smashed": "Размазан!",
        "detail.trait_label": "Характеристика: ",
        "detail.type_speed": "Тип: {typ}    Нач. скорость: {v0}",
        "detail.kinetic_pen": "Кинетическое пробитие: {pen:g} мм",
        "detail.explosive_pen": "Фугасное пробитие: {jet:g} мм",
        "detail.filler": "Заряд ВВ: {fill:g} кг",
        "detail.filler_none": "Заряд ВВ: нет",
        "detail.mass": "Масса снаряда: {mass:g} кг",
        "detail.ricochet_angle": "Угол рикошета: {ra:g}°",
        "detail.ricochet_none": "Рикошет: нет",
        "detail.normalization": "Нормализация: {norm:+g}°",
        "detail.fuze_sensitivity": "Чувствительность взрывателя: {fm:g} мм",
        "detail.fuze_instant": "Взрыватель: мгновенный",
        "detail.blast_radius": "Радиус взрыва: {r:g} м",
        "detail.blast_arc": " · Сектор {a:g}~{b:g}°",
        "detail.close_hint": "(Нажмите в любом месте, чтобы закрыть)",
        "hover.speed": "Нач. скорость: {v0}",
        "hover.filler": " · Заряд: {fill:g}кг",
        "hover.kinetic_pen": "Кин. пробитие: {pen:g}мм",
        "hover.explosive_pen": "Фуг. пробитие: {jet:g}мм",
        "hover.blast_radius": "Радиус взрыва: {r:g}м",
        "editor.tool_armor": "1 Броня",
        "editor.tool_bvvd": "2 BVVD",
        "editor.tool_ammo_rack": "3 Боеукладка",
        "editor.tool_nail": "4 Гвоздь",
        "editor.tool_delete": "5 Удалить",
        "editor.drag_charge": "Заряд {g:g}г {w:.0f}×{h:.0f}px",
        "editor.drag_plate": "Длина {ln}px  Толщ. {t}мм  Угол {ang}°",
        "editor.era_invalid": "✕ Только к бронеплитам или BVVD",
        "editor.thickness_readout": "T={t}мм",
        "editor.charge_readout": "Заряд={g:g}г",
        "editor.nail_hint": "Гвоздь: клик — поставить · крепит бронеплиты/боеукладку в этой точке (на BVVD не действует)",
        "editor.bvvd_radius": "Радиус BVVD r={r}",
        "editor.new": "+ Новый",
        "editor.saved": "Сохранено",
        "editor.rename": "Переим.",
        "editor.delete_level": "Удалить",
        "editor.ammo": "Боепр.",
        "editor.ammo_help": "Слева: все снаряды (клик — +1) · Справа: отсек (клик — убрать) · Колесо — прокрутка",
        "editor.bay_header": "Отсек ×{n} (клик — убрать)",
        "editor.deleted_shell": "(тип удалён)",
        "editor.ammo_footer": "Слева — добавить · Справа — убрать · В бой идёт содержимое отсека",
        "editor.rename_hint": "Новое имя уровня (до {n} симв.) · Enter — подтвердить · ESC — отмена",
        "editor.help_armor": "Броня: выберите материал ниже · Протяните для рисования плит · Взрвная плита — кликом на броню/BVVD · 1/2/3/4/5 — сменить инструмент",
        "editor.help_other": "Боеукладка: протяни диагонально · колесо: заряд · Гвоздь: нажать (плиты/ящик; не BVVD) · S: сохранить · X: очистить · ESC: назад",
    },
}
UI_LANG = next(iter(UI_TEXT))      # 当前界面语言 = 表里的列名(存 settings.json)


def default_ui_lang():
    """默认界面语言 = 表的第一列(中文)。"""
    return next(iter(UI_TEXT))


def set_ui_lang(code):
    """切换当前界面语言; 不在表里的列名回退第一列。"""
    global UI_LANG
    UI_LANG = code if code in UI_TEXT else default_ui_lang()


def tr(key):
    """按当前界面语言取表里的文字; 当前列缺键回退第一列, 都没有则原样返回键名。"""
    col = UI_TEXT.get(UI_LANG) or {}
    if key in col:
        return col[key]
    return next(iter(UI_TEXT.values()), {}).get(key, key)


def ui_lang_code():
    """当前界面语言列名的语言代码: 'zh-中文' → 'zh'。"""
    return str(UI_LANG).split("-", 1)[0].strip().lower()


def shell_intro(d):
    """取当前界面语言的炮弹简介行; 该语言缺内容时回退中文。"""
    by = d.get("intro_by_lang") or {}
    return by.get(ui_lang_code()) or by.get("zh") or []


def shell_trait(d):
    """取当前界面语言的炮弹短特性; 该语言缺内容时回退中文。"""
    by = d.get("trait_by_lang") or {}
    return by.get(ui_lang_code()) or by.get("zh") or ""


def armor_name(arn):
    """装甲显示名: 按当前界面语言取 armors.csv 的 zh/ru/en 列; 缺列回退中文/内部键。"""
    ar = ARMORS.get(arn)
    if not ar:
        return arn
    names = ar.get("names") or {}
    return names.get(ui_lang_code()) or names.get("zh") or arn


def crew_langs():
    """成员组语音语种列表: 扫 sound/crew/ 下的子文件夹, 按字母顺序排列(不写死)。
    以后加语种只需在 sound/crew/ 下建文件夹放音频。"""
    cdir = os.path.join(BASE, "sound", "crew")
    if not os.path.isdir(cdir):
        return []
    return sorted(d for d in os.listdir(cdir)
                  if os.path.isdir(os.path.join(cdir, d)))


def load_settings():
    """读 settings.json(不存在/损坏=默认值); 语音语种回退第一个, 界面语言回退表的第一列。"""
    langs = crew_langs()
    out = {"crew_lang": langs[0] if langs else "", "lang": default_ui_lang()}
    if os.path.exists(SETTINGS_PATH):
        try:
            with open(SETTINGS_PATH, encoding="utf-8") as f:
                data = json.load(f)
            if data.get("crew_lang") in langs:
                out["crew_lang"] = data["crew_lang"]
            if data.get("lang") in UI_TEXT:
                out["lang"] = data["lang"]
        except Exception:
            pass
    return out


def save_settings(settings):
    try:
        with open(SETTINGS_PATH, "w", encoding="utf-8") as f:
            json.dump(settings, f, ensure_ascii=False, indent=1)
    except Exception:
        pass


def default_level():
    """第1关: 复刻经典布局(旋转长方形板)。"""
    return dict(
        name="钢铁防线",
        shots=10,
        shells=None, ammo=None,
        mm2px=MM2PX,
        plates=[dict(cx=473, cy=(GROUND + 350) / 2, ln=330, t=40, ang=-84),   # 薄板
                dict(cx=660, cy=(GROUND + 385) / 2, ln=340, t=300, ang=-33),  # 45°斜重甲
                dict(cx=840, cy=(GROUND + 330) / 2, ln=310, t=500, ang=-88)], # 巨甲
        pigs=[dict(x=545, r=20),            # A板后地面
              dict(x=474, r=17, y=333),     # A板顶上蹲着(板毁坠落摔死)
              dict(x=590, r=20),            # 开阔地白给
              dict(x=745, r=20),            # B板后
              dict(x=710, r=18, y=370),     # B板顶上(跌落矮, 摔不死)
              dict(x=872, r=18)])           # C重甲后贴墙


def empty_level():
    return dict(name="新关卡", shots=NUM_SHOTS, shells=None, ammo=None,
                mm2px=MM2PX,
                magazine=[], bay=[], plates=[], pigs=[], racks=[], nails=[])


def load_levels():
    """读 levels.json; 不存在则内置默认关卡。
    旧存档兼容: 关卡缺 racks/nails 键时补空列表(弹药架/钉子功能上线前的存档);
    缺 mm2px 键时补默认系数(每关装甲厚度换算滑条上线前的存档)。"""
    if os.path.exists(LEVELS_PATH):
        try:
            with open(LEVELS_PATH, encoding="utf-8") as f:
                data = json.load(f)
            if data.get("levels"):
                for lv in data["levels"]:
                    lv.setdefault("racks", [])
                    lv.setdefault("nails", [])
                    lv.setdefault("mm2px", MM2PX)
                return data["levels"]
        except Exception:
            pass
    return [default_level()]


def save_levels(levels):
    with open(LEVELS_PATH, "w", encoding="utf-8") as f:
        json.dump({"levels": levels}, f, ensure_ascii=False, indent=1)


def spawn_level(level, sprites):
    """关卡dict → (plates, pigs, ammo, racks, nails)。
    关卡数据恒存900×600基准坐标; 生成时按RES_X/RES_Y平移到当前分辨率
    (地面线对齐), 元素大小1:1不变, 战场更宽时关卡居中。
    吸附型装甲(爆反)自动绑定宿主(接触的钢板/BVVD头): 宿主动随之动,
    宿主消失时爆反一起消失(era_follow)。
    弹药(用户口径): level["shells"]=本关可用弹种名列表(缺省=全部);
    level["ammo"]={弹名:数量}(缺省=每弹shots发; "shots"=总弹药数仍有效)。"""
    k_mm = level_mm2px(level)
    plates = [Plate(p["cx"] + RES_X, p["cy"] + RES_Y, p["ln"], p["t"],
                    p.get("ang", 0), p.get("arn", "轧压均质"), p.get("eq"), k_mm)
              for p in level["plates"]]
    # 关卡设计时已经相互重叠的普通装甲视为固定连接(焊接/叠合结构)。
    # 这些关系在运行期间保持, 由 plates_fall 作为整体坠落, 不互相挤开。
    for i, pl in enumerate(plates):
        if pl.ar.get("snap"):
            continue
        for other in plates[i + 1:]:
            if other.ar.get("snap"):
                continue
            if _plates_overlap(pl, other):
                pl.fixed_overlap.add(other)
                other.fixed_overlap.add(pl)
    pigs = []
    for q in level["pigs"]:
        pigs.append(Pig(q["x"] + RES_X, q["r"],
                        y=(q["y"] + RES_Y) if q.get("y") is not None else None))
    # 吸附型装甲绑定宿主: 与之接触(线段距<半厚和+4)的钢板, 或圆上的BVVD头
    for pl in plates:
        if not pl.ar.get("snap"):
            continue
        for o in plates:
            if o is pl or not o.alive or o.ar.get("snap"):
                continue
            if seg_seg_dist(pl.p1, pl.p2, o.p1, o.p2) < pl.w / 2 + o.w / 2 + 4:
                pl.host = o
                pl.hoff = (pl.cx - o.cx, pl.cy - o.cy, pl.ang - o.ang)
                break
        if pl.host is None:
            for q in pigs:
                if math.hypot(pl.cx - q.x, pl.cy - q.y) < q.r + pl.ln / 2:
                    pl.host = q
                    pl.hoff = (pl.cx - q.x, pl.cy - q.y)
                    break
    # ---- 携带量(新口径: bay=关卡弹舱, 出战弹药=舱内实载; 旧字段shells/ammo不再用) ----
    # 弹舱里已从data/shells.csv删除的弹种: 数据保留(不丢失/保存时不被清掉)但隐藏
    # 不可用 — ammo里记为-1占位, 选弹栏/图标/数字键名单都按"在SHELL_DICT里"过滤。
    ammo = {}
    for n in (level.get("bay") or []):
        if n in SHELL_DICT:
            ammo[n] = ammo.get(n, 0) + 1
        else:
            ammo[n] = -1                    # 已删除弹种占位: 显示为0发且不可选
    # 弹药架(独立于装甲/BVVD): 装药量charge_g(kg)滚轮分段步进;
    # size=宽, size_h=高(长方形箱体; 旧档无size_h=正方形)
    racks = [Rack(rk["cx"] + RES_X, rk["cy"] + RES_Y,
                  rk.get("charge_g", 200.0), rk.get("size"), rk.get("size_h"))
             for rk in (level.get("racks") or [])]
    # 关卡初始与弹药架重叠的装甲板视为固定连接(同Plate.fixed_overlap口径)。
    # 只记录在弹药架一侧: plates_fall 每帧也会按当前几何重算双向关系
    # (plates_fall(plates, racks)), 保证板组与架组共享同一组关系。
    for rk in racks:
        for pl in plates:
            if pl.ar.get("snap"):
                continue
            if _rack_squares_overlap(rk, pl):
                rk.fixed_overlap.add(pl)
    # 钉子: 固定在关卡某点的锚点(坐标同关卡基准系, 生成时平移)。
    nails = [Nail(nl["x"] + RES_X, nl["y"] + RES_Y)
             for nl in (level.get("nails") or [])]
    return plates, pigs, ammo, racks, nails


_LOGIC_MOUSE = [900.0, 300.0]   # 鼠标的逻辑坐标(step引导/悬停用; main每帧更新)


def _play_effects_busy(g, banners=True):
    """胜负判定前必须等完的演出/结算: 待殉爆计时(含连锁)、爆炸扇形
    (含串联后股)、爆炸闪光、火花粒子、飘字; banners=True 时还包括
    屏幕中央提示("摧毁单位"等, 让"任务完成/失败"等它渐隐完再出)。
    成员组语音的触发不看banners(计算完就播, 不等提示消失)。"""
    if any(rk.alive and rk.cookoff_timer is not None
           for rk in g.get("racks", [])):
        return True
    return bool(g.get("jets") or g.get("booms") or g.get("parts")
                or g.get("floats") or (banners and g.get("banners")))


def _play_snapshot(g):
    """记录本帧物理开始前各物体的位置(胜负闸门判断净位移用)。"""
    snap = {}
    for pl in g.get("plates", []):
        if pl.alive and not pl.ar.get("snap"):
            snap[id(pl)] = (pl.cx, pl.cy)
    for rk in g.get("racks", []):
        if rk.alive:
            snap[id(rk)] = (rk.cx, rk.cy)
    for p in g.get("pigs", []):
        if p.alive:
            snap[id(p)] = (p.x, p.y)
    return snap


def _play_bodies_moving(g, snap, eps=0.1):
    """是否还有物体在坠落/滑动/被推挤: 用本帧净位移判定(不只看速度 —
    贴着斜板静止的BVVD速度字段可能非零但位置不动; 托在弹药架上的BVVD
    在physics里先下沉0.4再被_rack_fall托回, 净位移为0)。
    eps=0.1px: 静摩擦自锁的BVVD贴斜板有≤0.06px/帧的贴合漂移(不算动),
    真正滑动/坠落每帧≥0.36px(自由落体首帧0.4px)。"""
    for pl in g.get("plates", []):
        if not pl.alive or pl.ar.get("snap"):
            continue
        p0 = snap.get(id(pl))
        if p0 is not None and (abs(pl.cx - p0[0]) > eps or abs(pl.cy - p0[1]) > eps):
            return True
    for rk in g.get("racks", []):
        if not rk.alive:
            continue
        p0 = snap.get(id(rk))
        if p0 is not None and (abs(rk.cx - p0[0]) > eps or abs(rk.cy - p0[1]) > eps):
            return True
    for p in g.get("pigs", []):
        if not p.alive:
            continue
        p0 = snap.get(id(p))
        if p0 is not None and (abs(p.x - p0[0]) > eps or abs(p.y - p0[1]) > eps):
            return True
    return False


def handle_play(screen, g, font, small, mid, big, SPRITES, MINI, BIG_ICON,
                DETAIL_TOP, mini_rects, big_rect, reset_level, swap_shell,
                explode, hit_plate, add_float, get_levels, set_lv):
    """play模式的物理更新与全部绘制(事件处理在main主循环里)。"""
    sh = g["shell"]
    _snap0 = _play_snapshot(g)     # 本帧物理前位置: 胜负闸门判断净位移
    _alive0 = {id(p) for p in g["pigs"] if p.alive}   # 本帧开始前存活的BVVD
    sh.step()
    # 弹药箱待殉爆计时: 所有引爆来源统一先闪烁两次, 再产生真实爆炸。
    _update_rack_cookoffs(g, add_float)
    # 穿板冷却(用户口径: 穿出不判定): 弹的当前位置还接触该板体(线段点距板
    # 轴 ≤ 半厚+余量)就持续冷却; 完全离开板体矩形才解除 → 出板侧绝不重复判定
    if sh.cd_plate is not None:
        _cp = sh.cd_plate
        if not _cp.alive or \
           seg_seg_dist((sh.x, sh.y), (sh.x, sh.y), _cp.p1, _cp.p2) > _cp.w / 2 + 6:
            sh.cooldown, sh.cd_plate = 0, None

    # ---- 近炸引信(预留): 靠近任何物体PROX_R内自爆 ----
    if sh.state == "fly" and sh.d.get("prox") and sh.t > 6:
        near = sh.y + 8 >= GROUND or \
            any(seg_seg_dist((sh.px, sh.py), (sh.x, sh.y), pl.p1, pl.p2) < PROX_R + pl.w / 2
                for pl in g["plates"] if pl.alive) or \
            any(p.alive and math.dist((sh.x, sh.y), (p.x, p.y)) < PROX_R + p.r
                for p in g["pigs"])
        if near:
            boom_dir = math.atan2(sh.vy, sh.vx) if not sh.d["boom_world"] else 0.0
            explode(sh.x, sh.y, sh.d, boom_dir,
                    jet_n=max(0, int(sh.d.get("jet_n", 1))))
            sh.state = "done"

    # ---- 弹体碰撞 ----
    if sh.state == "fly":
        boom_here = getattr(sh, "pending_boom", None)
        if boom_here:
            boom_dir = math.atan2(sh.vy, sh.vx) if not sh.d["boom_world"] else 0.0
            explode(*boom_here, sh.d, boom_dir, jet_n=max(0, int(sh.d.get("jet_n", 1))))
            sh.state = "done"
    if sh.state == "fly":
        # 记录本帧是否已经与装甲发生接触。即使弹体成功穿板，也不在同一帧
        # 用穿板前的整段运动轨迹继续检测弹药架，避免出现隔着装甲直接命中
        # 后方弹药架的情况；穿板后的弹体会在下一帧从装甲后方继续运动并检测。
        plate_contacted = False
        for pl in g["plates"]:
            if not pl.alive:
                continue
            _before_x, _before_y = sh.x, sh.y
            _before_state = sh.state
            _before_cd = getattr(sh, "cd_plate", None)
            consumed = hit_plate(sh, pl, (sh.px, sh.py), (sh.x, sh.y))
            if consumed:
                plate_contacted = True
                break
            if sh.state != _before_state or sh.x != _before_x or sh.y != _before_y or \
               getattr(sh, "cd_plate", None) is not _before_cd:
                plate_contacted = True
        if sh.state == "fly" and not plate_contacted:
            # ---- 弹药架命中(独立于装甲/BVVD): 两个游戏性系数判定 ----
            # 本帧没有接触装甲时才允许直接检测弹药架; 穿板后下一帧可正常命中。
            # 动能穿深与弹药架当前抗穿深比较; 未殉爆则扣除弹药架抗穿深并更新黄/红颜色。
            # 爆炸射流剩余穿深>RACK_HE_TH(10)才殉爆; HE不足不扣值、不变色。
            for rk in g.get("racks", []):
                res = rk.hit(sh, (sh.px, sh.py), (sh.x, sh.y))
                if res is None:
                    continue
                if res == "cookoff":
                    sh.state = "done"
                    _rack_cookoff(g, rk, add_float)  # 直接命中也先闪烁两次再殉爆
                else:                          # blocked: 弹体被挡下消耗
                    sh.state = "done"
                    sparks_local(g, sh.x, sh.y, 6, (255, 170, 60))
                    add_float(tr("play.float_blocked"), sh.x, sh.y - 24, C_ORANGE)
                break
        if sh.state == "fly":
            for p in g["pigs"]:
                if not p.alive:
                    continue
                if seg_seg_dist((sh.px, sh.py), (sh.x, sh.y),
                                (p.x, p.y), (p.x, p.y)) < p.r:
                    # 法线: 从BVVD圆心指向弹道与碰撞圆的接触方向(用上一帧弹位)
                    nx, ny = sh.px - p.x, sh.py - p.y
                    nl = math.hypot(nx, ny) or 1
                    nx, ny = nx / nl, ny / nl
                    sp = math.hypot(sh.vx, sh.vy) or 1
                    # ---- BVVD跳弹判定(用户口径): 入射角(弹速)与接触点切线的
                    #      夹角 + 炮弹强制跳弹角, >90°不跳(直击), ≤90°跳弹弹飞。
                    #      切线方向=法线旋转90°, 夹角取锐角(0-90°) ----
                    tx, ty = -ny, nx                     # 接触点切线
                    cosa = abs(sh.vx * tx + sh.vy * ty) / sp
                    inc = math.degrees(math.acos(
                        max(0.0, min(1.0, cosa))))       # 入射与切线夹角0-90
                    rico_a = sh.d.get("rico")
                    rico_a = rico_a * RICO_K_PIG if rico_a is not None else None  # BVVD跳弹角系数(独立可调)
                    rico_ok = rico_a is not None and (inc + rico_a <= 90.0)
                    # HESH糊板即爆: 打BVVD同样瞬发起爆(与装甲侧同口径)
                    instant = (sh.fuz is not None and sh.fuz <= 1.0) \
                        or sh.d["typ"] == "HESH"
                    if rico_ok and not instant:
                        ricochet(sh, nx, ny)      # 贴着表面弹飞, 继续飞行
                        sh.x = p.x + nx * (p.r + 12)
                        sh.y = p.y + ny * (p.r + 12)
                        add_float(tr("play.float_ricochet"), p.x, p.y - 30, C_BLUE)
                        sparks_local(g, p.x, p.y, 5, (210, 225, 255))
                    else:
                        p.alive = False           # BVVD死, 不吞弹借过继续
                        play_fx(g.get("_aud", {"ok": False}), "bvvdboom")
                        # 瞬发引信: 碰到BVVD引爆伤害判定; 其余弹撞死BVVD继续飞
                        if instant:
                            sh.state = "done"
                            boom_dir = math.atan2(sh.vy, sh.vx) \
                                if not sh.d["boom_world"] else 0.0
                            if sh.d["boom_ang"] is not None and \
                               sh.d["boom_pen"] > 0:      # 爆炸穿深0=不发生爆炸
                                explode(sh.x, sh.y, sh.d, boom_dir,
                                        jet_n=max(0, int(sh.d.get("jet_n", 1))))
                        else:
                            g["booms"].append([p.x, p.y, 24, 0])
                            sh.vx, sh.vy = sh.vx * 0.75, sh.vy * 0.75
                            sh.worn += PIG_TISSUE_MM * (p.r / 18.0)  # 软组织消耗穿深
                            if sh.fuz is not None and sh.fuz > 1.0:
                                sh.fuz -= PIG_TISSUE_MM * (p.r / 18.0)
                            if math.hypot(sh.vx, sh.vy) < 0.6:
                                sh.state = "done"
                    break
        if sh.state == "fly" and sh.y > GROUND - 8:
            chem = (sh.d["fill"] or 0) > 0 or sh.d["boom_pen"] > 0   # 有化学能后效
            if sh.d["boom_ang"] is not None and sh.d["boom_pen"] > 0:
                # 破甲弹/装药弹砸地起爆(沿弹道方向的扇形)
                boom_dir = math.atan2(sh.vy, sh.vx) if not sh.d["boom_world"] else 0.0
                explode(sh.x, GROUND - 4, sh.d, boom_dir,
                        jet_n=max(0, int(sh.d.get("jet_n", 1))))
                sh.state = "done"
            elif not chem:        # 无装药无爆炸穿深(纯动能): 砸地弹跳
                sh.y = GROUND - 8
                sh.vy, sh.vx = -sh.vy * 0.45, sh.vx * 0.8
                sparks_local(g, sh.x, GROUND, 4, (120, 80, 40), 2.5)
            else:
                # 有装药但无扇形数据: 落地小爆炸动画(判定上无伤害范围)
                g["booms"].append([sh.x, GROUND - 6, 24, 0])
                sh.state = "done"
        if sh.state == "fly" and (sh.x < 6 or sh.x > W - 6 or sh.y < -60):
            # 无边界反弹: 出界(左/右/顶)直接结束本次
            if sh.d["boom_ang"] is not None and sh.d["boom_pen"] > 0:
                boom_dir = math.atan2(sh.vy, sh.vx) if not sh.d["boom_world"] else 0.0
                explode(sh.x, sh.y, sh.d, boom_dir,
                        jet_n=max(0, int(sh.d.get("jet_n", 1))))
            sh.state = "done"
        if sh.state == "fly" and (math.hypot(sh.vx, sh.vy) < 0.6
                                  or sh.x < -80 or sh.x > W + 80):
            sh.state = "done"

    # ---- 装甲板先更新: BVVD随后读取的是本帧最新的板位姿/速度 ----
    # racks 传入: 与板初始重叠的弹药架并入板组一起求解(同Plate.fixed_overlap口径)
    # nails 传入: 钉子落在组内任一板/架上 → 整组固定不动
    plates_fall(g["plates"], g.get("racks"), g.get("nails"))

    # ---- BVVD坠落物理(含互砸判定) ----
    for p in g["pigs"]:
        p.physics(g["plates"], g["floats"], g["pigs"])

    # ---- 吸附型装甲(爆反)跟随宿主: 宿主动随之动, 宿主亡随之消 ----
    era_follow(g["plates"], g["pigs"])

    # ---- 弹药架坠落(与装甲同款竖直刚体求解) + 碰撞殉爆 ----
    # 受碰撞速度超过CRUSH_SPD(与BVVD受击砸死同款速度) → 殉爆
    _rack_fall(g.get("racks", []), g, add_float, g.get("nails"))

    # 本帧有BVVD阵亡(任何形式: 爆炸/压死/砸死/互砸/弹药架压死):
    # 屏幕中央往上1/5处突然出现"摧毁单位"(白字红描边), 1.5秒后0.5秒渐隐
    _dead_now = sum(1 for p in g["pigs"] if id(p) in _alive0 and not p.alive)
    if _dead_now:
        add_banner(g, tr("play.unit_destroyed"), KILL_BANNER_HOLD, KILL_BANNER_FADE, red_outline=True)

    # 成员组语音(用户口径): 只要有BVVD阵亡, 过1秒后播放; 播放过程中再有阵亡
    # 不叠加新一轮; 播放完之后又有阵亡才再播(阵亡发生在1秒等待期内不重置计时)
    if g.get("_voice_left", 0) > 0:
        g["_voice_left"] -= 1
    if _dead_now and g.get("_voice_left", 0) <= 0 and g.get("_voice_timer") is None:
        g["_voice_timer"] = CREW_VOICE_DELAY
    if g.get("_voice_timer") is not None:
        g["_voice_timer"] -= 1
        if g["_voice_timer"] <= 0:
            g["_voice_timer"] = None
            if g.get("_voice_left", 0) <= 0:
                g["_voice_left"] = play_crew_voice(
                    g.get("_aud", {"ok": False}),
                    g.get("crew_lang", "")) or 0

    # 胜负与装填: 等弹体结束、爆炸/殉爆/飘字演完、坠落/滑动/推挤全部静止后再判胜负
    if not g["over"]:
        settled = (sh.state != "fly" and not _play_effects_busy(g)
                   and not _play_bodies_moving(g, _snap0))
        if not any(p.alive for p in g["pigs"]):
            if settled:
                g["over"] = "win"
        elif sh.state == "done":
            if any(v > 0 for v in g["ammo"].values()):
                swap_shell()
            elif settled:
                g["over"] = "lose"

    # ================= 绘制 =================
    screen.fill(SKY)
    pygame.draw.rect(screen, (120, 80, 40), (0, GROUND, W, H - GROUND))
    pygame.draw.line(screen, BLACK, (ANCHOR[0] - 12, GROUND), (ANCHOR[0], ANCHOR[1]), 5)
    pygame.draw.line(screen, BLACK, (ANCHOR[0] + 12, GROUND), (ANCHOR[0], ANCHOR[1]), 5)

    b = g["shell"]
    if b.state == "aim":
        vx, vy = (ANCHOR[0] - b.x) * POWER_BASE * b.d["spd"], \
                 (ANCHOR[1] - b.y) * POWER_BASE * b.d["spd"]
        tx, ty = b.x, b.y
        for _ in range(60):
            vy += GRAVITY * b.d["grav"]
            tx += vx
            ty += vy
            if ty > GROUND:
                break
            pygame.draw.circle(screen, WHITE, (round(tx), round(ty)), 3)
    if b.state in ("ready", "aim"):
        pygame.draw.line(screen, BLACK, (ANCHOR[0], ANCHOR[1]), (b.x, b.y), 3)
        b.draw(screen)

    mx_, my_ = _LOGIC_MOUSE
    # 弹药架绘制在最底层: 先画弹药架, 后画装甲与BVVD, 避免弹药架覆盖装甲。
    for rk in g.get("racks", []):
        rk.draw(screen)
    _hov_pl = None
    for pl in g["plates"]:
        # 悬停=鼠标在板体矩形内(只高亮一块, 用面板法向/长轴局部坐标判定)
        hx, hy = my_ - pl.cy, mx_ - pl.cx
        ca, sa = math.cos(math.radians(pl.ang)), math.sin(math.radians(pl.ang))
        lx = hx * sa + hy * ca
        ly = -hx * ca + hy * sa
        hov = pl.alive and abs(lx) <= pl.ln / 2 and abs(ly) <= pl.w / 2 + 4
        pl.draw(screen, small, hover=hov)
        if hov:
            _hov_pl = pl
    for p in g["pigs"]:
        p.draw(screen)
    # 钉子画在最上层(压在板/架上, 一眼可见); 只钉装甲板/弹药架, 对BVVD无效
    for nl in g.get("nails", []):
        nl.draw(screen)
    if sh.state == "fly":
        sh.draw(screen)
    # 厚度标注(最上层, 鼠标右侧): 材质名+最终等效穿深(只显计算结果, 无过程)
    if _hov_pl is not None:
        _hp = _hov_pl
        _lbl = f"{armor_name(_hp.arn)} {_hp.eff_ke():g}mm"
        _fitw = max(100, W - mx_ - 30)
        _lv = fit_surf(_lbl, font, 18, _fitw, C_HOVER)
        # 橙字白描边(描边层四周偏移1px, 不然看不清)
        for _dx, _dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            screen.blit(fit_surf(_lbl, font, 18, _fitw, (255, 255, 255)),
                        (mx_ + 16 + _dx, my_ - 10 + _dy))
        screen.blit(_lv, (mx_ + 16, my_ - 10))

    # 扇形爆炸可视化: 统一黄橙填充扇(全圆=整圆), 逐射线截断(被挡射线画到挡处)
    for jt in g["jets"][:]:
        jt[6] += 1
        t = jt[6]
        if t > JET_T:
            g["jets"].remove(jt)
            continue
        if t <= 0:                      # 串联后股: 等前股画完才开始(负起始帧)
            continue
        x0, y0, rad, span, jc, a0r = jt[0], jt[1], jt[2], jt[3], jt[4], jt[5]
        reaches = jt[7]                     # 各射线截断距离(与JET_RAYS同长)
        k = min(1.0, t / JET_GROW)          # 伸展进度
        rr = rad * (0.35 + 0.65 * k)
        a = int(170 * (1 - k))              # 透明度渐隐(加深配色后起始更实)
        sz = int(rr) * 2 + 8
        s2 = pygame.Surface((sz, sz), pygame.SRCALPHA)
        c2 = sz // 2
        # 36个小楔形拼合: 楔形i的角度区间与判定射线i的采样角一致,
        # 各自画到该射线的截断距离 → 被装甲挡住的扇区只画到挡处
        for i in range(JET_RAYS):
            seg_r = min(rr, reaches[i] * (0.35 + 0.65 * k))
            if seg_r < 1:
                continue
            aa0 = a0r + math.radians(span) * i / JET_RAYS
            aa1 = a0r + math.radians(span) * (i + 1) / JET_RAYS
            poly = [(c2, c2),
                    (c2 + math.cos(aa0) * seg_r, c2 + math.sin(aa0) * seg_r),
                    (c2 + math.cos(aa1) * seg_r, c2 + math.sin(aa1) * seg_r)]
            pygame.draw.polygon(s2, (*jc, a), poly)
        pygame.draw.circle(s2, (255, 240, 200, max(0, a - 30)),
                           (c2, c2), max(2, int(min(6, rr * 0.15))))
        screen.blit(s2, (x0 - c2, y0 - c2))

    # 爆炸
    for bm in g["booms"][:]:
        bm[3] += 1
        x, y, rmax, t = bm
        T = BOOM_T
        if t >= T:
            g["booms"].remove(bm)
            continue
        k = t / T
        r = int(rmax * (0.3 + 0.7 * k))
        a = int(200 * (1 - k))
        s2 = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
        pygame.draw.circle(s2, (255, 120, 30, a), (r, r), r)
        pygame.draw.circle(s2, (255, 220, 80, a), (r, r), max(1, int(r * 0.6)))
        screen.blit(s2, (x - r, y - r))

    # 火花粒子
    for pa in g["parts"][:]:
        pa[4] -= 1
        if pa[4] <= 0:
            g["parts"].remove(pa)
            continue
        pa[0] += pa[2]
        pa[1] += pa[3]
        pa[3] += 0.15
        rr = max(1, int(pa[7] * pa[4] / pa[5]))
        pygame.draw.circle(screen, pa[6], (round(pa[0]), round(pa[1])), rr)

    # 飘字
    for f in g["floats"][:]:
        f[3] -= 1
        if f[3] <= 0:
            g["floats"].remove(f)
            continue
        t2 = fit_surf(f[0], mid, 22, 320, f[4], True)
        screen.blit(t2, (f[1] - t2.get_width() // 2, f[2] - (60 - f[3])))

    # ---- HUD: 左上一行(用户口径: 关卡x · 剩余弹药 · 剩余BVVD, 不再写操作提示行) ----
    d = SHELLS and g["shell"].d
    _tot = sum(max(0, v) for v in g["ammo"].values())   # 已删除弹种(-1)不计入总数
    t1 = tr("play.hud").format(
        n=get_cur_level() + 1, ammo=_tot,
        bvvd=sum(p.alive for p in g["pigs"]))
    screen.blit(fit_surf(t1, mid, 22, W - 20, BLACK, True), (10, 8))

    # ---- 底部中央: 弹种选择栏(只列本关弹舱有的弹, 可视窗口滚动) ----
    # 名单=本关ammo里还有数据且>0发的弹(按SHELLS表序); 已删除弹种(-1占位)不显示
    _ls = [i for i, dd in enumerate(SHELLS) if g["ammo"].get(dd["name"], 0) > 0]
    _mrects, _lo = mini_rects()
    _vis = _ls[_lo:_lo + len(_mrects)]
    for (r_, gi) in zip(_mrects, _vis):
        sd = SHELLS[gi]
        cur = sd is d
        pygame.draw.rect(screen, YELLOW if cur else (240, 240, 240), r_, border_radius=6)
        pygame.draw.rect(screen, BLACK if cur else (150, 150, 150), r_, 2, border_radius=6)
        screen.blit(MINI[sd["name"]], MINI[sd["name"]].get_rect(center=r_.center))
        # 剩余弹数(用户口径: [n]白字放图标正上方)
        am = g["ammo"].get(sd["name"], 0)
        st = f"[{am}]"
        screen.blit(font.render(st, True, WHITE),
                    (r_.centerx - font.size(st)[0] // 2, r_.y - 20))

    # ---- 右上角: 当前弹种大图标(详细面板入口) ----
    br = big_rect()
    pygame.draw.rect(screen, YELLOW, br, 3, border_radius=8)
    ic = BIG_ICON[d["name"]]
    screen.blit(ic, ic.get_rect(center=br.center))
    nm = font.render(d["name"], True, BLACK)
    screen.blit(nm, nm.get_rect(center=(br.centerx, br.bottom + 12)))
    tp = small.render(d["typ"], True, (90, 90, 90))
    screen.blit(tp, tp.get_rect(center=(br.centerx, br.bottom + 30)))

    # ---- 详细参数面板(右上角弹出) ----
    if g.get("info_open"):
        panel = pygame.Rect(W - 480, 140, 466, 430)
        pygame.draw.rect(screen, PANEL, panel, border_radius=10)
        pygame.draw.rect(screen, BLACK, panel, 3, border_radius=10)
        px = panel.x + 20
        yy = panel.y + 14
        # 顶层: 说明叠加图(heat类=Heat=Heat tank, 其他带=图; 普通弹=本体)
        top_img = DETAIL_TOP[d["name"]]
        _img_rect = top_img.get_rect(midright=(panel.right - 30, panel.y + 70))
        screen.blit(top_img, _img_rect)
        # 与右侧说明图同高的行, 右边界让到图左侧; 其余行可用满面板宽度。
        _hdr_w = max(80, _img_rect.left - px - 8)
        _dw = lambda y: _hdr_w if y < _img_rect.bottom else 426
        screen.blit(fit_surf(d["name"], mid, 22, _dw(yy), BLACK, True), (px, yy))
        yy += 30
        screen.blit(fit_surf(tr("detail.type_speed").format(
            typ=d["typ"], v0=d["v0"]), font, 18, _dw(yy), BLACK), (px, yy))
        yy += 24
        if d["pen"] is not None:
            screen.blit(fit_surf(tr("detail.kinetic_pen").format(
                pen=d["pen"]), font, 18, _dw(yy), C_RED), (px, yy))
            yy += 24
        if d["jet_pen"] is not None:
            screen.blit(fit_surf(tr("detail.explosive_pen").format(
                jet=d["jet_pen"]), font, 18, _dw(yy), C_RED), (px, yy))
            yy += 24
        _fill_txt = (tr("detail.filler").format(fill=d["fill"]) if d["fill"]
                     else tr("detail.filler_none"))
        screen.blit(fit_surf(_fill_txt, font, 18, _dw(yy), BLACK), (px, yy))
        yy += 24
        if d["mass"]:
            screen.blit(fit_surf(tr("detail.mass").format(
                mass=d["mass"]), font, 18, _dw(yy), BLACK), (px, yy))
            yy += 24
        ra = d.get("rico")
        _rico_txt = (tr("detail.ricochet_angle").format(ra=ra) if ra is not None
                     else tr("detail.ricochet_none"))
        screen.blit(fit_surf(_rico_txt, font, 18, _dw(yy), C_BLUE), (px, yy))
        yy += 24
        screen.blit(fit_surf(tr("detail.normalization").format(
            norm=d["normalize"]), font, 18, _dw(yy), (150, 60, 180)), (px, yy))
        yy += 24
        fm = d.get("fuze_mm")
        if fm is not None:
            txt = (tr("detail.fuze_sensitivity").format(fm=fm) if fm > 0
                   else tr("detail.fuze_instant"))
            screen.blit(fit_surf(txt, font, 18, _dw(yy), (150, 60, 180)), (px, yy))
            yy += 24
        if d["blast"]:
            ba = d.get("boom_ang")
            bt = tr("detail.blast_radius").format(r=d["blast"] / PX_PER_M)
            if ba is not None:
                bt += tr("detail.blast_arc").format(a=ba[0], b=ba[1]) \
                    + ("*" if d.get("boom_world") else "")
            screen.blit(fit_surf(bt, font, 18, _dw(yy), (200, 120, 20)), (px, yy))
            yy += 24
        yy += 4
        _trait_txt = tr("detail.trait_label") + shell_trait(d)
        screen.blit(fit_surf(_trait_txt, mid, 22, _dw(yy), (0, 110, 60), True), (px, yy))
        yy += 30
        for ln in shell_intro(d):
            screen.blit(fit_surf(ln, font, 18, _dw(yy), BLACK), (px, yy))
            yy += 22
        screen.blit(fit_surf(tr("detail.close_hint"), small, 14, 426, (150, 150, 150)),
                    (px, panel.bottom - 26))

    # 屏幕中央提示("摧毁单位"等): 突然出现→停留→渐隐
    _draw_banners(screen, g)

    # 胜负: 屏幕中心往上1/3处(上下三分, 距顶1分), 白字不加粗无描边;
    # 失败时换行用约1/2字号再写一行; 下部三个按钮(退出/重试本关/下一关)
    if g["over"]:
        msg = tr("play.mission_complete") if g["over"] == "win" else tr("play.mission_failed")
        t3 = fit_surf(msg, banner_font(), BANNER_FONT_SIZE, 860, WHITE)
        _tb = t3.get_rect(center=(W // 2, H // 3))
        screen.blit(t3, _tb)
        if g["over"] == "lose":
            _sub_size = BANNER_FONT_SIZE // 2
            t3b = fit_surf(tr("play.lose_subtitle"),
                           banner_font(_sub_size), _sub_size, 860, WHITE)
            screen.blit(t3b, t3b.get_rect(midtop=(W // 2, _tb.bottom + 8)))
        draw_end_btns(screen, g["over"], mid)

    # ---- 右下角BGM开关(音符, 常驻; 开关状态存g["bgm_on"]) ----
    draw_bgm_btn(screen, g.get("bgm_on", True))


def sparks_local(g, x, y, n, color, sp=3.0):
    for _ in range(n):
        a = random.uniform(0, 2 * math.pi)
        v = random.uniform(0.5, sp)
        g["parts"].append([x, y, math.cos(a) * v, math.sin(a) * v - 1,
                           random.randint(14, 30), 30, color,
                           random.randint(2, 3)])


# ---- 战斗结算函数(模块级, 带g; main内留闭包包装, 回归测试可直接调用) ----
def boom_angle_dir(d, base_ang):
    """爆炸扇形的起始朝向(弧度): d["boom_world"]=True时水平向右(不随装甲),
    否则=装甲法线方向(弹来的一侧)。扇形从base朝向顺时针展开到(a0..a1)。"""
    if d.get("boom_world"):
        return 0.0                      # 坐标系=水平向右
    return base_ang


def in_fan(dx, dy, a0, a1):
    """向量(dx,dy)角度是否落在扇形[a0,a1](顺时针, 弧度)内。
    扇形以a0为始边顺时针转到a1(屏幕坐标y向下, 顺时针=角度增加方向)。"""
    ang = math.atan2(dy, dx)            # (-π, π]
    # 归一化到 [0, 2π): 顺时针从a0转到a1
    span = (a1 - a0) % (2 * math.pi)
    off = (ang - a0) % (2 * math.pi)
    return off <= span


def _blast_can_reach_rack(g, x, y, qx, qy, max_range, d, base_dir):
    """判断一次爆炸能否沿爆炸点→弹药架最近点的直线路径到达目标。
    装甲判定与 fan_damage_g 的射流判定保持同一套规则:
    普通装甲比较 boom_pen 与 eff_he(), 穿透后 rem=(rem-eff)/2;
    爆反被爆炸射线碰到即截断。只检查爆心到目标之间的装甲。
    """
    dx, dy = qx - x, qy - y
    dist = math.hypot(dx, dy)
    if dist <= 1e-6:
        return True
    if dist > max_range:
        return False

    # 目标方向必须落在本次爆炸扇形内(全圆榴弹自然全部通过)。
    a0d, a1d = d["boom_ang"]
    span = a1d - a0d
    if span < 359.9:
        rel = (math.degrees(math.atan2(dy, dx) - base_dir) - a0d) % 360.0
        if rel > span + 1e-6:
            return False

    rdx, rdy = dx / dist, dy / dist
    hits = []
    for pl in g["plates"]:
        if not pl.alive:
            continue
        tt = ray_seg_len(x, y, rdx, rdy, dist, pl.p1, pl.p2)
        if tt is not None:
            hits.append((tt, pl))
    hits.sort(key=lambda item: item[0])

    rem = d.get("boom_pen") or 0.0
    for _tt, pl in hits:
        # 爆反沿用爆炸射线规则: 命中即启动并截断该方向。
        if pl.arn == "爆反":
            return False
        eff = pl.eff_he()
        if rem > eff:
            rem = (rem - eff) / 2.0
        else:
            return False

    # 关键: 不仅要穿过中间装甲, 到达弹药架时的剩余爆炸射流穿深
    # 还必须严格大于弹药架殉爆阈值(10mm); 否则不能引燃弹药架。
    return rem > RACK_HE_TH


def fan_damage_g(g, add_float, x, y, d, base_dir, jet_n=1):
    """统一爆炸判定(用户口径): 爆炸穿深×爆炸角度两个变量控制一切爆炸 —
    榴弹=0-360全圆, 射流=小角度扇, 全圆也只是36个小扇拼满, 显示与计算完全一致。
    流程=先统一计算、后统一生效: 每个小扇(射线)带着全额爆炸穿深、对着
    本轮开始时的完整装甲构型独立判定, 互不消耗 — 同一块装甲参与所有小扇
    的计算, 不会因某个小扇先接触到而让别的小扇跳过它; 全部算完再一次性
    删板/杀BVVD/画扇形。
      - 普通装甲: 爆炸穿深 > 板爆炸等效厚度才被穿透, 穿深扣板厚再减半;
        爆反: 任何爆炸射线碰到即触发, 每股扣一次使用次数并截断该射线;
      - 射线走廊内的BVVD直接死。
    base_dir=扇形0°朝向(弧度, 屏幕坐标); boom_ang=(负界,正界)顺时针展开。
    jet_n=爆炸次数(引信触发后循环判定几遍): 0=不爆, 1=一次, 2=串联(前股
    完全判完、板真删了再算后股), 3=三连…股间顺序生效(后股跟着前股开洞)。"""
    # 有装药的爆炸即使 boom_pen=0，也要能触发爆反；只是不能穿透普通装甲。
    # 纯动能且没有爆炸扇形/装药时仍不走这里。
    has_explosive_event = (d.get("fill") or 0) > 0 or (d.get("boom_pen") or 0) > 0
    if d["boom_ang"] is None or jet_n <= 0 or not has_explosive_event:
        return
    r = d["blast"]
    if r <= 0:
        r = BLAST_MIN_M * PX_PER_M      # 无装药破甲: 保底喷BLAST_MIN_M一圈

    # 弹药箱连锁殉爆:
    # 不再只按爆炸半径判定。必须存在一条从爆心到弹药架的有效爆炸路径，
    # 中间装甲按与下方射流完全相同的 boom_pen / eff_he 穿深规则逐层计算；
    # 穿不过的装甲或爆反会挡住后方弹药架。待殉爆标志防止重复排队。
    for rack in g.get("racks", []):
        if not rack.alive:
            continue
        qx, qy = rack.closest(x, y)
        if _blast_can_reach_rack(g, x, y, qx, qy, r, d, base_dir):
            _rack_cookoff(g, rack, add_float)

    a0d, a1d = d["boom_ang"]
    a0 = base_dir + math.radians(a0d)   # 始边
    full = (a1d - a0d) >= 359.9         # 0-360全圆
    pen0 = d["boom_pen"]
    plates = g["plates"]
    pigs = g["pigs"]
    dead_pigs = []                      # 全程被杀的BVVD(跨股累计)
    for _jn in range(max(0, jet_n)):    # 爆炸次数: 0=不爆; 股间顺序(前股完全判完再算后股)
        reaches = [0.0] * JET_RAYS      # 每条射线画到的距离(每股独立一张扇形动画)
        round_plates = {}               # 普通装甲: plate -> 射流前沿到达比例
        round_eras = {}                 # 爆反: 本股触发一次, 同一股多条射线不重复扣次数
        for i in range(JET_RAYS):
            fr = a0d + (a1d - a0d) * (i + 0.5) / JET_RAYS   # 扇心均匀采样
            aa = base_dir + math.radians(fr)
            rdx, rdy = math.cos(aa), math.sin(aa)
            hits = []
            for pl in plates:
                if pl.alive:
                    tt = ray_seg_len(x, y, rdx, rdy, r, pl.p1, pl.p2)
                    if tt is not None:
                        hits.append((tt, pl))
            hits.sort(key=lambda hp: hp[0])
            rem = pen0                  # 每条小扇都带全额穿深, 互不消耗
            reach = r                   # 射线可达终点(被未穿透的板截断)
            passed = []                 # 本条射线成功穿过的普通装甲及其交点
            era_hit = None               # 爆反被任何爆炸射线碰到即触发, 并截断本射线
            for tt, pl in hits:
                if pl.arn == "爆反":
                    # 爆反与普通装甲不同: 不要求爆炸穿深先大于等效厚度。
                    # 只要爆炸/射流碰到就启动, 本股内多条射线只算一次使用次数。
                    era_hit = (tt, pl)
                    reach = tt
                    break
                eff = pl.eff_he()       # 爆炸逐层用爆炸穿深等效(=动能等效×he_pen)
                if rem > eff:           # 爆炸穿深>板爆炸等效厚度(不考虑角度等效)
                    passed.append((tt, pl))
                    rem = (rem - eff) / 2.0   # 扣板厚再减半
                else:
                    reach = tt          # 穿不透: 射线截断在此板
                    break
            reaches[i] = reach
            # 按本射线实际可见长度计算命中位置比例。扇形动画用同一比例扩展，
            # 因此哪块板先被前沿碰到，哪块板就先消失。
            ray_limit = max(1e-6, min(r, reach))
            for tt, pl in passed:
                arrival = min(1.0, tt / ray_limit)
                round_plates[pl] = min(round_plates.get(pl, 1.0), arrival)
            if era_hit is not None:
                tt, pl = era_hit
                arrival = min(1.0, tt / ray_limit)
                round_eras[pl] = min(round_eras.get(pl, 1.0), arrival)
            # 有爆炸穿深时才杀伤BVVD；boom_pen=0 的纯爆压仍可启动爆反，
            # 但不能因为这次检测而越过普通装甲直接杀伤目标。
            if pen0 > 0:
                ex, ey = x + rdx * reach, y + rdy * reach
                for p in pigs:
                    if p.alive and p not in dead_pigs and \
                       seg_dist(p.x, p.y, x, y, ex, ey) < JET_KILL:
                        dead_pigs.append(p)
        # ---- 本股收尾: 统一生效+渲染本轮扇形, 再进下一股 ----
        jet_anim = [x, y, r, a1d - a0d, FAN_COL, a0,
                    -JET_SEQ_GAP * _jn, reaches]
        for pl, arrival in round_plates.items():
            # 判定/物理仍在本帧立即生效, 保证串联下一股能利用前股打出的通道；
            # 视觉上则绑定本股动画，等扇形前沿真正到达该板时才隐藏它。
            pl.alive = False
            pl.ghost = 0
            pl.visual_events.append((jet_anim, arrival))
        for pl, arrival in round_eras.items():
            # 爆反被本股爆炸碰到就扣一次使用次数；hits>0 时仍保留并继续挡后续股。
            pl.consume_hit()
            if not pl.alive:
                pl.ghost = 0
                pl.visual_events.append((jet_anim, arrival))
        # 全圆(榴弹类)补充: 圆内BVVD无死角杀伤(36条射线采样有间隙);
        # 隔板保护: 爆心→BVVD连线被"本股没炸掉的存活板"挡住则炸不到
        if full and pen0 > 0:
            for p in pigs:
                if p.alive and p not in dead_pigs and \
                   math.dist((x, y), (p.x, p.y)) < r and \
                   not any((pl in round_eras) or
                           (pl.alive and pl not in round_plates and
                            seg_seg_dist((x, y), (p.x, p.y),
                                         pl.p1, pl.p2) < pl.w / 2)
                           for pl in plates):
                    dead_pigs.append(p)
        # 本股未穿提示: 全部射线被截断且一块板都没炸掉 → 扇形整体未穿
        if pen0 > 0 and not round_plates and min(reaches) < r - 1.0:
            add_float(tr("play.float_no_pen"), x, y - 24, C_RED)
        # 扇形可视化(每股一张): 第n股起始帧=-JET_SEQ_GAP×n, 帧差单独可调 —
        # 调小=两股重叠更连贯, ≥JET_T=前股画完后股才出现: 统一黄橙填充
        # 扇(全圆=36小扇拼满的整圆), 逐射线画到截断处; 不再另画圆形爆炸动画 —
        # 显示的就是判定用的扇形本身
        g["jets"].append(jet_anim)
    # 跨股累计的BVVD战果统一生效
    for p in dead_pigs:
        p.alive = False


def explode_g(g, add_float, x, y, d, base_dir=0.0, jet_n=1):
    """爆炸入口(全模型统一): 传弹种dict d, 按其boom_ang扇形判定。
    base_dir=扇形0°朝向(弧度): 装甲法线系=接触点法线; *系=0(水平向右)。"""
    fan_damage_g(g, add_float, x, y, d, base_dir, jet_n)


def plate_seg(p):
    """关卡板dict或Plate → 长轴线段端点。"""
    a = math.radians(p.get("ang", 0) if isinstance(p, dict) else p.ang)
    cx = p["cx"] if isinstance(p, dict) else p.cx
    cy = p["cy"] if isinstance(p, dict) else p.cy
    ln = p["ln"] if isinstance(p, dict) else p.ln
    dx, dy = math.cos(a) * ln / 2, math.sin(a) * ln / 2
    return (cx - dx, cy - dy), (cx + dx, cy + dy)


def _plate_rect_closest(pl, px, py):
    """点到旋转装甲真实矩形的最近点(局部坐标夹取)。
    若点已落在矩形内部, 返回距离最近的边界点, 便于识别头部受压方向。
    """
    a = math.radians(pl.ang)
    ca, sa = math.cos(a), math.sin(a)
    dx, dy = px - pl.cx, py - pl.cy
    u = dx * ca + dy * sa
    v = -dx * sa + dy * ca
    hu, hv = pl.ln / 2.0, pl.w / 2.0

    cu = max(-hu, min(hu, u))
    cv = max(-hv, min(hv, v))
    if -hu <= u <= hu and -hv <= v <= hv:
        # 点在矩形内: 选最近的一条边, 避免最近点退化为点自身。
        du, dv = hu - abs(u), hv - abs(v)
        if du <= dv:
            cu = hu if u >= 0 else -hu
        else:
            cv = hv if v >= 0 else -hv
    return (pl.cx + cu * ca - cv * sa,
            pl.cy + cu * sa + cv * ca)


def _plate_corners(pl, dy=0.0):
    """返回Plate真实旋转矩形四角; dy仅用于碰撞预测, 不修改对象。
    弹药架长方形(无ang/ln/w)也走此函数: 视为0°旋转矩形, 长=size(宽) 宽=size_h(高)。"""
    a = math.radians(getattr(pl, "ang", 0.0))
    ca, sa = math.cos(a), math.sin(a)
    ln = getattr(pl, "ln", None)
    if ln is None:
        ln = pl.size          # Rack: 长方形宽
    w = getattr(pl, "w", None)
    if w is None:
        w = pl.size_h         # Rack: 长方形高
    hx, hy = ca * ln / 2, sa * ln / 2
    nx, ny = -sa * w / 2, ca * w / 2
    cx, cy = pl.cx, pl.cy + dy
    return ((cx - hx + nx, cy - hy + ny),
            (cx + hx + nx, cy + hy + ny),
            (cx + hx - nx, cy + hy - ny),
            (cx - hx - nx, cy - hy - ny))


def _plates_overlap(a, b, a_dy=0.0):
    """SAT旋转矩形相交测试。只在实际矩形重叠时返回True, 接触边界不算穿透。"""
    pa, pb = _plate_corners(a, a_dy), _plate_corners(b)
    for poly in (pa, pb):
        for i in (0, 1):
            x1, y1 = poly[i]
            x2, y2 = poly[i + 1]
            ax, ay = -(y2 - y1), (x2 - x1)
            length = math.hypot(ax, ay)
            if length <= 1e-9:
                continue
            ax, ay = ax / length, ay / length
            a_proj = [x * ax + y * ay for x, y in pa]
            b_proj = [x * ax + y * ay for x, y in pb]
            # 带极小容差, 避免浮点误差把刚好接触误判为持续穿透。
            if max(a_proj) <= min(b_proj) + 1e-7 or \
               max(b_proj) <= min(a_proj) + 1e-7:
                return False
    return True


def _plate_vertical_contact(a, b, vertical_threshold=0.70):
    """SAT最小穿透轴筛选竖直接触，避免中空外壳侧壁触发竖直顶升。

    返回 (penetration, normal_y)，法线从b指向a。当前求解器只允许Y向
    平移，因此最小穿透轴偏水平时不做竖直位置修正或冲量。
    """
    pa, pb = _plate_corners(a), _plate_corners(b)
    min_overlap = float("inf")
    min_axis = None
    for poly in (pa, pb):
        for i in range(4):
            x1, y1 = poly[i]
            x2, y2 = poly[(i + 1) % 4]
            ax, ay = -(y2 - y1), (x2 - x1)
            length = math.hypot(ax, ay)
            if length <= 1e-9:
                continue
            ax, ay = ax / length, ay / length
            aproj = [x * ax + y * ay for x, y in pa]
            bproj = [x * ax + y * ay for x, y in pb]
            overlap = min(max(aproj), max(bproj)) - max(min(aproj), min(bproj))
            if overlap <= 1e-7:
                return 0.0, 0.0
            if overlap < min_overlap:
                min_overlap, min_axis = overlap, (ax, ay)
    if min_axis is None:
        return 0.0, 0.0
    ax, ay = min_axis
    if (a.cx - b.cx) * ax + (a.cy - b.cy) * ay < 0:
        ax, ay = -ax, -ay
    if abs(ay) < vertical_threshold:
        return 0.0, 0.0
    return min_overlap, ay


def _plate_shift_up_to_separate(pl, other):
    """计算pl向上平移多少才能与other刚好分离(二分法, 不使用任意8px阈值)。"""
    if not _plates_overlap(pl, other):
        return 0.0
    hi = 1.0
    limit = max(64.0, pl.ln + other.ln + pl.w + other.w)
    while hi < limit and _plates_overlap(pl, other, -hi):
        hi *= 2.0
    if _plates_overlap(pl, other, -hi):
        return 0.0                    # 极端几何情况下宁可不作错误的大幅位移
    lo = 0.0
    for _ in range(24):
        mid = (lo + hi) / 2.0
        if _plates_overlap(pl, other, -mid):
            lo = mid
        else:
            hi = mid
    return hi


def _sync_plate_segment(pl):
    """按当前中心/角度重算中心线端点。"""
    a = math.radians(pl.ang)
    dx, dy = math.cos(a) * pl.ln / 2, math.sin(a) * pl.ln / 2
    pl.p1 = (pl.cx - dx, pl.cy - dy)
    pl.p2 = (pl.cx + dx, pl.cy + dy)


def _plate_overlap_groups(live):
    """按关卡载入时记录的 fixed_overlap 关系, 求存活装甲的刚性连接组。
    某块板被摧毁后, 它不再连接两侧, 剩余板自动按仍存在的连接关系分组。
    弹药架(Rack)也可作为组成员(关卡初始与板重叠的架, 同组一起坠落)。
    """
    unseen = set(live)
    groups = []
    while unseen:
        root = unseen.pop()
        group = [root]
        stack = [root]
        while stack:
            cur = stack.pop()
            for other in getattr(cur, "fixed_overlap", ()):
                if other in unseen and getattr(other, "alive", False) \
                        and not (getattr(other, "ar", None) or {}).get("snap"):
                    unseen.remove(other)
                    group.append(other)
                    stack.append(other)
        groups.append(group)
    return groups


def _move_plate_group(group, dy):
    """刚性组只作竖直平移, 组内相对位置与初始重叠关系保持不变。"""
    if abs(dy) < 1e-12:
        return
    for pl in group:
        pl.cy += dy
        _sync_plate_segment(pl)


def _group_bottom(group):
    return max(pt[1] for pl in group for pt in _plate_corners(pl))


def _group_center_y(group):
    return sum(pl.cy for pl in group) / len(group)


def _group_vertical_bounds(group):
    """刚性装甲组在世界坐标中的上下边界。"""
    corners = [pt for pl in group for pt in _plate_corners(pl)]
    return min(pt[1] for pt in corners), max(pt[1] for pt in corners)


def _member_area(m):
    """组成员的"面积权重": 装甲板=ln×w(同材质密度相同, 质量随面积变化);
    弹药架=自身质量(装药kg×10, 与 _group_mass 同口径)。"""
    if isinstance(m, Rack):
        return m.mass
    return max(1.0, m.ln * m.w)


def _group_mass(group):
    """以装甲矩形面积近似质量; 同材质密度相同, 质量随体积(面积)变化。
    弹药架用自身质量(装药kg×10), 不用面积。"""
    return max(1.0, sum(_member_area(m) for m in group))


def _translate_group_y(group, dy):
    """竖直平移刚体组成员: 装甲板同步中心线端点; 弹药架方形无端点。"""
    if abs(dy) < 1e-10:
        return
    for m in group:
        m.cy += dy
        if isinstance(m, Plate):
            _sync_plate_segment(m)


def _member_x_bounds(obj):
    """返回物体当前几何的水平AABB; 供碰撞宽阶段筛掉不可能接触的远处对象。"""
    if isinstance(obj, Rack):
        half = obj.size / 2.0
        return obj.cx - half, obj.cx + half
    corners = _plate_corners(obj)
    xs = [pt[0] for pt in corners]
    return min(xs), max(xs)


def _broadphase_group_pairs(records, members_key):
    """按组水平AABB扫描, 只返回可能发生接触的组对。

    物理求解器只沿Y轴修正位置, 因此组的水平范围在本帧内不变;
    用一次排序+区间扫描替代每轮全量N²组对检测。
    """
    intervals = []
    for i, rec in enumerate(records):
        members = rec[members_key]
        if not members:
            continue
        bounds = [_member_x_bounds(m) for m in members]
        intervals.append((min(b[0] for b in bounds),
                          max(b[1] for b in bounds), i))
    intervals.sort(key=lambda item: item[0])
    pairs = []
    for pos, (left, right, i) in enumerate(intervals):
        next_pos = pos + 1
        while next_pos < len(intervals):
            other_left, other_right, j = intervals[next_pos]
            if other_left > right:
                break
            if other_right >= left:
                pairs.append((min(i, j), max(i, j)))
            next_pos += 1
    return pairs


def _nail_hits_plate(nl, pl):
    """钉子是否落在装甲板矩形内(板局部坐标判定, 含半厚)。"""
    a = math.radians(pl.ang)
    ca, sa = math.cos(a), math.sin(a)
    dx, dy = nl.x - pl.cx, nl.y - pl.cy
    lx = dx * ca + dy * sa
    ly = -dx * sa + dy * ca
    return abs(lx) <= pl.ln / 2.0 and abs(ly) <= pl.w / 2.0


def _nail_hits_rack(nl, rk):
    """钉子是否落在弹药架长方形内。"""
    return (abs(nl.x - rk.cx) <= rk.size / 2.0
            and abs(nl.y - rk.cy) <= rk.size_h / 2.0)


def _nail_hits_member(nl, m):
    if isinstance(m, Rack):
        return _nail_hits_rack(nl, m)
    return _nail_hits_plate(nl, m)


def _group_is_nailed(group, nails):
    """组内任一成员被任一钉子钉住 → 整组固定(不坠落/不被推)。
    钉子只对装甲板/弹药架起作用, 不参与BVVD的碰撞与支撑。"""
    if not nails:
        return False
    for m in group:
        for nl in nails:
            if _nail_hits_member(nl, m):
                return True
    return False


def plates_fall(plates, racks=None, nails=None):
    """二维场景的竖直刚体约束求解器(保留装甲角度, 暂不模拟转动自由度)。

    - 关卡初始重叠关系是固定连接; 存活成员组成刚性组, 组内相对位姿不变。
    - 每个连接组独立受重力, 质量按装甲矩形面积估算。
    - 组与组之间按真实旋转矩形SAT检测接触, 以质量加权方式分摊穿透修正。
    - 地面作为静态约束; 多轮迭代求解堆叠接触, 不再把上方整组任意向上抬升。
    - 仅允许装甲组沿Y轴平移, 因此不引入未经验证的角速度/转动惯量行为。
    - racks=关卡弹药架列表(可选): 与板初始重叠的架并入板组一起求解
      (同Plate.fixed_overlap口径), 否则架由 _rack_fall 独立求解。
    - nails=钉子列表(可选): 钉子落在组内任一板/架上 → 整组固定不动
      (作为静态支撑体, 可被别的板/架压住/托住)。
    """
    live = [pl for pl in plates if pl.alive and not pl.ar.get("snap")]
    if racks:
        # 与板重叠的弹药架并入板的 fixed_overlap(双向), 让板组带上架。
        # 装甲按水平AABB排序, 先筛掉横向不可能相交的板, 再做SAT精检。
        plate_intervals = []
        for pl in live:
            pl_left, pl_right = _member_x_bounds(pl)
            plate_intervals.append((pl_left, pl_right, pl))
        plate_intervals.sort(key=lambda item: item[0])
        for rk in racks:
            if not rk.alive:
                continue
            rk_left, rk_right = rk.cx - rk.size / 2.0, rk.cx + rk.size / 2.0
            for pl_left, pl_right, pl in plate_intervals:
                if pl_left > rk_right:
                    break
                if pl_right < rk_left:
                    continue
                if _rack_squares_overlap(rk, pl):
                    rk.fixed_overlap.add(pl)
                    pl.fixed_overlap.add(rk)
        live = live + [rk for rk in racks if rk.alive]
    for pl in plates:
        pl.frame_dy = 0.0
        pl.frame_ay = 0.0
    if not live:
        return

    old_vy = {id(pl): getattr(pl, "vy", 0.0) for pl in live}
    old_cy = {id(pl): pl.cy for pl in live}
    groups = _plate_overlap_groups(live)
    records = []

    # 连接组作为单一刚体积分。统一组内速度，消除历史帧遗留的组内速度差。
    for group in groups:
        mass = _group_mass(group)
        if _group_is_nailed(group, nails):
            # 钉子固定: 整组静止(不积分重力/不被推), 作为静态支撑体参与接触。
            for pl in group:
                pl.vy = 0.0
            top, bottom = _group_vertical_bounds(group)
            records.append({"plates": group, "mass": mass, "vy": 0.0,
                            "top": top, "bottom": bottom, "grounded": False,
                            "nailed": True})
            continue
        vy0 = sum(getattr(pl, "vy", 0.0) * _member_area(pl)
                  for pl in group) / mass
        vy = max(-12.0, min(12.0, vy0 + PIG_G))
        _translate_group_y(group, vy)
        for pl in group:
            pl.vy = vy
        top, bottom = _group_vertical_bounds(group)
        records.append({"plates": group, "mass": mass, "vy": vy,
                        "top": top, "bottom": bottom, "grounded": False,
                        "nailed": False})

    # 迭代接触约束。每次修正只分摊给发生接触的两个刚体，
    # 不会像旧算法那样把某个上方结构整体按最大穿透量抬走。
    candidate_pairs = _broadphase_group_pairs(records, "plates")
    for _iteration in range(10):
        # 地面约束先处理, 地面接触组视为静态支撑体。
        for rec in records:
            if rec["nailed"]:
                continue
            group = rec["plates"]
            top, bottom = _group_vertical_bounds(group)
            if bottom > GROUND:
                _translate_group_y(group, GROUND - bottom)
                rec["vy"] = min(0.0, rec["vy"])
                rec["grounded"] = True
            elif abs(bottom - GROUND) < 0.05 and rec["vy"] >= 0:
                rec["vy"] = 0.0
                rec["grounded"] = True
            rec["top"], rec["bottom"] = _group_vertical_bounds(group)

        # 组间接触按SAT接触法线筛选：只处理当前Y向自由度可解决的接触。
        for i, j in candidate_pairs:
                a, b = records[i], records[j]
                ga, gb = a["plates"], b["plates"]
                contacts = []
                for pa in ga:
                    for pb in gb:
                        penetration, normal_y = _member_vertical_contact(pa, pb)
                        if penetration > 1e-5:
                            contacts.append((penetration, normal_y))
                if not contacts:
                    continue

                # normal从b指向a；屏幕坐标Y轴向下，normal_y>0表示a在下方。
                penetration, normal_y = max(contacts, key=lambda item: item[0])
                lower, upper = (a, b) if normal_y > 0.0 else (b, a)
                lower_inv = 0.0 if (lower["grounded"] or lower["nailed"]) \
                    else 1.0 / lower["mass"]
                upper_inv = 0.0 if (upper["grounded"] or upper["nailed"]) \
                    else 1.0 / upper["mass"]
                inv_sum = lower_inv + upper_inv
                if inv_sum <= 0.0:
                    continue

                # 下方刚体向下、上方刚体向上; 根据逆质量分配位置修正。
                correction = penetration + 0.015
                _translate_group_y(lower["plates"], correction * lower_inv / inv_sum)
                _translate_group_y(upper["plates"], -correction * upper_inv / inv_sum)

                # 非弹性法向冲量: 接触后消除相互靠近的竖直相对速度。
                rel = lower["vy"] - upper["vy"]
                if rel < 0.0:
                    impulse = -rel / inv_sum
                    lower["vy"] += impulse * lower_inv
                    upper["vy"] -= impulse * upper_inv
                lower["top"], lower["bottom"] = _group_vertical_bounds(lower["plates"])
                upper["top"], upper["bottom"] = _group_vertical_bounds(upper["plates"])

    # 最终地面钳制与状态回写; 组内所有成员共享刚体速度。
    for rec in records:
        group = rec["plates"]
        if rec["nailed"]:
            for pl in group:
                pl.vy = 0.0
                pl.frame_dy = pl.cy - old_cy[id(pl)]
                pl.frame_ay = pl.vy - old_vy[id(pl)]
            continue
        top, bottom = _group_vertical_bounds(group)
        if bottom > GROUND:
            _translate_group_y(group, GROUND - bottom)
            rec["vy"] = min(0.0, rec["vy"])
            rec["grounded"] = True
        if rec["grounded"] and rec["vy"] > 0.0:
            rec["vy"] = 0.0
        for pl in group:
            pl.vy = rec["vy"]
            pl.frame_dy = pl.cy - old_cy[id(pl)]
            pl.frame_ay = pl.vy - old_vy[id(pl)]


def era_follow(plates, pigs):
    """吸附型装甲(爆反)跟随宿主: 宿主(钢板/BVVD)移动/坠落时随之动,
    宿主死亡(被毁)时爆反一起消失(用户口径: 东西炸了就一起消失)。
    偏移记录相对宿主中心的(dx,dy[,dang]), 每帧重算自身位姿。"""
    for pl in plates:
        if not pl.alive or not pl.ar.get("snap") or pl.host is None:
            continue
        h = pl.host
        if not h.alive:
            pl.alive = False              # 宿主炸了/没了 → 爆反一起消失
            continue
        if isinstance(h, Plate):
            pl.cx = h.cx + pl.hoff[0]
            pl.cy = h.cy + pl.hoff[1]
            pl.ang = h.ang + (pl.hoff[2] if len(pl.hoff) > 2 else 0)
        else:                             # Pig宿主
            pl.cx = h.x + pl.hoff[0]
            pl.cy = h.y + pl.hoff[1]
        a = math.radians(pl.ang)
        dx, dy = math.cos(a) * pl.ln / 2, math.sin(a) * pl.ln / 2
        pl.p1 = (pl.cx - dx, pl.cy - dy)
        pl.p2 = (pl.cx + dx, pl.cy + dy)


RACK_COOKOFF_MIN_FRAMES = 18  # 60 FPS下约0.30秒
RACK_COOKOFF_MAX_FRAMES = 30  # 60 FPS下约0.50秒


def _rack_cookoff(g, rk, add_float):
    """将弹药架加入待殉爆状态: 随机等待0.30-0.50秒, 期间恰好红色闪烁两次。
    初始被炮弹直接击中的弹药架、被爆炸波及的弹药架和碰撞殉爆均走此入口。"""
    if not rk.alive or rk.cookoff_timer is not None:
        return
    delay = random.randint(RACK_COOKOFF_MIN_FRAMES, RACK_COOKOFF_MAX_FRAMES)
    rk.cookoff_timer = delay
    rk.cookoff_total = delay
    rk.cookoff_elapsed = 0


def _update_rack_cookoffs(g, add_float):
    """逐帧推进弹药架殉爆引信; 真正爆炸时再触发下一轮连锁引燃。"""
    for rk in g.get("racks", []):
        if not rk.alive or rk.cookoff_timer is None:
            continue
        rk.cookoff_elapsed += 1
        rk.cookoff_timer -= 1
        if rk.cookoff_timer <= 0:
            # 先标记死亡, 防止自身爆炸递归检测时再次引爆自己。
            rk.alive = False
            rk.cookoff_timer = None
            # 弹药架殉爆使用与炮弹装药爆炸相同的 boom 音效。
            # 这里直接调用 explode_g，因此需要在此处补播音效。
            play_fx(g.get("_aud", {"ok": False}), "boom")
            explode_g(g, add_float, rk.cx, rk.cy, rk.boom_d(), 0.0, jet_n=1)


def _rack_vertical_contact(a, b, vertical_threshold=0.70):
    """弹药架方形 vs 装甲旋转矩形的SAT最小穿透轴筛选竖直接触。
    返回 (penetration, normal_y), 法线从b指向a(屏幕Y向下, normal_y>0=a在下方)。
    与 _plate_vertical_contact 同款: 最小穿透轴偏水平时不做竖直修正。"""
    pa, pb = a.corners(), _plate_corners(b)
    min_overlap = float("inf")
    min_axis = None
    for poly in (pa, pb):
        for i in range(4):
            x1, y1 = poly[i]
            x2, y2 = poly[(i + 1) % 4]
            ax, ay = -(y2 - y1), (x2 - x1)
            length = math.hypot(ax, ay)
            if length <= 1e-9:
                continue
            ax, ay = ax / length, ay / length
            aproj = [x * ax + y * ay for x, y in pa]
            bproj = [x * ax + y * ay for x, y in pb]
            overlap = min(max(aproj), max(bproj)) - max(min(aproj), min(bproj))
            if overlap <= 1e-7:
                return 0.0, 0.0
            if overlap < min_overlap:
                min_overlap, min_axis = overlap, (ax, ay)
    if min_axis is None:
        return 0.0, 0.0
    ax, ay = min_axis
    if (a.cx - b.cx) * ax + (a.cy - b.cy) * ay < 0:
        ax, ay = -ax, -ay
    if abs(ay) < vertical_threshold:
        return 0.0, 0.0
    return min_overlap, ay


def _rack_fall(racks, g=None, add_float=None, nails=None):
    """弹药架坠落物理(与装甲同款竖直刚体求解) + 碰撞殉爆判定。
    - 与装甲板: 关卡初始重叠=固定连接(同Plate.fixed_overlap); 否则按SAT最小
      穿透轴分离(质量加权, 只解竖直方向), 可堆叠/可被砸;
    - 与BVVD: 顶面托住BVVD(朝上法线), 侧面推开, 压到头顶1/3圆弧=压死;
    - 受碰撞速度超过CRUSH_SPD(与BVVD受击砸死同款速度) → 殉爆;
    - nails=钉子列表(可选, 缺省取g["nails"]): 钉子落在组内任一架上 → 整组固定。"""
    if not racks:
        return
    live = [rk for rk in racks if rk.alive]
    for rk in racks:
        if rk.alive:
            rk.frame_dy = 0.0
            rk.frame_ay = 0.0
            rk.grounded = False
    if not live:
        return
    plates = g.get("plates", []) if g else []
    pigs = g.get("pigs", []) if g else []
    if nails is None:
        nails = g.get("nails", []) if g else []
    old_vy = {id(rk): rk.vy for rk in live}
    old_cy = {id(rk): rk.cy for rk in live}

    # 求解前快照: 记录每个架与所有板/架的接触(穿透+法线)和相对接近速度。
    # 殉爆判定必须用求解前的数据 — 求解器会把穿透分离掉, 求解后再判
    # 接触就消失了(高速砸架场景: 板12px/帧砸架, 求解后pen=0 → 漏判)。
    # 注意: plates_fall 已在本帧先跑过(可能把板钳到地面并清零vy), 所以
    # 相对速度不能只看当前vy — 用"本帧位移"兜底: 板从架上方下落穿入架体
    # (板底越过架顶且板在动) 就是高速砸下, 位移/帧=冲击速度。
    pre_contact = {}
    # Rack↔Rack宽阶段: 按水平AABB排序, 只对横向重叠的箱体做SAT窄阶段。
    rack_intervals = sorted(
        ((rk.cx - rk.size / 2.0, rk.cx + rk.size / 2.0, rk) for rk in live),
        key=lambda item: item[0])
    for idx, (left, right, rk) in enumerate(rack_intervals):
        next_idx = idx + 1
        while next_idx < len(rack_intervals):
            other_left, other_right, other = rack_intervals[next_idx]
            if other_left > right:
                break
            pen, ny = _member_vertical_contact(rk, other)
            if pen > 1e-5:
                rel = abs(other.vy - rk.vy)
                # normal从other指向rk; ny>0表示other在rk上方。
                key = (id(rk), id(other)) if ny > 0.0 else (id(other), id(rk))
                if rel > pre_contact.get(key, -1.0):
                    pre_contact[key] = rel
            next_idx += 1

    # 装甲板也按水平AABB排序, 避免每个弹药架都与所有远处装甲做SAT。
    plate_intervals = []
    for pl in plates:
        if not pl.alive or pl.ar.get("snap"):
            continue
        pl_left, pl_right = _member_x_bounds(pl)
        plate_intervals.append((pl_left, pl_right, pl))
    plate_intervals.sort(key=lambda item: item[0])
    for rk in live:
        rk_left, rk_right = rk.cx - rk.size / 2.0, rk.cx + rk.size / 2.0
        for pl_left, pl_right, pl in plate_intervals:
            if pl_left > rk_right:
                break
            if pl_right < rk_left:
                continue
            pen, ny = _member_vertical_contact(rk, pl)
            if pen > 1e-5 and ny > 0.0:      # 板在架上方
                rel = abs(pl.vy - rk.vy)
                key = (id(rk), id(pl))
                if key not in pre_contact or rel > pre_contact[key]:
                    pre_contact[key] = rel
            # 位移兜底: 板本帧从架上方下落(板在动且水平投影与架重叠) →
            # 本帧位移即冲击速度。plates_fall 可能已把板钳到地面/架顶并
            # 清零vy, 所以不能只看当前vy, 用 frame_dy(本帧实际位移)。
            plate_dy = getattr(pl, "frame_dy", 0.0)
            if plate_dy > 0.5 and \
               abs(pl.cx - rk.cx) < (pl.ln + rk.size) / 2:
                # (水平投影重叠判定用宽size; 高度不参与水平投影)
                rel = max(abs(pl.vy - rk.vy), plate_dy)
                key = (id(rk), id(pl))
                if key not in pre_contact or rel > pre_contact[key]:
                    pre_contact[key] = rel

    fast_impact_racks = {key[0] for key, rel in pre_contact.items()
                         if rel > CRUSH_SPD}

    # 连接组(初始重叠的装甲板+弹药架)作为单一刚体积分, 组内速度统一。
    # 注意: 所有板组都参与接触迭代(板是弹药架的支撑面), 但板组不受重力
    # (重力由 plates_fall 独立求解), 只作为静态/动态支撑体。
    rack_groups, plate_groups = _rack_groups(live, plates)
    records = []
    for group in rack_groups:
        mass = sum(getattr(m, "mass", 1.0) for m in group)
        if _group_is_nailed(group, nails):
            # 钉子固定: 整组静止(不积分重力/不被推), 作为静态支撑体参与接触。
            for m in group:
                m.vy = 0.0
            top, bottom = _group_vertical_bounds(group)
            records.append({"members": group, "mass": mass, "vy": 0.0,
                            "top": top, "bottom": bottom, "grounded": False,
                            "static": False, "nailed": True})
            continue
        vy0 = sum(getattr(m, "vy", 0.0) * getattr(m, "mass", 1.0)
                  for m in group) / mass
        vy = max(-12.0, min(12.0, vy0 + PIG_G))
        for m in group:
            m.vy = vy
        _translate_group_y(group, vy)
        top, bottom = _group_vertical_bounds(group)
        records.append({"members": group, "mass": mass, "vy": vy,
                        "top": top, "bottom": bottom, "grounded": False,
                        "static": False, "nailed": False})
    for group in plate_groups:
        mass = _group_mass(group)
        top, bottom = _group_vertical_bounds(group)
        records.append({"members": group, "mass": mass,
                        "vy": getattr(group[0], "vy", 0.0),
                        "top": top, "bottom": bottom, "grounded": False,
                        "static": True, "nailed": _group_is_nailed(group, nails)})

    # 迭代接触约束(与 plates_fall 同款): 地面→组间→BVVD支撑。
    # 组间水平范围不随本求解器的Y向修正变化, 预先建立候选组对。
    candidate_pairs = _broadphase_group_pairs(records, "members")
    for _iteration in range(10):
        # 地面约束: 接触地面的组视为静态支撑体。
        for rec in records:
            if rec["static"] or rec["nailed"]:
                continue
            bottom = _group_vertical_bounds(rec["members"])[1]
            if bottom > GROUND:
                _translate_group_y(rec["members"], GROUND - bottom)
                rec["vy"] = min(0.0, rec["vy"])
                rec["grounded"] = True
            elif abs(bottom - GROUND) < 0.05 and rec["vy"] >= 0:
                rec["vy"] = 0.0
                rec["grounded"] = True
            rec["top"], rec["bottom"] = _group_vertical_bounds(rec["members"])

        # 组间接触(弹药架↔弹药架/弹药架↔装甲): SAT最小穿透轴, 质量加权分离。
        # 静态板组不参与重力, 但作为支撑体参与接触(板组只被推, 不被抬);
        # 双方都不可动(grounded/static)时, 修正全部由非static一方承担
        # (架压在地上/板上 → 架被顶回; 架压在静态板上 → 架被顶回)。
        for i, j in candidate_pairs:
                a, b = records[i], records[j]
                contacts = []
                for ma in a["members"]:
                    for mb in b["members"]:
                        pen, ny = _member_vertical_contact(ma, mb)
                        if pen > 1e-5:
                            contacts.append((pen, ny))
                if not contacts:
                    continue
                penetration, normal_y = max(contacts, key=lambda item: item[0])
                lower, upper = (a, b) if normal_y > 0.0 else (b, a)
                lower_inv = 0.0 if (lower["grounded"] or lower["static"]
                                    or lower["nailed"]) \
                    else 1.0 / lower["mass"]
                upper_inv = 0.0 if (upper["grounded"] or upper["static"]
                                    or upper["nailed"]) \
                    else 1.0 / upper["mass"]
                inv_sum = lower_inv + upper_inv
                correction = penetration + 0.015
                if inv_sum <= 0.0:
                    # 双方都不可动: 非static/非nailed一方独自承担全部修正
                    mover = None
                    for rec in (lower, upper):
                        if not rec["static"] and not rec["nailed"]:
                            mover = rec
                            break
                    if mover is not None:
                        if mover is lower:
                            _translate_group_y(lower["members"], correction)
                        else:
                            _translate_group_y(upper["members"], -correction)
                        rel = lower["vy"] - upper["vy"]
                        if rel < 0.0:
                            mover["vy"] = upper["vy"] if mover is lower \
                                else lower["vy"]
                else:
                    _translate_group_y(lower["members"], correction * lower_inv / inv_sum)
                    _translate_group_y(upper["members"], -correction * upper_inv / inv_sum)
                    rel = lower["vy"] - upper["vy"]
                    if rel < 0.0:
                        impulse = -rel / inv_sum
                        lower["vy"] += impulse * lower_inv
                        upper["vy"] -= impulse * upper_inv
                lower["top"], lower["bottom"] = _group_vertical_bounds(lower["members"])
                upper["top"], upper["bottom"] = _group_vertical_bounds(upper["members"])

        # BVVD支撑: 朝上顶面托住BVVD(消除穿透+法向速度), 不托举侧擦。
        # 只对弹药架成员做支撑(板的支撑由 Pig.physics 自己处理, 板没有
        # support() 方法; 板组在这里只是静态支撑体)。
        for rec in records:
            for p in pigs:
                if not p.alive:
                    continue
                for m in rec["members"]:
                    if not isinstance(m, Rack):
                        continue
                    s = m.support(p.x, p.y, p.r, tolerance=0.75)
                    if s is None:
                        continue
                    qx, qy, nx, ny, dist, min_dist = s
                    p.x = qx + nx * min_dist
                    p.y = qy + ny * min_dist
                    vn = p.vy - rec["vy"]
                    if vn > 0.0:
                        p.vy = rec["vy"]     # 只消除朝架内压的速度

    # 最终地面钳制与状态回写; 组内成员共享刚体速度。
    # 静态板组只回写vy(供BVVD接触计算), 不回写frame_dy/frame_ay(那是
    # plates_fall 的职责, 避免重复覆盖)。
    for rec in records:
        group = rec["members"]
        if rec["static"]:
            for m in group:
                m.vy = rec["vy"]
            continue
        if rec["nailed"]:
            for m in group:
                m.vy = 0.0
                m.frame_dy = m.cy - old_cy[id(m)]
                m.frame_ay = m.vy - old_vy[id(m)]
            continue
        bottom = _group_vertical_bounds(group)[1]
        if bottom > GROUND:
            _translate_group_y(group, GROUND - bottom)
            rec["vy"] = min(0.0, rec["vy"])
            rec["grounded"] = True
        if rec["grounded"] and rec["vy"] > 0.0:
            rec["vy"] = 0.0
        for m in group:
            m.vy = rec["vy"]
            m.frame_dy = m.cy - old_cy[id(m)]
            m.frame_ay = m.vy - old_vy[id(m)]

    # ---- 殉爆判定: 受碰撞速度超过CRUSH_SPD(与BVVD受击砸死同款) ----
    if g is None or add_float is None:
        return
    for rk in live:
        if not rk.alive:
            continue
        # 1) 落地碰撞: 落地前瞬间速度超过阈值 → 殉爆(与BVVD砸地同款口径)。
        #    用"落地前速度"=本帧积分前速度+重力增量(与BVVD砸地判定同款:
        #    自由落体帧先 vy+=PIG_G 再判, 落地帧的冲击速度含重力增量);
        #    不能用 old_vy(上一帧速度, 差一个重力步)或回写后的 vy(已钳到0)。
        #    注意: grounded 标志在最终钳制阶段才置位, 这里直接按位置判断
        #    (方形底边贴地=本帧落地)。
        impact_vy = old_vy[id(rk)] + PIG_G
        bottom = rk.cy + rk.size_h / 2
        if (rk.grounded or bottom >= GROUND - 0.05) and impact_vy > CRUSH_SPD:
            _rack_cookoff(g, rk, add_float)
            continue
        # 2) 被上方高速砸下: 求解前快照的相对接近速度超过阈值 → 殉爆
        #    (用求解前数据: 求解器会把穿透分离掉, 求解后接触消失)
        if id(rk) in fast_impact_racks:
            _rack_cookoff(g, rk, add_float)
        if not rk.alive:
            continue
        # 3) 压到BVVD头顶1/3圆弧 → 压死BVVD(与板压头同款)
        for p in pigs:
            if not p.alive:
                continue
            qx, qy = _rack_rect_closest(rk, p.x, p.y)
            dx, dy = qx - p.x, qy - p.y
            dist = math.hypot(dx, dy)
            if dist > p.r + 0.75:
                continue
            if dist <= 1e-7 or dy / dist <= -0.5:
                p.alive = False
                add_float(tr("play.float_crushed"), p.x, p.y - 30, C_RED)


def _member_vertical_contact(a, b):
    """弹药架/装甲任意组合的竖直接触(统一分发到对应SAT实现)。
    返回 (penetration, normal_y), 法线从b指向a(normal_y>0=a在下方)。
    _rack_vertical_contact(x, y) 的法线从y指向x, 所以 b=弹药架时
    调用 _rack_vertical_contact(b, a) 后要把法线取反, 否则上下判反。"""
    if isinstance(a, Rack) and isinstance(b, Rack):
        return _rack_vertical_contact(a, b)
    if isinstance(a, Rack):
        return _rack_vertical_contact(a, b)
    if isinstance(b, Rack):
        pen, ny = _rack_vertical_contact(b, a)
        return pen, -ny
    return _plate_vertical_contact(a, b)


def _rack_groups(racks, plates):
    """弹药架的刚体分组(与 plates_fall 的装甲组同口径):
    - 每个弹药架自成一组; 关卡初始重叠的装甲板(rk.fixed_overlap,
      同Plate.fixed_overlap)合并进同一组;
    - 弹药架之间初始重叠也合并(同组=固定连接, 不互相挤开)。
    返回 (rack_groups, plate_groups): 弹药架组参与弹药架侧接触迭代,
    装甲组仍由 plates_fall 独立求解(板间接触不重复计算)。
    注意: 板若已被并入某个架组(双向fixed_overlap), 不再单独成组 —
    否则 plates_fall 会把它当独立板再积分一次, 与架组双重移动。"""
    plate_groups = _plate_overlap_groups([pl for pl in plates if pl.alive])
    group_of = {}
    for grp in plate_groups:
        for pl in grp:
            group_of[id(pl)] = grp
    rack_groups = []
    for rk in racks:
        grp = None
        for pl in rk.fixed_overlap:
            if pl.alive and not pl.ar.get("snap"):
                grp = group_of.get(id(pl))
                if grp is not None:
                    break
        if grp is None:
            grp = []
            rack_groups.append(grp)
        grp.append(rk)
    # 弹药架之间初始重叠 → 合并。
    # 旧写法逐组扫描所有已合并组, 架子多时每帧接近O(N²)。
    # 改为水平区间扫描 + 并查集, 只有横向可能重叠的架子才做矩形精检。
    parent = list(range(len(rack_groups)))
    rank = [0] * len(rack_groups)

    def find_group(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def union_group(a, b):
        ra, rb = find_group(a), find_group(b)
        if ra == rb:
            return
        if rank[ra] < rank[rb]:
            ra, rb = rb, ra
        parent[rb] = ra
        if rank[ra] == rank[rb]:
            rank[ra] += 1

    rack_owner = {}
    rack_intervals = []
    for gi, grp in enumerate(rack_groups):
        for rk in grp:
            if isinstance(rk, Rack):
                rack_owner[id(rk)] = gi
                half = rk.size / 2.0
                rack_intervals.append((rk.cx - half, rk.cx + half, rk))
    rack_intervals.sort(key=lambda item: item[0])
    for pos, (left, right, rk) in enumerate(rack_intervals):
        next_pos = pos + 1
        while next_pos < len(rack_intervals):
            other_left, other_right, other = rack_intervals[next_pos]
            if other_left > right:
                break
            ga, gb = rack_owner[id(rk)], rack_owner[id(other)]
            if ga != gb and _rack_squares_overlap(rk, other):
                union_group(ga, gb)
            next_pos += 1

    merged_by_root = {}
    for gi, grp in enumerate(rack_groups):
        merged_by_root.setdefault(find_group(gi), []).extend(grp)
    merged = list(merged_by_root.values())
    # 已并入架组的板不再单独成组
    rack_members = {id(m) for grp in merged for m in grp}
    plate_groups = [grp for grp in plate_groups
                    if not any(id(m) in rack_members for m in grp)]
    return merged, plate_groups


def _rack_squares_overlap(a, b):
    """弹药架长方形 vs 任意对象重叠测试(接触边界不算穿透):
    Rack↔Rack=AABB; Rack↔Plate=旋转矩形SAT(同_plates_overlap口径)。"""
    hw = a.size / 2
    hh = a.size_h / 2
    if isinstance(b, Rack):
        hw2 = b.size / 2
        hh2 = b.size_h / 2
        return (abs(a.cx - b.cx) < hw + hw2 - 1e-7
                and abs(a.cy - b.cy) < hh + hh2 - 1e-7)
    # Rack vs Plate: 复用_plates_overlap(只访问cx/cy/ln/w/ang, Rack全有)
    return _plates_overlap(a, b)


def _rack_rect_closest(rk, px, py):
    """点到弹药架长方形(轴对齐)的最近点; 点在长方形内部时返回最近的边。"""
    hw, hh = rk.size / 2, rk.size_h / 2
    dx, dy = px - rk.cx, py - rk.cy
    if abs(dx) <= hw and abs(dy) <= hh:
        # 点在长方形内: 选最近的一条边, 避免最近点退化为点自身。
        if hw - abs(dx) <= hh - abs(dy):
            return (rk.cx + hw if dx >= 0 else rk.cx - hw, rk.cy)
        return (rk.cx, rk.cy + hh if dy >= 0 else rk.cy - hh)
    return (max(rk.cx - hw, min(rk.cx + hw, px)),
            max(rk.cy - hh, min(rk.cy + hh, py)))


def rack_point_hit(rk, px, py, pad=6.0):
    """鼠标逻辑坐标是否点在弹药架长方形内(编辑器删除命中/悬停高亮共用)。
    rk=关卡dict(带size/size_h或charge_g)或Rack对象。"""
    if isinstance(rk, dict):
        hw = (rk.get("size") or Rack._side(rk.get("charge_g", 200.0))) / 2
        hh = (rk.get("size_h") or rk.get("size")
              or Rack._side(rk.get("charge_g", 200.0))) / 2
    else:
        hw, hh = rk.size / 2, rk.size_h / 2
    return abs(px - rk["cx"]) <= hw + pad and abs(py - rk["cy"]) <= hh + pad


def spawn_jet_g(g, add_float, x0, y0, ang, d, pen_now=None, eff=0):
    """破甲弹接触起爆: 沿弹道方向的窄扇爆炸(boom_ang), 统一走扇形伤害判定。
    jet_n=爆炸次数表值(0=哑火, ≥1=按表循环)。"""
    fan_damage_g(g, add_float, x0, y0, d, ang,
                 jet_n=max(0, int(d.get("jet_n", 1))))


def hit_plate_g(g, sh, pl, seg_p0, seg_p1, explode, _sj=None, add_float=None):
    """弹体撞装甲板(旋转长方形) — 统一判定流(用户口径, 顺序固定):
      1) 引信判定: 空侧→内部侧产生一次引信判定; 灵敏度≤1mm→引爆(伤害判定);
         灵敏度>1mm/none→继续击穿判定; 判定后引信灵敏度减装甲厚度;
      2) 跳弹判定: 入射角>强制跳弹角→弹飞(瞬发引信永不跳);
      3) 伤害判定: 装药弹起爆→扇形逐层(穿深>板等效厚→板消失, 扣厚再减半);
      4) 击穿判定: 动能穿深<等效厚度→未穿弹消失; ≥→穿透续飞(穿深扣板厚)。
    返回True=弹体已消耗。"""
    if getattr(sh, "cooldown", 0) > 0 and \
       getattr(sh, "cd_plate", None) is pl:
        # 穿板冷却只针对刚穿过的那块板(别的板照常判定, 冷却随帧递减不清零)
        return False
    hit = seg_rect_hit(seg_p0, seg_p1, pl.cx, pl.cy, pl.ln, pl.ang,
                       pl.w, slack=8)
    if hit is None:
        return False
    (cx, cy), (nx, ny) = hit
    sp = math.hypot(sh.vx, sh.vy) or 1
    if sh.vx * nx + sh.vy * ny > 0:     # 法线与速度同侧则翻转
        nx, ny = -nx, -ny
    ux, uy = sh.vx / sp, sh.vy / sp
    eff = pl.eff_ke()                    # 动能等效厚度(击穿判定/引信扣减用; 爆反=eq)
    # 瞬发: 永不跳弹碰到就炸; HESH碎甲弹=塑性炸药糊板即爆, 引信撞板必打火(用户口径)
    instant = (sh.fuz is not None and sh.fuz <= 1.0) or sh.d["typ"] == "HESH"
    # ---- 爆反(ERA): 任意弹药直接命中都启动并消耗一次使用次数。
    #      瞬发弹先执行爆炸扇形, 再确认扣次, 避免爆反提前消失而让射流绕过;
    #      非瞬发弹按爆反的动能等效厚度判定: 穿透才继续飞, 未穿透则弹体终止。
    if pl.arn == "爆反":
        sparks_local(g, cx, cy, 8, (255, 170, 60))
        g["booms"].append([cx, cy, 18, 0])
        if instant:
            # 瞬发弹直接在爆反表面起爆。爆炸扇形若已扫到这块爆反，
            # fan_damage_g 会负责扣次数；若射线起点/角度没再次相交，则这里补扣一次。
            hits_before = pl.hits
            sh.state = "done"
            boom_dir = 0.0 if sh.d["boom_world"] else math.atan2(uy, ux)
            explode(cx, cy, sh.d, boom_dir, jet_n=max(0, int(sh.d.get("jet_n", 1))))
            if pl.alive and pl.hits == hits_before:
                pl.consume_hit()
            return True

        # 动能/延时弹: 爆反必定启动并消耗一次使用次数。
        # 能否继续飞行仍按爆反的动能等效厚度判断，而不是误用爆炸等效厚度。
        pen_now = sh.pen()
        era_eff = pl.eff_ke()
        pl.consume_hit()
        if pen_now >= era_eff:
            sh.worn += era_eff
            if sh.fuz is not None:
                sh.fuz -= era_eff
            _sk = pierce_slow_k(pen_now, era_eff,
                                (sh.d["fill"] or 0) > 0 or sh.d["boom_pen"] > 0)
            sh.vx, sh.vy = sh.vx * _sk, sh.vy * _sk
            _sp2 = math.hypot(sh.vx, sh.vy) or 1
            sh.x = cx + sh.vx / _sp2 * (pl.w / 2 + 12)
            sh.y = cy + sh.vy / _sp2 * (pl.w / 2 + 12)
            sh.cooldown, sh.cd_plate = 1, pl
            return False               # 穿透爆反后继续飞

        add_float(tr("play.float_no_pen"), cx, cy - 24, C_RED)
        sparks_local(g, cx, cy, 5, (200, 205, 215))
        sh.state = "done"              # 未穿透爆反: 弹体终止, 不再命中后方BVVD
        return True
    if pl.hits != 0:                     # 有限次数装甲(-1无限/N>0)挨这一发
        pl.consume_hit()
    # ---- 入射角(弹速与板法线夹角, 0=垂直板面) ----
    pa = math.radians(pl.ang)
    pnx, pny = -math.sin(pa), math.cos(pa)
    if sh.vx * pnx + sh.vy * pny > 0:   # 取背向来弹的一侧
        pnx, pny = -pnx, -pny
    ang_deg = math.degrees(math.acos(
        max(0.0, min(1.0, -(sh.vx * pnx + sh.vy * pny) / sp))))
    # 爆炸扇形0°朝向(用户口径): 接触点法线的"炮弹飞行方向一侧"(射流/爆炸向前
    # 穿过装甲喷出), 即 -pnx,-pny(与来弹侧法线相反); *水平系=水平向右
    fwd_nx, fwd_ny = -pnx, -pny
    rico_a = sh.d.get("rico")
    rico_a = rico_a * RICO_K if rico_a is not None else None   # 跳弹角系数(判定用)
    chem = (sh.d["fill"] or 0) > 0 or sh.d["boom_pen"] > 0   # 有装药/爆炸穿深=有化学能后效
    has_fan = sh.d["boom_ang"] is not None and sh.d["boom_pen"] > 0
    # ================ 1) 引信判定(一次装甲碰撞只判一次) ================
    # 灵敏度≤1mm: 引爆 → 伤害判定(扇形), 弹消失
    if instant:
        sh.state = "done"
        boom_dir = 0.0 if sh.d["boom_world"] else math.atan2(fwd_ny, fwd_nx)
        if has_fan:
            explode(cx, cy, sh.d, boom_dir, jet_n=max(0, int(sh.d.get("jet_n", 1))))
        return True
    # 灵敏度>1mm/none: 继续击穿判定; 引信余量在穿透后扣减(见下)
    # ================ 2) 跳弹判定(转正判定融在等效厚度里) ================
    if rico_a is not None and ang_deg > rico_a:
        ricochet(sh, nx, ny)
        sh.x = cx + sh.vx / (math.hypot(sh.vx, sh.vy) or 1) * (pl.w / 2 + 12)
        sh.y = cy + sh.vy / (math.hypot(sh.vx, sh.vy) or 1) * (pl.w / 2 + 12)
        add_float(tr("play.float_ricochet"), cx, cy - 24, C_BLUE)
        sparks_local(g, cx, cy, 6, (210, 225, 255))
        return False
    # ================ 4) 击穿判定(动能穿深 vs 等效厚度) ================
    pen_now = sh.pen()
    if pen_now >= eff:                  # 击穿: 穿透续飞
        sh.worn += eff                  # 穿深消耗: 扣该板等效厚度
        if sh.fuz is not None:
            sh.fuz -= eff               # 引信余量: 穿透装甲之后才扣减
            # 穿出时不进行引信判定(用户口径): 打火与否留给下一次碰撞的引信判定,
            # 避免APCBC一穿出装甲就炸(引信应碰下一块板/地面才炸)
        # 减速穿过继续飞: 掉速与板厚挂钩(等效厚度<穿深20%不掉速)
        _sk = pierce_slow_k(pen_now, eff, chem)
        sh.vx, sh.vy = sh.vx * _sk, sh.vy * _sk
        sh.x = cx + sh.vx / (math.hypot(sh.vx, sh.vy) or 1) * (pl.w / 2 + 12)
        sh.y = cy + sh.vy / (math.hypot(sh.vx, sh.vy) or 1) * (pl.w / 2 + 12)
        sh.cooldown, sh.cd_plate = 1, pl  # 穿板冷却: 板体内持续, 穿出解除(handle_play)
        return False
    # ---- 未击穿: 弹体消失 ----
    add_float(tr("play.float_no_pen"), cx, cy - 24, C_RED)
    sparks_local(g, cx, cy, 5, (200, 205, 215))
    if chem and sh.fuz is not None and (sh.fuz <= 0 or eff >= sh.fuz):
        # 引信打火(余量耗尽/撞击够狠): 受击侧起爆伤害判定
        sh.state = "done"
        boom_dir = 0.0 if sh.d["boom_world"] else math.atan2(uy, ux)
        if has_fan:
            explode(cx, cy, sh.d, boom_dir, jet_n=max(0, int(sh.d.get("jet_n", 1))))
    elif chem:
        sparks_local(g, cx, cy, 3, (120, 120, 130))   # 引信没打火: 哑弹砸在板上
    sh.state = "done"
    return True


def pierce_slow_k(pen_now, eff, chem=False):
    """贯穿减速系数(用户口径): 等效厚度<穿深20%→无速度损失(1.0);
    之后等效厚度每多穿深的1%, 速度多损失1.3%(板越相对越厚掉速越狠);
    封底keep=0.61(等效厚度50%时)。化学能弹再乘CHEM_PIERCE_SLOW。"""
    frac = eff / pen_now if pen_now > 0 else 1.0
    keep = 1.0 - max(0.0, frac - PENE_KEEP_FRAC) * PENE_LOSS_K
    keep = max(0.61, min(1.0, keep))
    return keep * (CHEM_PIERCE_SLOW if chem else 1.0)


def init_audio():
    """音频初始化(缺失/失败静默跳过, 不影响游戏):
    BGM: sound/bgm-*.mp3|wav|ogg 按文件名字母顺序循环轮播(播完一首切下一首);
    音效: sound/soundeffect/<name>.mp3|wav|ogg 按需触发(缺文件=不响);
    成员组语音: sound/crew/<语种>/target*.mp3|wav|ogg 按语种收进 crew[语种] 列表,
    每次BVVD阵亡随机播一条(新语种=在 sound/crew/ 下建同名文件夹即可)。
    事件→文件对照: 发射=launch · 爆炸/射流=boom · 击穿=penetrate ·
    未穿/跳弹=nonpen · BVVD阵亡=bvvdboom · 导弹推进=导弹飞行。"""
    out = {"ok": False, "bgm": [], "fx": {}, "crew": {}}
    try:
        if pygame.mixer.get_init() is None:
            pygame.mixer.init()
        pygame.mixer.music.set_volume(0.5)   # BGM压低, 音效走在前面
        sdir = os.path.join(BASE, "sound")
        out["bgm"] = sorted(
            f for f in os.listdir(sdir)
            if f.lower().startswith("bgm-") and
            f.lower().endswith((".mp3", ".wav", ".ogg")))
        fdir = os.path.join(sdir, "soundeffect")
        if os.path.isdir(fdir):
            for f in sorted(os.listdir(fdir)):
                if f.lower().endswith((".mp3", ".wav", ".ogg")):
                    nm = os.path.splitext(f)[0]
                    try:
                        out["fx"][nm] = pygame.mixer.Sound(os.path.join(fdir, f))
                    except Exception:
                        pass
        cdir = os.path.join(sdir, "crew")
        if os.path.isdir(cdir):
            for lang in sorted(os.listdir(cdir)):
                ld = os.path.join(cdir, lang)
                if not os.path.isdir(ld):
                    continue
                lst = []
                for f in sorted(os.listdir(ld)):
                    if f.lower().endswith((".mp3", ".wav", ".ogg")):
                        try:
                            lst.append(pygame.mixer.Sound(os.path.join(ld, f)))
                        except Exception:
                            pass
                if lst:
                    out["crew"][lang] = lst
        out["ok"] = True
    except Exception:
        pass
    return out


def play_fx(aud, name):
    """播音效(无该文件/音频未初始化=静默)。"""
    if aud.get("ok"):
        snd = aud["fx"].get(name)
        if snd is not None:
            snd.play()


def play_crew_voice(aud, lang):
    """随机播一条成员组语音(sound/crew/<lang>/ 下的 target* 等音频);
    返回该音频时长(帧@60fps), 无可用文件/音频未初始化=0(不播)。"""
    if aud.get("ok"):
        lst = aud.get("crew", {}).get(lang)
        if lst:
            snd = random.choice(lst)
            snd.play()
            return max(1, int(round(snd.get_length() * 60)))
    return 0


_UI_FONTS = {}


def ui_font(size, bold=False):
    """界面字体(按字号/粗细缓存): 直接加载随包 font/ 字体文件, 不走 SysFont。
    SysFont 首次调用会扫注册表, 个别机器注册表里某条字体值是整数(REG_DWORD),
    pygame 拿它当路径 splitext 就崩; 字体文件放包里也彻底不碰注册表。"""
    size = max(1, int(size))
    key = (size, bool(bold))
    f = _UI_FONTS.get(key)
    if f is not None:
        return f
    f = None
    for name in (("msyhbd.ttc",) if bold else ("msyh.ttc",)):
        path = os.path.join(BASE, "font", name)
        if os.path.isfile(path):
            try:
                f = pygame.font.Font(path, size)
                break
            except pygame.error:
                f = None
    if f is None:
        for name in ("msyh.ttc", "msyhbd.ttc" if bold else "msyh.ttf",
                     "simhei.ttf", "simsun.ttc", "arial.ttf"):   # 兜底: 系统字体
            path = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts", name)
            if os.path.isfile(path):
                try:
                    f = pygame.font.Font(path, size)
                    break
                except pygame.error:
                    f = None
    if f is None:
        f = pygame.font.Font(None, size)   # 最后兜底: pygame 内置字体
    _UI_FONTS[key] = f
    return f


def fit_font(text, size, max_width, bold=False, min_size=1):
    """给 text 选能放进 max_width 的最大字号: 原字号放得下就原样, 放不下逐级缩小到放得下。"""
    f = ui_font(size, bold)
    if f.size(text)[0] <= max_width:
        return f
    for s in range(int(size) - 1, int(min_size) - 1, -1):
        f = ui_font(s, bold)
        if f.size(text)[0] <= max_width:
            return f
    return ui_font(min_size, bold)


def fit_surf(text, font, size, max_width, color=BLACK, bold=False):
    """渲染文字并限制最大宽度: 原字号放得下就用传入字体, 超出则自动缩小字号。"""
    if font is not None and font.size(text)[0] <= max_width:
        return font.render(text, True, color)
    return fit_font(text, size, max_width, bold).render(text, True, color)


def banner_font(size=None):
    """屏幕中央提示用字体(常规体不加粗; 按字号懒加载缓存)。"""
    return ui_font(BANNER_FONT_SIZE if size is None else size, False)


def add_banner(g, txt, hold, fade, red_outline=False):
    """加一条屏幕中央提示: [文字, 已过帧数, 停留帧, 渐隐帧, 红描边]。"""
    g.setdefault("banners", []).append([txt, 0, hold, fade, red_outline])


def _draw_banners(screen, g):
    """画屏幕中央提示并推进计时: 突然出现(全不透明), 停留hold帧后fade帧渐隐。
    白字不加粗; red_outline=True=四周红色描边, 否则无描边。"""
    for bn in g.get("banners", [])[:]:
        txt, age, hold, fade, red_outline = bn
        bn[1] = age + 1
        if age >= hold + fade:
            g["banners"].remove(bn)
            continue
        alpha = 255 if age < hold else int(255 * (1.0 - (age - hold) / max(1, fade)))
        alpha = max(0, min(255, alpha))
        cy = H // 5 if red_outline else H // 6
        bf = fit_font(txt, BANNER_FONT_SIZE, 860, False)
        if red_outline:
            out = bf.render(txt, True, C_RED)
            out.set_alpha(alpha)
            for dx, dy in ((-2, 0), (2, 0), (0, -2), (0, 2),
                           (-1, -1), (1, -1), (-1, 1), (1, 1)):
                screen.blit(out, out.get_rect(center=(W // 2 + dx, cy + dy)))
        t = bf.render(txt, True, WHITE)
        t.set_alpha(alpha)
        screen.blit(t, t.get_rect(center=(W // 2, cy)))


def tick_bgm(aud, on=True):
    """BGM轮播: 开关on时, 当前首播完(或未在放)就按字母顺序切下一首
    (循环到头再从头); 关掉时停止播放。载不动的坏文件跳过(防无声卡队列)。"""
    if not aud.get("ok") or not aud["bgm"]:
        return
    if not on:
        pygame.mixer.music.stop()
        return
    busy = pygame.mixer.music.get_busy()
    if not busy:
        n = len(aud["bgm"])
        for _ in range(n):                 # 最多轮一圈, 全坏就认输
            idx = aud.get("_bgm_i", 0) % n
            aud["_bgm_i"] = idx + 1
            try:
                pygame.mixer.music.load(os.path.join(BASE, "sound", aud["bgm"][idx]))
                pygame.mixer.music.play()
                break                      # 载入成功就响
            except Exception:
                continue                   # 坏文件跳下一首


def bgm_btn():
    """右下角BGM开关按钮矩形(音符图标, 全模式常驻)。"""
    return pygame.Rect(W - 44, H - 44, 36, 36)


def back_btn():
    """左下角返回按钮矩形(全模式常驻, 相当于ESC)。"""
    return pygame.Rect(10, H - 44, 76, 36)


def _draw_gear_icon(screen, cx, cy, r, col=BLACK, hole=None):
    """设置按钮的小齿轮(矢量绘制, 不依赖字体里是否有齿轮字形)。"""
    pts = []
    step = 2 * math.pi / 8
    for k in range(8):
        a = k * step
        for da, rad in ((-0.32, 0.76), (-0.22, 1.0), (0.22, 1.0), (0.32, 0.76)):
            ang = a + da * step
            pts.append((cx + math.cos(ang) * r * rad,
                        cy + math.sin(ang) * r * rad))
    pygame.draw.polygon(screen, col, pts)
    if hole is not None:
        pygame.draw.circle(screen, hole, (round(cx), round(cy)),
                           max(2, int(round(r * 0.30))))


def _draw_exit_icon(screen, cx, cy, col=BLACK, k=1.0):
    """退出箭头图标: 右侧门框(开口朝左) + 向左穿出的箭头。
    返回按钮与结算"退出"按钮共用(不用文字: 默认字体没有中文字形会画成方框)。"""
    w = max(2, int(round(3 * k)))
    w2 = max(2, int(round(4 * k)))
    pygame.draw.lines(screen, col, False,
                      [(cx + 6 * k, cy - 10 * k), (cx + 15 * k, cy - 10 * k),
                       (cx + 15 * k, cy + 10 * k), (cx + 6 * k, cy + 10 * k)], w)
    pygame.draw.line(screen, col, (cx + 6 * k, cy), (cx - 15 * k, cy), w2)
    pygame.draw.line(screen, col, (cx - 15 * k, cy), (cx - 5 * k, cy - 8 * k), w2)
    pygame.draw.line(screen, col, (cx - 15 * k, cy), (cx - 5 * k, cy + 8 * k), w2)


def draw_back_btn(screen):
    """画左下角返回按钮(退出箭头图标)。"""
    r = back_btn()
    pygame.draw.rect(screen, (245, 245, 245), r, border_radius=8)
    pygame.draw.rect(screen, BLACK, r, 2, border_radius=8)
    _draw_exit_icon(screen, r.centerx, r.centery)


def end_btn_rects(over):
    """结算画面下部三个按钮: 退出 / 重试本关 / 下一关(下一关仅胜利时显示)。"""
    if over == "win":
        return [("退出", pygame.Rect(W // 2 - 280, H - 110, 180, 44)),
                ("重试本关", pygame.Rect(W // 2 - 90, H - 110, 180, 44)),
                ("下一关", pygame.Rect(W // 2 + 100, H - 110, 180, 44))]
    return [("退出", pygame.Rect(W // 2 - 185, H - 110, 180, 44)),
            ("重试本关", pygame.Rect(W // 2 + 5, H - 110, 180, 44))]


def draw_end_btns(screen, over, mid):
    """画结算画面下部按钮(退出=退出箭头图标 / 重试本关 / 下一关)。"""
    cols = {"退出": (220, 220, 220), "重试本关": (250, 230, 120),
            "下一关": (170, 230, 170)}
    _keys = {"退出": "play.exit", "重试本关": "play.retry", "下一关": "play.next"}
    for txt, r in end_btn_rects(over):
        pygame.draw.rect(screen, cols[txt], r, border_radius=10)
        pygame.draw.rect(screen, BLACK, r, 3, border_radius=10)
        if txt == "退出":
            _draw_exit_icon(screen, r.centerx, r.centery, k=1.25)
        else:
            t = fit_surf(tr(_keys[txt]), mid, 22, r.w - 20, BLACK, True)
            screen.blit(t, t.get_rect(center=r.center))


def draw_bgm_btn(screen, on):
    """画音符开关: 开=实心黑音符, 关=灰音符+斜杠。"""
    r = bgm_btn()
    pygame.draw.rect(screen, (245, 245, 245) if on else (215, 215, 215),
                     r, border_radius=8)
    pygame.draw.rect(screen, BLACK if on else (140, 140, 140), r, 2, border_radius=8)
    col = BLACK if on else (150, 150, 150)
    cx, cy = r.center
    # 音符: 符头(实心椭圆)+符干+符尾
    pygame.draw.ellipse(screen, col, (cx - 10, cy + 1, 9, 7))
    pygame.draw.line(screen, col, (cx - 2, cy + 4), (cx - 2, cy - 10), 2)
    pygame.draw.line(screen, col, (cx - 2, cy - 10), (cx + 6, cy - 7), 2)
    pygame.draw.line(screen, col, (cx + 6, cy - 7), (cx + 6, cy - 1), 2)
    if not on:
        pygame.draw.line(screen, C_RED, (r.x + 6, r.bottom - 6),
                         (r.right - 6, r.y + 6), 3)


def apply_disp(window=None):
    """逻辑画布恒900×600(战场世界坐标永远不变), 窗口自由缩放:
    默认开900×600窗口, 可任意拖拽边缘改大小(RESIZABLE), 画面等比缩放
    适配窗口并保持3:2比例(多余部分黑边)。关卡/编辑器坐标全部回到
    900×600基准(RES_X=RES_Y=0, 无平移)。"""
    global W, H, GROUND, ANCHOR, RES_X, RES_Y, WIN_W, WIN_H
    window = pygame.display.set_mode((900, 600), pygame.RESIZABLE)
    W, H = 900, 600
    WIN_W, WIN_H = 900, 600
    GROUND = H - 75
    RES_X, RES_Y = 0, 0              # 世界坐标=关卡基准坐标(无平移)
    ANCHOR = (150, GROUND - 90)
    return window


def sync_window():
    """WINDOWRESIZED后同步窗口物理尺寸(画面在绘制段按此等比缩放)。"""
    global WIN_W, WIN_H
    WIN_W, WIN_H = pygame.display.get_window_size()


def view_rect():
    """逻辑画布900×600 → 窗口的等比缩放视口: 返回 (缩放k, 左边距ox, 上边距oy)。
    画面居中显示, 多余部分左右/上下黑边等宽(全屏时不再贴左)。"""
    k = min(WIN_W / W, WIN_H / H)
    tw, th = int(W * k), int(H * k)
    return k, (WIN_W - tw) // 2, (WIN_H - th) // 2


def main():
    global BVVD_IMG, SHELLS, SHELL_DICT, ARMORS, ARMOR_ORDER
    os.environ["SDL_IME_SHOW_UI"] = "1"   # 输入法候选框跟随光标显示(改名打拼音用)
    pygame.init()
    _UI_FONTS.clear()   # pygame.quit() 会释放字体; 重新 init 后清缓存, 避免复用已释放的 Font
    # 固定1920x1080窗口; 真1:1像素, 世界坐标随分辨率扩展
    window = apply_disp()
    pygame.display.set_caption(tr("window.title"))
    pygame.key.stop_text_input()  # 屏蔽输入法，防止中文输入法吞掉按键
    # 逻辑画布=窗口同尺寸Surface: 所有绘制/事件坐标都是原生像素, 无任何缩放
    screen = pygame.Surface((W, H))

    def to_logic(mx, my):
        """物理窗口坐标 → 逻辑画布坐标: 画面等比缩放居中, 逆缩放换算(先减黑边偏移)。"""
        if WIN_W == W and WIN_H == H:
            return mx, my
        k, ox, oy = view_rect()
        return (mx - ox) / k, (my - oy) / k
    clock = pygame.time.Clock()
    # 字体: 随包 font/ 字体文件(ui_font 按字号/粗细缓存), 不走 SysFont。
    font = ui_font(18)
    small = ui_font(14)
    mid = ui_font(22, bold=True)
    big = ui_font(50, bold=True)

    BVVD_IMG = pygame.image.load(os.path.join(PIC, "bvvd.png")).convert_alpha()

    AUD = init_audio()               # BGM循环+音效(缺文件静默)

    # 弹丸贴图(pic弹图朝上, 缩到34px; 带"="的说明图只用于UI, 飞行弹丸用等号前的本体图)
    # 图片缺失(如创意工坊导入的炮弹用了不存在的图名)回退默认图, 不崩溃
    SPRITES = {}
    MINI = {}
    BIG_ICON = {}
    DETAIL_TOP = {}

    def rebuild_shell_assets():
        """按当前 SHELLS 重建弹丸/图标贴图(创意工坊导入炮弹后调用)。"""
        SPRITES.clear()
        MINI.clear()
        BIG_ICON.clear()
        DETAIL_TOP.clear()
        for d in SHELLS:
            SPRITES[d["img"]] = safe_load_pic(
                d["img"].split("=")[0] + (".png" if "=" in d["img"] else ""), 34)
            MINI[d["name"]] = compose_icon(d, 30, top=True)
            BIG_ICON[d["name"]] = compose_icon(d, 120, top=True)
            ov = DETAIL_OVERRIDE.get(d["typ"])
            DETAIL_TOP[d["name"]] = safe_load_pic(ov if ov else d["img"], 120)

    rebuild_shell_assets()

    levels = load_levels()
    settings = load_settings()     # 主界面"设置": 界面语言/成员组语音语种(settings.json)
    set_ui_lang(settings["lang"])  # 界面文字按 UI_TEXT 的当前语言列显示
    pygame.display.set_caption(tr("window.title"))
    cur_level = 0
    mode = "menu"            # menu | select | play | edit | settings | workshop
    sel = 0
    ed = {"tool": "plate", "T": 100, "r": 18, "drag": None, "saved": 0, "arn": 0,
          "rename": None,          # rename=None非输入态, 字符串=改名输入缓冲
          "ammo_open": False,      # 弹药设置面板开(左库点加/右舱点删)
          "charge_g": 200.0}       # 弹药架装药量(g): 滚轮分段步进(与装甲厚度同款策略)
    g = {"bgm_on": True, "crew_lang": settings["crew_lang"]}   # BGM开关(右下角音符按钮)唯一状态源: handle_play画按钮也读它
    running = True

    # ---------- 布局矩形 ----------
    MINI_W = W // 3             # 弹种栏可视宽度=屏幕中间1/3
    MINI_BW = 34                # 单格宽

    def mini_rects():
        """弹种栏: 只显示屏幕中间1/3宽度窗口内的弹, 带滚动偏移。
        返回(可视rect列表, 起始位置); 选中的弹尽量居中, 左右不足时贴边。
        名单=本关弹舱有的弹(空舱=空列表, 一格不画)。"""
        lst = level_shells()
        n = len(lst)
        vis = MINI_W // (MINI_BW + 6)          # 可视格数
        if n == 0:
            return [], 0
        sel_i = lst.index(sel) if sel in lst else 0
        # 滚动偏移: 让选中弹在窗口中央(左右不足时贴边)
        lo = max(0, sel_i - vis // 2)
        hi = min(n, lo + vis)
        lo = max(0, min(lo, hi - vis))         # 右端不足时往回挪
        rects = [pygame.Rect((W - MINI_W) // 2 + j * (MINI_BW + 6), H - 42, MINI_BW, MINI_BW)
                 for j in range(hi - lo)]
        return rects, lo

    def big_rect():
        # 右上角当前弹种图标(详细面板入口)
        return pygame.Rect(W - 132, 8, 124, 124)

    def reset_level():
        plates, pigs, ammo, racks, nails = spawn_level(levels[cur_level], SPRITES)
        # 选弹按本关弹舱重置: 上一关的sel若本关没有(或已被删/0发), 回到本关第一个可用弹
        nonlocal sel
        _have = [i for i, dd in enumerate(SHELLS) if ammo.get(dd["name"], 0) > 0]
        sel = _have[0] if _have else 0
        g.update(plates=plates, pigs=pigs, ammo=ammo, racks=racks, nails=nails,
                 shell=Shell(SHELLS[sel], SPRITES[SHELLS[sel]["img"]]),
                 over=None, booms=[], floats=[], jets=[], parts=[], aim=None,
                 banners=[], _voice_timer=None, _voice_left=0,
                 crew_lang=settings["crew_lang"], _aud=AUD)

    def open_select():
        """进入选关并自动滚到当前关卡所在页(关卡数无上限, 4列×2行/页)。"""
        nonlocal mode
        mode = "select"
        _rows = (len(levels) + 3) // 4
        _r = cur_level // 4
        g["select_scroll"] = max(0, min(_r - 1 if _r >= 2 else 0,
                                        max(0, _rows - 2)))

    def swap_shell():
        # 装填时跳到还有剩余弹的弹种(当前弹没弹了就轮到下一可用弹)
        nonlocal sel
        _ls = level_shells()
        if _ls and (sel not in _ls or g["ammo"].get(SHELLS[sel]["name"], 0) <= 0):
            _start = _ls.index(sel) if sel in _ls else 0
            for _k in range(0, len(_ls)):
                _i = _ls[(_start + _k) % len(_ls)]
                if g["ammo"].get(SHELLS[_i]["name"], 0) > 0:
                    sel = _i
                    break
        g["shell"] = Shell(SHELLS[sel], SPRITES[SHELLS[sel]["img"]])

    def level_shells():
        """本关弹舱有的弹种(全局索引列表, 按SHELLS表序)。
        已删除弹种(ammo值-1占位)不算可用; 弹舱为空=没有可用弹(返回空列表)。"""
        return [i for i, d in enumerate(SHELLS)
                if g.get("ammo", {}).get(d["name"], 0) > 0]

    def launch_fx():
        play_fx(AUD, "launch")         # 发射音(soundeffect/launch.mp3)
        if g["shell"].d.get("guided"):
            play_fx(AUD, "导弹飞行")   # 导弹推进器声

    def sparks(x, y, n, color, sp=3.0):
        sparks_local(g, x, y, n, color, sp)

    def add_float(txt, x, y, color=C_RED):
        g["floats"].append([txt, x, y, 60, color])
        # 飘字挂钩音效(用户口径: 击穿/未穿/跳弹/砸死等关键事件都有声)
        _fx = {"击穿": "penetrate",
               tr("play.float_no_pen"): "nonpen",
               tr("play.float_ricochet"): "nonpen",
               tr("play.float_smashed"): "bvvdboom"}
        for _k, _n in _fx.items():
            if txt.startswith(_k):
                play_fx(AUD, _n)
                break

    def explode(x, y, d, base_dir=0.0, jet_n=1):
        play_fx(AUD, "boom")           # 装药爆炸/射流起爆(soundeffect/boom.mp3)
        explode_g(g, add_float, x, y, d, base_dir, jet_n)

    def hit_plate(sh, pl, seg_p0, seg_p1):
        return hit_plate_g(g, sh, pl, seg_p0, seg_p1, explode, None,
                           add_float)

    # ---------- 创意工坊: 炮弹/装甲 导入导出 ----------
    def reload_game_data():
        """导入后重读 data/ 下的炮弹/装甲表, 重建贴图并收拢编辑器当前装甲选择。"""
        global SHELLS, SHELL_DICT, ARMORS, ARMOR_ORDER
        SHELLS = load_shells()
        SHELL_DICT = {d["name"]: d for d in SHELLS}
        ARMORS = load_armors()
        ARMOR_ORDER = list(ARMORS)
        rebuild_shell_assets()
        if ARMOR_ORDER:
            ed["arn"] = max(0, min(ed.get("arn", 0), len(ARMOR_ORDER) - 1))
        else:
            ed["arn"] = 0

    def ws_set_msg(text):
        g["_ws_msg"] = text

    def ws_finish_import(kind, path):
        """解析导入文件 → 逐条应用; 遇重名挂起弹窗等用户选择; 全部处理完写回数据文件。"""
        try:
            if kind == "shells":
                items, invalid = parse_shells_import(path)
            else:
                items, invalid = parse_armors_import(path)
        except Exception as ex:
            ws_set_msg(tr("workshop.err_failed").format(err=str(ex)))
            return
        if not items:
            if invalid:
                ws_set_msg(tr("workshop.msg_imported").format(
                    a=0, o=0, s=0, i=invalid))
            else:
                ws_set_msg(tr("workshop.err_format"))
            return
        st = ws_import_session(kind, items, invalid)
        g["_ws_st"] = st
        ws_continue_import()

    def ws_continue_import():
        """推进导入会话: 不重名的直接应用; 遇到重名弹窗询问覆盖/停止导入这一个。"""
        st = g.get("_ws_st")
        if st is None:
            return
        try:
            dup = ws_import_next(st)
        except Exception as ex:
            g["_ws_st"] = None
            ws_set_msg(tr("workshop.err_failed").format(err=str(ex)))
            return
        if dup is not None:
            g["_ws_dlg"] = dup["name"]
            return
        g["_ws_st"] = None
        g["_ws_dlg"] = None
        try:
            a, o, s = ws_import_commit(st)
        except Exception as ex:
            ws_set_msg(tr("workshop.err_failed").format(err=str(ex)))
            return
        reload_game_data()
        ws_set_msg(tr("workshop.msg_imported").format(a=a, o=o, s=s,
                                                     i=st["invalid"]))

    def ws_decide(overwrite):
        """重复条目弹窗: True=覆盖 / False=停止导入这一个, 然后继续处理后面的条目。"""
        st = g.get("_ws_st")
        if st is None:
            g["_ws_dlg"] = None
            return
        try:
            ws_import_decide(st, overwrite)
        except Exception as ex:
            g["_ws_st"] = None
            g["_ws_dlg"] = None
            ws_set_msg(tr("workshop.err_failed").format(err=str(ex)))
            return
        g["_ws_dlg"] = None
        ws_continue_import()

    def ws_do_export(kind):
        """点"导出炮弹/导出装甲": 进入选择界面勾选要导出的条目(不直接全量导出)。"""
        try:
            names = list_export_names(kind)
        except Exception as ex:
            ws_set_msg(tr("workshop.err_failed").format(err=str(ex)))
            return
        if not names:
            ws_set_msg(tr("workshop.err_format"))
            return
        g["_ws_exp"] = {"kind": kind, "names": names, "sel": set(names),
                        "scroll": 0, "rows": [], "btns": {}}
        ws_set_msg("")

    def ws_export_commit():
        """选择界面点"确认导出": 只导出勾选的条目 → 文件对话框 → 写 .3bms/.3bma。"""
        ex = g.get("_ws_exp")
        if ex is None:
            return
        kind = ex["kind"]
        names = [nm for nm in ex["names"] if nm in ex["sel"]]
        if not names:
            ws_set_msg(tr("workshop.sel_none_err"))
            return
        try:
            text, n = (build_shells_export_text(names) if kind == "shells"
                       else build_armors_export_text(names))
        except Exception as err:
            ws_set_msg(tr("workshop.err_failed").format(err=str(err)))
            return
        ext = export_ext(kind)
        init_name = ("shells_export." if kind == "shells" else "armors_export.") + ext
        path = _pick_file_path(True, tr("workshop.export_" + kind), init_name, ext)
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8-sig", newline="") as f:
                f.write(text)
        except Exception as err:
            ws_set_msg(tr("workshop.err_failed").format(err=str(err)))
            return
        g["_ws_exp"] = None
        ws_set_msg(tr("workshop.msg_exported").format(
            n=n, name=os.path.basename(path)))

    def ws_do_import(kind):
        path = _pick_file_path(False, tr("workshop.import_" + kind), "",
                               export_ext(kind))
        if not path:
            return
        ws_finish_import(kind, path)

    def ws_open():
        """进入创意工坊: 清空上次的提示/弹窗状态。"""
        g["_ws_msg"] = ""
        g["_ws_dlg"] = None
        g["_ws_st"] = None
        g["_ws_exp"] = None
        g["_ws_btns"] = []
        g["_ws_dlg_btns"] = []


# ================= 主循环 =================
    while running:
        _LOGIC_MOUSE[:] = to_logic(*pygame.mouse.get_pos())
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                running = False
            elif e.type == pygame.TEXTEDITING and mode == "edit" \
                    and ed.get("rename") is not None:
                # 输入法组词中的拼音(未上屏): 存缓冲画在输入框里给用户看
                ed["ime"] = e.text
            elif e.type == pygame.TEXTINPUT and mode == "edit" \
                    and ed.get("rename") is not None:
                # 改名输入态: 接收系统输入法上屏文字(中文/英文/数字都行)
                # 限 LEVEL_NAME_MAX 字符(汉字/字母都按1个算)
                if len(ed["rename"]) + len(e.text) <= LEVEL_NAME_MAX:
                    ed["rename"] += e.text
                ed["ime"] = ""                 # 上屏后清组词缓冲
            elif e.type == pygame.KEYDOWN:
                sc = e.scancode
                if mode == "edit" and ed.get("rename") is not None and \
                        sc == pygame.KSCAN_ESCAPE:
                    ed["ime"] = ""
                if mode == "menu":
                    if sc == pygame.KSCAN_RETURN or sc == pygame.KSCAN_SPACE:
                        open_select()
                elif mode == "settings":
                    if sc == pygame.KSCAN_ESCAPE:
                        mode = "menu"
                elif mode == "select":
                    if sc == pygame.KSCAN_ESCAPE:
                        mode = "menu"
                elif mode == "workshop":
                    if sc == pygame.KSCAN_ESCAPE and g.get("_ws_dlg") is None:
                        if g.get("_ws_exp") is not None:
                            g["_ws_exp"] = None      # 先退出导出选择界面
                        else:
                            mode = "menu"
                elif mode == "play":
                    if sc == pygame.KSCAN_R:
                        g["info_open"] = False
                        reset_level()
                    elif sc == pygame.KSCAN_N and g.get("over") == "win":
                        cur_level = (cur_level + 1) % len(levels)
                        set_cur_level(cur_level)
                        reset_level()
                    elif sc == pygame.KSCAN_ESCAPE:
                        g["info_open"] = False
                        open_select()
                    elif pygame.KSCAN_1 <= sc <= pygame.KSCAN_9:
                        idx = sc - pygame.KSCAN_1
                        _ls = level_shells()
                        if idx < len(_ls):
                            sel = _ls[idx]          # 数字键=本关弹序(受弹种限制)
                            swap_shell()
                elif mode == "edit":
                    if ed.get("rename") is not None:    # 改名输入态: 吃掉键盘
                        if sc == pygame.KSCAN_RETURN or sc == pygame.KSCAN_KP_ENTER:
                            lv = levels[ed.get("cur", 0)]
                            if ed["rename"].strip():
                                lv["name"] = ed["rename"].strip()[:LEVEL_NAME_MAX]
                            ed["rename"] = None
                            ed["ime"] = ""
                            save_levels(levels)
                            ed["saved"] = 90
                            pygame.key.stop_text_input()   # 退输入态, 恢复快捷键
                        elif sc == pygame.KSCAN_ESCAPE:
                            ed["rename"] = None
                            ed["ime"] = ""
                            pygame.key.stop_text_input()
                        elif sc == pygame.KSCAN_BACKSPACE:
                            # 组词中的拼音先删组词; 组词空了再删已上屏文字
                            if ed.get("ime"):
                                ed["ime"] = ed["ime"][:-1]
                            else:
                                ed["rename"] = ed["rename"][:-1]
                        # 文字(含中文输入法上屏)走TEXTINPUT事件, 不用e.unicode
                    elif sc == pygame.KSCAN_ESCAPE:
                        if ed.get("ammo_open"):
                            ed["ammo_open"] = False    # 先关弹药面板再退模式
                        else:
                            mode = "menu"
                    elif sc == pygame.KSCAN_S:
                        save_levels(levels)
                        ed["saved"] = 90
                    elif sc == pygame.KSCAN_X:
                        lv = levels[ed.get("cur", 0)]
                        lv["plates"].clear()
                        lv["pigs"].clear()
                        lv.setdefault("racks", []).clear()
                        lv.setdefault("nails", []).clear()
                    elif sc == pygame.KSCAN_1:
                        ed["tool"] = "plate"
                    elif sc == pygame.KSCAN_2:
                        ed["tool"] = "pig"
                    elif sc == pygame.KSCAN_3:
                        ed["tool"] = "rack"
                    elif sc == pygame.KSCAN_4:
                        ed["tool"] = "nail"
                    elif sc == pygame.KSCAN_5:
                        ed["tool"] = "erase"
            elif e.type in (pygame.WINDOWRESIZED, pygame.WINDOWSIZECHANGED):
                sync_window()            # 画面在绘制段按窗口尺寸等比缩放(全屏切换也走这里)
            elif e.type == pygame.MOUSEWHEEL:
                if mode == "select":           # 选关: 上下翻卡牌页
                    _rows = (len(levels) + 3) // 4
                    g["select_scroll"] = max(0, min(g.get("select_scroll", 0) - e.y,
                                                    max(0, _rows - 2)))
                elif mode == "workshop" and g.get("_ws_exp") is not None \
                        and g.get("_ws_dlg") is None:
                    _ex = g["_ws_exp"]
                    _ex["scroll"] = max(0, min(_ex.get("scroll", 0) - e.y,
                                               max(0, len(_ex["names"]) - 11)))
                elif mode == "play" and not g.get("info_open"):
                    _ls = level_shells()
                    if _ls:                        # 空舱不轮换
                        _p = _ls.index(sel) if sel in _ls else 0
                        # 滚轮方向反置; e.y=滚格数(一卡=1格, 保持原灵敏度)
                        sel = _ls[(_p - e.y) % len(_ls)]
                        swap_shell()
                elif mode == "edit":
                    _pos = to_logic(*pygame.mouse.get_pos())
                    if ed.get("ammo_open"):        # 弹药面板: 滚轮=左右栏上下滚
                        _pan = pygame.Rect(W // 2 - 320, 80, 640, 420)
                        _LZ = pygame.Rect(_pan.x + 14, _pan.y + 36, 300, _pan.h - 60)
                        _RZ = pygame.Rect(_pan.x + _pan.w - 314, _pan.y + 36,
                                          300, _pan.h - 60)
                        if _LZ.collidepoint(_pos):
                            ed["mag_scroll"] = max(0, ed.get("mag_scroll", 0) - EDIT_SCROLL * e.y)
                        elif _RZ.collidepoint(_pos):
                            ed["bay_scroll"] = max(0, ed.get("bay_scroll", 0) - EDIT_SCROLL * e.y)
                        continue
                    # 槽位行横滚(鼠标压在槽位区: 上滚左移/下滚右移)
                    if 10 <= _pos[1] <= 44:
                        ed["slot_scroll"] = max(0, min(
                            ed.get("slot_scroll", 0) - e.y,
                            max(0, len(levels) - SLOT_VISIBLE)))
                        continue
                    # 材质条横滚
                    if ed["tool"] == "plate" and 130 <= _pos[1] <= 158:
                        _n = len(ARMOR_ORDER)
                        ed["mat_scroll"] = max(0, min(ed.get("mat_scroll", 0) - e.y,
                                                      max(0, _n - 1)))
                        continue
                    # 滚轮在play选弹/编辑器调厚度半径; 编辑器先查是否点在槽位上
                    pos = _pos
                    # 关卡槽位/新建按钮
                    slot_hit = None
                    for i, sr in g.get("_ed_slots", {}).items():
                        if sr.collidepoint(pos):
                            slot_hit = i
                            break
                    new_r = g.get("_ed_new")
                    if slot_hit is not None:
                        ed["cur"] = slot_hit
                        set_cur_level(slot_hit)   # 与play的cur_level同步
                    elif new_r and new_r.collidepoint(pos):
                        levels.append(empty_level())
                        save_levels(levels)
                        ed["cur"] = len(levels) - 1
                        set_cur_level(len(levels) - 1)
                        ed["slot_scroll"] = max(0, len(levels) - SLOT_VISIBLE)
                    elif pos[1] < 60 or pos[1] > GROUND:
                        pass                     # 顶部按钮区/地面下不画板
                    elif ed["tool"] == "plate":
                        # 等效厚度调节(用户口径, 所有装甲无上限):
                        # 上滚且>=20 → +10; 上滚且<20 → +1; 下滚反之
                        d_ = 10 if ed["T"] >= 20 else 1
                        ed["T"] = max(1, ed["T"] + (d_ if e.y > 0 else -d_))
                    elif ed["tool"] == "rack":
                        # 装药量调节(与装甲厚度同款分段策略):
                        # >1kg每1kg / >200g每100g / >20g每10g / <20g每1g
                        d_ = Rack.step_g(ed["charge_g"])
                        ed["charge_g"] = max(1.0, ed["charge_g"] + (d_ if e.y > 0 else -d_))
                    else:
                        ed["r"] = max(10, min(30, ed["r"] + (2 if e.y > 0 else -2)))
            elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                pos = to_logic(*e.pos)
                # 右下角BGM音符开关(全模式常驻可用)
                if bgm_btn().collidepoint(pos):
                    g["bgm_on"] = not g.get("bgm_on", True)
                    if not g["bgm_on"]:
                        pygame.mixer.music.stop()
                    continue
                # 左下角返回按钮(全模式常驻, 相当于ESC)
                if back_btn().collidepoint(pos):
                    if mode == "select" or mode == "settings":
                        mode = "menu"
                    elif mode == "workshop":
                        if g.get("_ws_dlg") is None:   # 弹窗开着时不退出工坊
                            if g.get("_ws_exp") is not None:
                                g["_ws_exp"] = None    # 返回按钮: 先退出导出选择界面
                            else:
                                mode = "menu"
                    elif mode == "play":
                        g["info_open"] = False
                        open_select()
                    elif mode == "edit":
                        if ed.get("rename") is not None:
                            ed["rename"] = None
                            ed["ime"] = ""
                            pygame.key.stop_text_input()
                        elif ed.get("ammo_open"):
                            ed["ammo_open"] = False
                        else:
                            mode = "menu"
                    continue
                if mode == "menu":
                    btns = g.get("_menu_btns", [])
                    if len(btns) > 1:
                        if btns[0].collidepoint(pos):
                            open_select()
                        elif btns[1].collidepoint(pos):
                            ws_open()
                            mode = "workshop"
                        elif len(btns) > 2 and btns[2].collidepoint(pos):
                            mode = "edit"
                            ed.setdefault("cur", 0)
                        elif len(btns) > 3 and btns[3].collidepoint(pos):
                            mode = "settings"
                            g["_set_open"] = None
                elif mode == "workshop":
                    if g.get("_ws_dlg") is not None:
                        # 重复条目弹窗: 只响应弹窗上的两个按钮
                        _db = g.get("_ws_dlg_btns", [])
                        if len(_db) >= 2:
                            if _db[0].collidepoint(pos):
                                ws_decide(True)
                            elif _db[1].collidepoint(pos):
                                ws_decide(False)
                    elif g.get("_ws_exp") is not None:
                        # 导出选择界面: 条目行点击=勾选/取消; 按钮=全选/全不选/反选/确认导出/返回
                        _ex = g["_ws_exp"]
                        _hit = False
                        for _ri, _rr in enumerate(_ex.get("rows", [])):
                            if _rr.collidepoint(pos):
                                _nm = _ex["names"][_ex.get("scroll", 0) + _ri]
                                if _nm in _ex["sel"]:
                                    _ex["sel"].discard(_nm)
                                else:
                                    _ex["sel"].add(_nm)
                                ws_set_msg("")
                                _hit = True
                                break
                        if not _hit:
                            _eb = _ex.get("btns", {})
                            _all = set(_ex["names"])
                            if "all" in _eb and _eb["all"].collidepoint(pos):
                                _ex["sel"] = set(_all)
                                ws_set_msg("")
                            elif "none" in _eb and _eb["none"].collidepoint(pos):
                                _ex["sel"] = set()
                                ws_set_msg("")
                            elif "inv" in _eb and _eb["inv"].collidepoint(pos):
                                _ex["sel"] = _all - _ex["sel"]
                                ws_set_msg("")
                            elif "ok" in _eb and _eb["ok"].collidepoint(pos):
                                ws_export_commit()
                            elif "back" in _eb and _eb["back"].collidepoint(pos):
                                g["_ws_exp"] = None
                                ws_set_msg("")
                    else:
                        _wb = g.get("_ws_btns", [])
                        if len(_wb) >= 6:
                            if _wb[0].collidepoint(pos):
                                ws_do_import("shells")
                            elif _wb[1].collidepoint(pos):
                                ws_do_export("shells")
                            elif _wb[2].collidepoint(pos):
                                ws_do_import("armors")
                            elif _wb[3].collidepoint(pos):
                                ws_do_export("armors")
                            elif _wb[4].collidepoint(pos):
                                ws_set_msg(tr("workshop.levels_soon"))
                            elif _wb[5].collidepoint(pos):
                                ws_set_msg(tr("workshop.levels_soon"))
                elif mode == "settings":
                    _dds = g.get("_set_dds", {})
                    _opened = g.get("_set_open")
                    _hit = None
                    if _opened in _dds:
                        for _oi, _or in g.get("_set_opt_rects", {}).items():
                            if _or.collidepoint(pos):
                                _hit = _oi
                                break
                    if _hit is not None:
                        _vals = _dds[_opened].get("values", [])
                        if 0 <= _hit < len(_vals):
                            if _opened == "lang":
                                settings["lang"] = _vals[_hit]
                                set_ui_lang(settings["lang"])
                                pygame.display.set_caption(tr("window.title"))
                            elif _opened == "crew":
                                settings["crew_lang"] = _vals[_hit]
                                g["crew_lang"] = settings["crew_lang"]
                            save_settings(settings)
                        g["_set_open"] = None
                    else:
                        # 收起已展开的项; 若点中另一个下拉框则直接切换为展开它
                        _now = None
                        for _dk, _di in _dds.items():
                            if _di["rect"].collidepoint(pos):
                                _now = _dk
                                break
                        g["_set_open"] = _now
                elif mode == "select":
                    rects = g.get("_select_rects", {})
                    picked = None
                    for i, r_ in rects.items():
                        if r_.collidepoint(pos):
                            picked = i
                            break
                    if picked is not None:
                        cur_level = picked
                        set_cur_level(picked)
                        mode = "play"
                        reset_level()
                elif mode == "play":
                    # 结算画面下部按钮: 退出 / 重试本关 / 下一关(仅胜利)
                    if g.get("over"):
                        _hit_end = None
                        for _txt, _r in end_btn_rects(g["over"]):
                            if _r.collidepoint(pos):
                                _hit_end = _txt
                                break
                        if _hit_end == "退出":
                            g["info_open"] = False
                            open_select()
                            continue
                        elif _hit_end == "重试本关":
                            g["info_open"] = False
                            reset_level()
                            continue
                        elif _hit_end == "下一关":
                            cur_level = (cur_level + 1) % len(levels)
                            set_cur_level(cur_level)
                            reset_level()
                            continue
                    if g.get("info_open"):
                        g["info_open"] = False
                    elif big_rect().collidepoint(pos):
                        g["info_open"] = True
                    else:
                        hit_mini = False
                        _mrects, _lo = mini_rects()
                        _ls = level_shells()
                        for j, r_ in enumerate(_mrects):
                            if r_.collidepoint(pos):
                                _gi = _ls[min(_lo + j, len(_ls) - 1)]  # 可视格→允许列表→全局索引
                                if _gi != sel:
                                    sel = _gi
                                    swap_shell()
                                hit_mini = True
                                break
                        if not hit_mini:
                            b = g["shell"]
                            if b.state == "ready" and math.dist(pos, (b.x, b.y)) < 60:
                                b.state, g["aim"] = "aim", pos
                            elif b.state == "fly" and b.d.get("top_attack"):
                                # ATGM再次点击: 指令起爆, *75-105°向下扇形(水平坐标系)
                                explode(b.x, b.y, b.d,
                                        jet_n=max(0, int(b.d.get("jet_n", 1))))
                                b.state = "done"
                elif mode == "edit":
                    if ed.get("rename") is not None:    # 改名输入态: 点击输入框外=确认
                        _ib = pygame.Rect(W // 2 - 180, 60, 360, 34)
                        if not _ib.collidepoint(pos):
                            lv = levels[ed.get("cur", 0)]
                            if ed["rename"].strip():
                                lv["name"] = ed["rename"].strip()[:LEVEL_NAME_MAX]
                            ed["rename"] = None
                            ed["ime"] = ""
                            save_levels(levels)
                            ed["saved"] = 90
                            pygame.key.stop_text_input()
                        continue
                    # 厚度换算滑条: 点轨道/滑块 → 进入拖动, 立即按点击y设值
                    if (abs(pos[0] - MM2PX_SLIDER_X) <= MM2PX_SLIDER_R + 6 and
                            MM2PX_SLIDER_TOP - MM2PX_SLIDER_R - 4 <= pos[1] <=
                            MM2PX_SLIDER_BOT + MM2PX_SLIDER_R + 4):
                        _lv = levels[ed.get("cur", 0)]
                        _frac = (MM2PX_SLIDER_BOT - pos[1]) / (MM2PX_SLIDER_BOT - MM2PX_SLIDER_TOP)
                        _frac = max(0.0, min(1.0, _frac))
                        _lv["mm2px"] = round(MM2PX_MIN + _frac * (MM2PX_MAX - MM2PX_MIN), 3)
                        ed["mm2px_drag"] = True
                        continue
                    # 改名/删关/弹药按钮
                    if ed.get("ammo_open"):         # 弹药面板: 左点=加弹, 右点=删弹
                        _lv = levels[ed.get("cur", 0)]
                        _bay = list(_lv.get("bay") or [])
                        for _mi, _row in g.get("_ed_mag_rows", {}).items():
                            if _row.collidepoint(pos):
                                _bay.insert(min(len(_bay), _mi), SHELLS[_mi]["name"])
                                _lv["bay"] = _bay
                                save_levels(levels)
                                ed["saved"] = 90
                                break
                        else:
                            for _bi, _cell in g.get("_ed_bay_rows", {}).items():
                                if _cell.collidepoint(pos) and 0 <= _bi < len(_bay):
                                    _bay.pop(_bi)
                                    _lv["bay"] = _bay
                                    save_levels(levels)
                                    ed["saved"] = 90
                                    break
                        continue
                    if g.get("_ed_ammo") and g["_ed_ammo"].collidepoint(pos):
                        ed["ammo_open"] = not ed.get("ammo_open")
                        ed.pop("ammo_drag", None)
                        continue
                    if g.get("_ed_rename") and g["_ed_rename"].collidepoint(pos):
                        ed["rename"] = lv_name_safe(levels, ed.get("cur", 0))[:LEVEL_NAME_MAX]
                        ed["ime"] = ""               # 清组词缓冲
                        pygame.key.start_text_input()   # 开输入法: 改名可打中文
                        continue
                    if g.get("_ed_del") and g["_ed_del"].collidepoint(pos) and len(levels) > 1:
                        cur_i = ed.get("cur", 0)
                        levels.pop(cur_i)
                        ed["cur"] = min(cur_i, len(levels) - 1)
                        set_cur_level(min(cur_i, len(levels) - 1))
                        save_levels(levels)
                        ed["saved"] = 90
                        continue
                    # 工具栏按钮(与绘制处 Rect(10+i*110, 80, 100, 28) 一致)
                    tool_hit = None
                    for i, key in enumerate(("plate", "pig", "rack", "nail", "erase")):
                        if pygame.Rect(10 + i * 110, 80, 100, 28).collidepoint(pos):
                            tool_hit = key
                            break
                    if tool_hit is not None:
                        ed["tool"] = tool_hit
                    else:
                        # 材质选择条(横向滚动后按可视矩形命中)
                        mat_hit = False
                        if ed["tool"] == "plate" and 130 <= pos[1] <= 156:
                            for _mi, _mr in g.get("_ed_mats", {}).items():
                                if _mr.collidepoint(pos):
                                    ed["arn"] = _mi
                                    mat_hit = True
                                    break
                        if mat_hit:
                            pass
                        else:
                            # 关卡槽位/新建按钮
                            slot_hit = None
                            for _si, _sr in g.get("_ed_slots", {}).items():
                                if _sr.collidepoint(pos):
                                    slot_hit = _si
                                    break
                            new_r = g.get("_ed_new")
                            if slot_hit is not None:
                                ed["cur"] = slot_hit
                                set_cur_level(slot_hit)
                            elif new_r and new_r.collidepoint(pos):
                                levels.append(empty_level())
                                save_levels(levels)
                                ed["cur"] = len(levels) - 1
                                set_cur_level(len(levels) - 1)
                                ed["slot_scroll"] = max(0, len(levels) - SLOT_VISIBLE)
                            elif pos[1] < 76 or pos[1] > GROUND:
                                pass             # 顶部按钮区/地面下不画板
                            elif ed["tool"] == "plate":
                                if ARMOR_ORDER[ed.get("arn", 0)] == "爆反":
                                    # 爆反: 点击吸附贴附(贴装甲板平行/贴BVVD头切向), 无上限
                                    lv = levels[ed.get("cur", 0)]
                                    if True:
                                        # 鼠标屏幕坐标→关卡900坐标系再吸附; 存储时平移回
                                        lpx, lpy = pos[0] - RES_X, pos[1] - RES_Y
                                        lvps = [dict(p, cx=p["cx"] - RES_X, cy=p["cy"] - RES_Y)
                                                for p in lv["plates"]]
                                        lvpg = [dict(q, x=q["x"] - RES_X,
                                                     y=(q["y"] - RES_Y) if q.get("y") is not None else None)
                                                for q in lv["pigs"]]
                                        snap = era_snap((lpx, lpy), lvps, lvpg,
                                                        ARMOR_ORDER[ed.get("arn", 0)],
                                                        ed["T"], level_mm2px(lv))
                                        if snap is not None:
                                            lv["plates"].append(dict(snap, cx=snap["cx"] + RES_X,
                                                                     cy=snap["cy"] + RES_Y))
                                else:
                                    # 钢板类: 拖拽画板(坐标存关卡900坐标系, 减平移)
                                    ed["drag"] = (pos[0] - RES_X, pos[1] - RES_Y,
                                                  pos[0] - RES_X, pos[1] - RES_Y)
                            elif ed["tool"] == "pig":
                                lv = levels[ed.get("cur", 0)]
                                lv["pigs"].append(dict(x=pos[0] - RES_X,
                                                       y=pos[1] - RES_Y, r=ed["r"]))
                            elif ed["tool"] == "rack":
                                # 弹药架: 拉斜对角放置(与装甲同款拖拽, 拖出方形)
                                ed["drag"] = (pos[0] - RES_X, pos[1] - RES_Y,
                                              pos[0] - RES_X, pos[1] - RES_Y)
                            elif ed["tool"] == "nail":
                                # 钉子: 点击放一个固定点(只钉装甲板/弹药架, 对BVVD无效)
                                lv = levels[ed.get("cur", 0)]
                                lv.setdefault("nails", []).append(
                                    dict(x=pos[0] - RES_X, y=pos[1] - RES_Y))
                            elif ed["tool"] == "erase":
                                lv = levels[ed.get("cur", 0)]
                                # 删除命中: 鼠标→关卡坐标系再判
                                epx, epy = pos[0] - RES_X, pos[1] - RES_Y
                                # 钉子优先(小目标, 压在板上时先删钉子)
                                for nl in lv.get("nails", [])[:]:
                                    if math.dist((epx, epy), (nl["x"], nl["y"])) <= 12:
                                        lv["nails"].remove(nl)
                                        break
                                else:
                                    for q in lv["pigs"][:]:
                                        if math.dist((epx, epy),
                                                     (q["x"], q.get("y", GROUND - q["r"] - RES_Y))) < q["r"] + 10:
                                            lv["pigs"].remove(q)
                                            break
                                    else:
                                        for rk in lv.get("racks", [])[:]:
                                            if rack_point_hit(rk, epx, epy):
                                                lv["racks"].remove(rk)
                                                break
                                        else:
                                            for p in lv["plates"][:]:
                                                if plate_point_hit(p, epx, epy,
                                                                   mm2px=level_mm2px(lv)):
                                                    lv["plates"].remove(p)
                                                    break
            elif e.type == pygame.MOUSEMOTION:
                if mode == "play":
                    b = g.get("shell")
                    if b and b.state == "aim":
                        mpx, mpy = to_logic(*e.pos)
                        dx, dy = mpx - ANCHOR[0], mpy - ANCHOR[1]
                        d = math.hypot(dx, dy) or 1
                        k = min(d, MAX_DRAG) / d
                        b.x, b.y = ANCHOR[0] + dx * k, ANCHOR[1] + dy * k
                elif mode == "edit" and ed.get("mm2px_drag"):
                    mpx, mpy = to_logic(*e.pos)
                    _lv = levels[ed.get("cur", 0)]
                    _frac = (MM2PX_SLIDER_BOT - mpy) / (MM2PX_SLIDER_BOT - MM2PX_SLIDER_TOP)
                    _frac = max(0.0, min(1.0, _frac))
                    _lv["mm2px"] = round(MM2PX_MIN + _frac * (MM2PX_MAX - MM2PX_MIN), 3)
                elif mode == "edit" and ed.get("drag"):
                    if len(ed["drag"]) == 4:
                        mpx, mpy = to_logic(*e.pos)     # 窗口坐标→画布坐标(1:1)
                        ed["drag"] = (ed["drag"][0], ed["drag"][1],
                                      mpx - RES_X, mpy - RES_Y)
            elif e.type == pygame.MOUSEBUTTONUP and e.button == 1:
                if mode == "play":
                    b = g["shell"]
                    if b.state == "aim":
                        dx, dy = ANCHOR[0] - b.x, ANCHOR[1] - b.y
                        if math.hypot(dx, dy) > 10:
                            g["ammo"][b.d["name"]] = max(0, g["ammo"].get(b.d["name"], 0) - 1)
                            b.launch(dx * POWER_BASE, dy * POWER_BASE)
                            launch_fx()
                        else:
                            b.x, b.y = ANCHOR
                            b.state = "ready"
                        g["aim"] = None
                elif mode == "edit" and ed.get("mm2px_drag"):
                    ed["mm2px_drag"] = False
                    save_levels(levels)
                    ed["saved"] = 90
                elif mode == "edit" and ed.get("drag"):
                    if len(ed["drag"]) < 4:
                        ed["drag"] = None
                        continue
                    x0, y0, x1, y1 = ed["drag"]
                    ed["drag"] = None
                    if math.hypot(x1 - x0, y1 - y0) > 20:
                        lv = levels[ed.get("cur", 0)]
                        if ed["tool"] == "rack":
                            # 弹药架: 起点-终点连线为对角线画长方形(宽=|dx|,高=|dy|),
                            # 装药量仍由滚轮单独控制
                            lv.setdefault("racks", []).append(
                                dict(cx=round((x0 + x1) / 2, 1),
                                     cy=round((y0 + y1) / 2, 1),
                                     charge_g=ed["charge_g"],
                                     size=round(abs(x1 - x0), 1),
                                     size_h=round(abs(y1 - y0), 1)))
                        else:
                            lv["plates"].append(dict(cx=(x0 + x1) / 2, cy=(y0 + y1) / 2,
                                                     ln=math.hypot(x1 - x0, y1 - y0) + 8,
                                                     t=ed["T"],
                                                     ang=math.degrees(math.atan2(y1 - y0, x1 - x0)) % 180 - 180,
                                                     arn=ARMOR_ORDER[ed.get("arn", 0)]))

        # ================= 模式更新与绘制 =================
        screen.fill(SKY)
        # 编辑器弹药面板悬停计时: 鼠标压左栏某弹种≥2秒 → 记住该弹(松开/移动即清)
        if mode == "edit" and ed.get("ammo_open"):
            _mp = _LOGIC_MOUSE
            _hov_row = None
            for _mi, _row in g.get("_ed_mag_rows", {}).items():
                if _row.collidepoint(_mp):
                    _hov_row = _mi
                    break
            if _hov_row is None or _hov_row != ed.get("hover_mi"):
                ed["hover_mi"], ed["hover_t0"] = _hov_row, pygame.time.get_ticks()
            elif _hov_row is not None and \
                    pygame.time.get_ticks() - ed["hover_t0"] >= 2000:
                ed["hover_show"] = _hov_row      # 停满2秒: 弹出信息
            if _hov_row is None:
                ed.pop("hover_show", None)

        if mode == "menu":
            t1 = fit_surf(tr("menu.title"), big, 50, 860, BLACK, True)
            screen.blit(t1, t1.get_rect(center=(W // 2, 165)))
            btns = [pygame.Rect(W // 2 - 130, 250, 260, 54),
                    pygame.Rect(W // 2 - 130, 315, 260, 54),
                    pygame.Rect(W // 2 - 130, 380, 260, 54),
                    pygame.Rect(W // 2 - 130, 445, 260, 54)]
            for r_, _key, col in zip(btns, ("menu.start", "menu.workshop",
                                            "menu.editor", "menu.settings"),
                                     (YELLOW, (190, 235, 190), (170, 220, 250),
                                      (220, 220, 220))):
                pygame.draw.rect(screen, col, r_, border_radius=10)
                pygame.draw.rect(screen, BLACK, r_, 3, border_radius=10)
                if _key == "menu.settings":
                    # 设置按钮左侧加小齿轮, 文字和齿轮作为一组居中。
                    _gr, _gap = 10, 8
                    tt = fit_surf(tr(_key), mid, 22,
                                  r_.w - 24 - (_gr * 2 + _gap), BLACK, True)
                    _tw = _gr * 2 + _gap + tt.get_width()
                    _gx = r_.centerx - _tw // 2 + _gr
                    _draw_gear_icon(screen, _gx, r_.centery, _gr, BLACK, col)
                    screen.blit(tt, tt.get_rect(midleft=(_gx + _gr + _gap, r_.centery)))
                else:
                    tt = fit_surf(tr(_key), mid, 22, r_.w - 24, BLACK, True)
                    screen.blit(tt, tt.get_rect(center=r_.center))
            g["_menu_btns"] = btns

        elif mode == "workshop":
            _ex = g.get("_ws_exp")
            if _ex is not None and g.get("_ws_dlg") is None:
                # ---- 导出选择界面: 勾选要导出的条目 ----
                _names = _ex["names"]
                _sel = _ex["sel"]
                _kind = _ex["kind"]
                _t = fit_surf(tr("workshop.sel_title_" + _kind), big, 30, 820, BLACK, True)
                screen.blit(_t, _t.get_rect(center=(W // 2, 48)))
                _ct = fit_surf(tr("workshop.sel_count").format(
                    n=len(_sel), t=len(_names)), font, 18, 600, (60, 60, 60))
                screen.blit(_ct, _ct.get_rect(center=(W // 2, 88)))
                # 顶部三个小按钮: 全选 / 全不选 / 反选
                _eb = {}
                for _bi, (_bk, _bkey) in enumerate((("all", "workshop.sel_all"),
                                                    ("none", "workshop.sel_none"),
                                                    ("inv", "workshop.sel_invert"))):
                    _br = pygame.Rect(W // 2 - 235 + _bi * 160, 104, 150, 36)
                    pygame.draw.rect(screen, (225, 235, 250), _br, border_radius=8)
                    pygame.draw.rect(screen, BLACK, _br, 2, border_radius=8)
                    _bt = fit_surf(tr(_bkey), mid, 17, _br.w - 12, BLACK, True)
                    screen.blit(_bt, _bt.get_rect(center=_br.center))
                    _eb[_bk] = _br
                # 条目列表(11 行一屏, 滚轮滚动)
                _list_r = pygame.Rect(W // 2 - 300, 152, 600, 352)
                pygame.draw.rect(screen, PANEL, _list_r, border_radius=10)
                pygame.draw.rect(screen, BLACK, _list_r, 2, border_radius=10)
                _sc = max(0, min(_ex.get("scroll", 0), max(0, len(_names) - 11)))
                _ex["scroll"] = _sc
                _rows = []
                for _ri in range(min(11, len(_names) - _sc)):
                    _nm = _names[_sc + _ri]
                    _on = _nm in _sel
                    _rr = pygame.Rect(_list_r.x + 8, _list_r.y + 8 + _ri * 30,
                                      _list_r.w - 28, 28)
                    pygame.draw.rect(screen, (255, 250, 205) if _on else (250, 250, 250),
                                     _rr, border_radius=6)
                    _cb = pygame.Rect(_rr.x + 8, _rr.y + 5, 18, 18)
                    pygame.draw.rect(screen, YELLOW if _on else (255, 255, 255),
                                     _cb, border_radius=4)
                    pygame.draw.rect(screen, BLACK, _cb, 2, border_radius=4)
                    if _on:
                        pygame.draw.lines(screen, BLACK, False,
                                          [(_cb.x + 4, _cb.y + 9), (_cb.x + 8, _cb.y + 13),
                                           (_cb.x + 14, _cb.y + 5)], 2)
                    _nt = fit_surf(_nm, font, 18, _rr.w - 50, BLACK)
                    screen.blit(_nt, _nt.get_rect(midleft=(_rr.x + 34, _rr.centery)))
                    _rows.append(_rr)
                _ex["rows"] = _rows
                # 滚动条
                if len(_names) > 11:
                    _tr = pygame.Rect(_list_r.right - 14, _list_r.y + 8, 6, _list_r.h - 16)
                    pygame.draw.rect(screen, (210, 210, 210), _tr, border_radius=3)
                    _th_h = max(24, int(_tr.h * 11 / len(_names)))
                    _th_y = _tr.y + int((_tr.h - _th_h) * _sc / max(1, len(_names) - 11))
                    pygame.draw.rect(screen, (110, 110, 110),
                                     pygame.Rect(_tr.x, _th_y, _tr.w, _th_h), border_radius=3)
                # 底部: 确认导出 / 返回
                _okr = pygame.Rect(W // 2 - 230, 516, 200, 44)
                _bkr = pygame.Rect(W // 2 + 30, 516, 160, 44)
                for _br2, _bk2, _bkey2, _col2 in ((_okr, "ok", "workshop.sel_confirm", YELLOW),
                                                  (_bkr, "back", "workshop.sel_back", (220, 220, 220))):
                    pygame.draw.rect(screen, _col2, _br2, border_radius=10)
                    pygame.draw.rect(screen, BLACK, _br2, 3, border_radius=10)
                    _bt2 = fit_surf(tr(_bkey2), mid, 20, _br2.w - 16,
                                    BLACK, True)
                    screen.blit(_bt2, _bt2.get_rect(center=_br2.center))
                    _eb[_bk2] = _br2
                _ex["btns"] = _eb
                if g.get("_ws_msg"):
                    _msg = fit_surf(g["_ws_msg"], font, 16, 560, C_RED)
                    screen.blit(_msg, _msg.get_rect(center=(W // 2, 582)))
                else:
                    _hint = fit_surf(tr("workshop.sel_hint"), small, 14, 760, (90, 90, 90))
                    screen.blit(_hint, _hint.get_rect(center=(W // 2, 582)))
            else:
                t1 = fit_surf(tr("workshop.title"), big, 50, 860, BLACK, True)
                screen.blit(t1, t1.get_rect(center=(W // 2, 80)))
                # 6个按钮: 2列×3行 (导入炮弹|导出炮弹 / 导入装甲|导出装甲 / 导入关卡|导出关卡)
                _ws_keys = (("workshop.import_shells", "workshop.export_shells"),
                            ("workshop.import_armors", "workshop.export_armors"),
                            ("workshop.import_levels", "workshop.export_levels"))
                _ws_cols = ((230, 235, 250), (250, 235, 190))
                _wb = []
                for _ri, _pair in enumerate(_ws_keys):
                    for _ci, _key in enumerate(_pair):
                        _wr = pygame.Rect(W // 2 - 290 + _ci * 300, 150 + _ri * 92, 280, 66)
                        _wcol = _ws_cols[_ci] if _ri < 2 else (225, 225, 225)
                        pygame.draw.rect(screen, _wcol, _wr, border_radius=12)
                        pygame.draw.rect(screen, BLACK, _wr, 3, border_radius=12)
                        _wt = fit_surf(tr(_key), mid, 22, _wr.w - 24, BLACK, True)
                        screen.blit(_wt, _wt.get_rect(center=_wr.center))
                        _wb.append(_wr)
                g["_ws_btns"] = _wb
                _hint = fit_surf(tr("workshop.back_hint"), small, 14, 760, (90, 90, 90))
                screen.blit(_hint, _hint.get_rect(center=(W // 2, 470)))
                if g.get("_ws_msg"):
                    _msg = fit_surf(g["_ws_msg"], font, 18, 760, BLACK)
                    screen.blit(_msg, _msg.get_rect(center=(W // 2, 510)))
            # 重复条目弹窗(覆盖 / 停止导入这一个)
            if g.get("_ws_dlg") is not None:
                _dim = pygame.Surface((W, H), pygame.SRCALPHA)
                _dim.fill((0, 0, 0, 140))
                screen.blit(_dim, (0, 0))
                _pr = pygame.Rect(W // 2 - 250, 190, 500, 220)
                pygame.draw.rect(screen, PANEL, _pr, border_radius=14)
                pygame.draw.rect(screen, BLACK, _pr, 3, border_radius=14)
                _dt = fit_surf(tr("workshop.dlg_title"), mid, 22, _pr.w - 40, C_RED, True)
                screen.blit(_dt, _dt.get_rect(center=(_pr.centerx, _pr.y + 42)))
                _dm = fit_surf(tr("workshop.dlg_msg").format(name=g["_ws_dlg"]),
                               font, 18, _pr.w - 50, BLACK)
                screen.blit(_dm, _dm.get_rect(center=(_pr.centerx, _pr.y + 100)))
                _db = [pygame.Rect(_pr.centerx - 210, _pr.y + 145, 190, 50),
                       pygame.Rect(_pr.centerx + 20, _pr.y + 145, 190, 50)]
                for _dr, _dk, _dc in zip(_db, ("workshop.dlg_overwrite", "workshop.dlg_skip"),
                                         (YELLOW, (220, 220, 220))):
                    pygame.draw.rect(screen, _dc, _dr, border_radius=10)
                    pygame.draw.rect(screen, BLACK, _dr, 3, border_radius=10)
                    _dtx = fit_surf(tr(_dk), mid, 20, _dr.w - 16, BLACK, True)
                    screen.blit(_dtx, _dtx.get_rect(center=_dr.center))
                g["_ws_dlg_btns"] = _db

        elif mode == "settings":
            t1 = fit_surf(tr("settings.title"), big, 50, 860, BLACK, True)
            screen.blit(t1, t1.get_rect(center=(W // 2, 90)))
            _langs = crew_langs()
            # 语言选项直接取 UI_TEXT 的列名(按表中顺序), 加一列就自动多一个选项。
            _rows = [
                # “/language” 是写死的提示后缀, 不放进 UI_TEXT 语言包。
                ("lang", tr("settings.language") + "/language", list(UI_TEXT),
                 settings.get("lang", default_ui_lang()), 142),
                ("crew", tr("settings.crew_voice"), list(_langs),
                 settings.get("crew_lang", _langs[0] if _langs else ""), 214),
            ]
            g["_set_dds"] = {}
            for _key, _label, _vals, _cur, _yy in _rows:
                _dd = pygame.Rect(W // 2 - 20, _yy, 220, 40)
                _lbl = fit_surf(_label, mid, 22, _dd.x - 30, BLACK, True)
                screen.blit(_lbl, (_dd.x - 20 - _lbl.get_width(),
                                   _dd.centery - _lbl.get_height() // 2))
                pygame.draw.rect(screen, PANEL, _dd, border_radius=6)
                pygame.draw.rect(screen, BLACK, _dd, 2, border_radius=6)
                _shown = _cur if _cur in _vals else (_vals[0] if _vals else "")
                _shown_s = fit_surf(_shown, mid, 22, _dd.w - 40, BLACK, True)
                screen.blit(_shown_s, (_dd.x + 12, _dd.centery - _shown_s.get_height() // 2))
                # 下拉箭头
                _ax, _ay = _dd.right - 22, _dd.centery
                pygame.draw.polygon(screen, BLACK, [(_ax - 7, _ay - 4), (_ax + 7, _ay - 4),
                                                    (_ax, _ay + 5)])
                g["_set_dds"][_key] = {"rect": _dd, "values": list(_vals), "cur": _cur}
            # 展开的选项最后画, 盖在下面一行之上
            _opened = g.get("_set_open")
            g["_set_opt_rects"] = {}
            if _opened in g["_set_dds"]:
                _info = g["_set_dds"][_opened]
                _dd = _info["rect"]
                _oy = _dd.bottom + 4
                for _li, _lg in enumerate(_info["values"]):
                    _or = pygame.Rect(_dd.x, _oy + _li * 38, _dd.w, 36)
                    pygame.draw.rect(screen, YELLOW if _lg == _info["cur"] else (245, 245, 245),
                                     _or, border_radius=5)
                    pygame.draw.rect(screen, BLACK, _or, 1, border_radius=5)
                    _ot = fit_surf(_lg, font, 18, _or.w - 24, BLACK, False)
                    screen.blit(_ot, (_or.x + 12, _or.y + 8))
                    g["_set_opt_rects"][_li] = _or
            tip = fit_surf(tr("settings.back_hint"), small, 14, 860, (90, 90, 90))
            screen.blit(tip, tip.get_rect(center=(W // 2, H - 30)))

        elif mode == "select":
            t1 = fit_surf(tr("select.title"), big, 50, 860, BLACK, True)
            screen.blit(t1, t1.get_rect(center=(W // 2, 80)))
            # 关卡卡牌(用户口径: 只写"1.名字", 不写详情/点击开始; 无新建按钮)。
            # 标题下方放固定大小的圆角预览框, 实时按关卡几何绘制缩略图。
            # 超过一屏可上下滚动(select_scroll=顶部可见卡号)
            # 预览框: 标题下方固定大小圆角框, 内放实时关卡缩略图(顶部裁1/5,
            # 框高按可见世界 900×(600×4/5) 同比例, 画面铺满不拉伸)
            _th_w = 190 - 20
            _th_h = round(_th_w * (H * (1.0 - THUMB_CROP_TOP)) / W)
            cols, card_w, card_h = 4, 190, 44 + _th_h + 10
            rows = (len(levels) + cols - 1) // cols
            _max_off = max(0, rows - 2)                 # 最多显示2行
            _sel_scroll = min(g.get("select_scroll", 0), _max_off)
            g["_select_rects"] = {}
            for i, lv in enumerate(levels):
                row = i // cols - _sel_scroll
                if row < 0 or row > 1:
                    continue
                cx = W // 2 + (i % cols - (cols - 1) / 2) * (card_w + 20)
                cy = 200 + row * (card_h + 24)
                r_ = pygame.Rect(cx - card_w / 2, cy, card_w, card_h)
                pygame.draw.rect(screen, YELLOW if i == cur_level else PANEL, r_, border_radius=10)
                pygame.draw.rect(screen, BLACK, r_, 3, border_radius=10)
                tt = fit_surf(f"{i + 1}.{lv.get('name', '?')}", mid, 22,
                              card_w - 24, BLACK, True)
                screen.blit(tt, (r_.x + 12, r_.y + 12))
                # 预览框: 标题下方固定大小圆角方形, 内放实时关卡缩略图
                th_rect = pygame.Rect(r_.x + 10, r_.y + 44, _th_w, _th_h)
                th = level_thumb(lv, th_rect.w, th_rect.h, 6)
                screen.blit(th, th_rect.topleft)
                pygame.draw.rect(screen, BLACK, th_rect, 2, border_radius=6)
                g["_select_rects"][i] = r_
            if _max_off > 0:                            # 滚动条(右侧细条)
                _sb = max(20, int(2 * (card_h + 24) * 2 / (rows * (card_h + 24))))
                _sy = 200 + int((2 * (card_h + 24) - _sb) *
                                (_sel_scroll / _max_off))
                pygame.draw.rect(screen, (150, 150, 150), (W - 14, _sy, 4, _sb))
            tip = fit_surf(tr("select.hint"), small, 14, 860, (90, 90, 90))
            screen.blit(tip, tip.get_rect(center=(W // 2, H - 30)))

        elif mode == "play":
            handle_play(screen, g, font, small, mid, big, SPRITES, MINI, BIG_ICON,
                        DETAIL_TOP, mini_rects, big_rect, reset_level, swap_shell,
                        explode, hit_plate, add_float, lambda: levels,
                        set_cur_level)

        elif mode == "edit":
            lv = levels[ed.get("cur", 0)]
            # 网格背景
            for gx in range(0, W, 60):
                for gy in range(0, GROUND, 60):
                    pygame.draw.circle(screen, GRID, (gx, gy), 2)
            pygame.draw.rect(screen, BROWN, (0, GROUND, W, H - GROUND))
            # 发射架(与作战同款几何, 虚线绘制): 两条斜线 (ANCHOR±12, GROUND)→ANCHOR
            for _lx0, _ly0, _lx1, _ly1 in (
                    (ANCHOR[0] - 12, GROUND, ANCHOR[0], ANCHOR[1]),
                    (ANCHOR[0] + 12, GROUND, ANCHOR[0], ANCHOR[1])):
                _dash_line(screen, BLACK, (_lx0, _ly0), (_lx1, _ly1), 5, 8, 6)
            # 现有弹药架先画在最底层, 后续装甲与BVVD覆盖其上。
            for rk in lv.get("racks", []):
                Rack(rk["cx"] + RES_X, rk["cy"] + RES_Y,
                     rk.get("charge_g", 200.0), rk.get("size"),
                     rk.get("size_h")).draw(screen)
            # 现有板/BVVD(用游戏同款绘制; 关卡900坐标→屏幕平移+RES_X/RES_Y)
            tmp_plates = [Plate(p["cx"] + RES_X, p["cy"] + RES_Y, p["ln"], p["t"],
                                p.get("ang", 0), p.get("arn", "轧压均质"), p.get("eq"),
                                level_mm2px(lv))
                          for p in lv["plates"]]
            emx, emy = _LOGIC_MOUSE
            hover_i = -1
            if ed["tool"] == "erase":
                for i, p in enumerate(lv["plates"]):
                    if plate_point_hit(p, emx - RES_X, emy - RES_Y,
                                       mm2px=level_mm2px(lv)):
                        hover_i = i     # 只高亮鼠标正压着的那一块
                        break
            for pl in tmp_plates:
                pl.draw(screen, small, hover=False)
            if hover_i >= 0:
                tmp_plates[hover_i].draw(screen, small, hover=True)
                # 厚度标注(鼠标右侧, 最上层): 材质名+最终等效穿深(只显结果, 橙字白描边)
                _hp = tmp_plates[hover_i]
                _lbl = f"{armor_name(_hp.arn)} {_hp.eff_ke():g}mm"
                _fitw = max(100, W - emx - 30)
                _lv = fit_surf(_lbl, small, 14, _fitw, C_HOVER)
                for _dx, _dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    screen.blit(fit_surf(_lbl, small, 14, _fitw, (255, 255, 255)),
                                (emx + 16 + _dx, emy - 10 + _dy))
                screen.blit(_lv, (emx + 16, emy - 10))
            for q in lv["pigs"]:
                ic = pygame.transform.smoothscale(BVVD_IMG, (int(q["r"] * 2.2),) * 2)
                qy = (q["y"] + RES_Y) if q.get("y") is not None else GROUND - q["r"]
                screen.blit(ic, ic.get_rect(center=(q["x"] + RES_X, qy)))
            # 钉子画在板/BVVD之上(压在板上时可见); 删除工具下鼠标靠近的钉子高亮
            for nl in lv.get("nails", []):
                _nd = Nail(nl["x"] + RES_X, nl["y"] + RES_Y)
                if ed["tool"] == "erase" and \
                        math.dist((emx - RES_X, emy - RES_Y), (nl["x"], nl["y"])) <= 12:
                    pygame.draw.circle(screen, C_HOVER,
                                       (round(_nd.x), round(_nd.y)), 9, 2)
                _nd.draw(screen)
            # 正在拖拽的板/弹药架预览(拖拽坐标已存关卡系, 绘制时平移)
            if ed.get("drag") and len(ed["drag"]) == 4:
                x0, y0, x1, y1 = ed["drag"]
                sx0, sy0, sx1, sy1 = x0 + RES_X, y0 + RES_Y, x1 + RES_X, y1 + RES_Y
                if ed["tool"] == "rack":
                    # 弹药架: 起点-终点连线为对角线画长方形(宽=|dx|,高=|dy|),
                    # 同时画对角线参考线(装药量滚轮单独调)
                    rw, rh = abs(x1 - x0), abs(y1 - y0)
                    rx0, ry0 = min(sx0, sx1), min(sy0, sy1)
                    pygame.draw.rect(screen, C_HOVER,
                                     pygame.Rect(round(rx0), round(ry0),
                                                 round(rw), round(rh)), 2)
                    pygame.draw.line(screen, C_ORANGE, (sx0, sy0), (sx1, sy1), 2)
                    pygame.draw.circle(screen, C_ORANGE, (round(sx0), round(sy0)), 4)
                    pygame.draw.circle(screen, C_ORANGE, (round(sx1), round(sy1)), 4)
                    info = fit_surf(tr("editor.drag_charge").format(
                        g=ed["charge_g"], w=rw, h=rh), small, 14, 300, C_ORANGE)
                    screen.blit(info, (max(sx0, sx1) + 12, min(sy0, sy1) - 24))
                else:
                    pygame.draw.line(screen, C_ORANGE, (sx0, sy0), (sx1, sy1),
                                     max(2, int(round(plate_disp_w(
                                         dict(t=ed["T"], arn=ARMOR_ORDER[ed.get("arn", 0)]),
                                         level_mm2px(lv))))))
                    pygame.draw.circle(screen, C_ORANGE, (sx0, sy0), 5)
                    ln = round(math.hypot(x1 - x0, y1 - y0))
                    ang = round(math.degrees(math.atan2(y1 - y0, x1 - x0)))
                    info = fit_surf(tr("editor.drag_plate").format(
                        ln=ln, t=ed["T"], ang=ang), small, 14, 300, C_ORANGE)
                    screen.blit(info, (sx1 + 12, sy1 - 24))
            # 工具栏
            tools = [("editor.tool_armor", "plate"), ("editor.tool_bvvd", "pig"),
                     ("editor.tool_ammo_rack", "rack"), ("editor.tool_nail", "nail"),
                     ("editor.tool_delete", "erase")]
            for i, (_key, key) in enumerate(tools):
                r_ = pygame.Rect(10 + i * 110, 80, 100, 28)
                cur = ed["tool"] == key
                pygame.draw.rect(screen, YELLOW if cur else (200, 200, 200),
                                 r_, border_radius=6)
                pygame.draw.rect(screen, BLACK, r_, 2, border_radius=6)
                tt = fit_surf(tr(_key), small, 14, r_.w - 8, BLACK)
                screen.blit(tt, tt.get_rect(center=r_.center))
            # 材质选择条(装甲工具激活时): 横向滚动, 鼠标在条上滚轮横移
            if ed["tool"] == "plate":
                _mv = W // 118 - 1                   # 可视材质数
                ed["mat_scroll"] = max(0, min(ed.get("mat_scroll", 0),
                                              max(0, len(ARMOR_ORDER) - 1)))
                ed["arn"] = max(0, min(ed.get("arn", 0), len(ARMOR_ORDER) - 1))
                g["_ed_mats"] = {}
                for mi, nm in enumerate(ARMOR_ORDER):
                    if mi < ed["mat_scroll"] or mi >= ed["mat_scroll"] + _mv:
                        continue
                    mr = pygame.Rect(10 + (mi - ed["mat_scroll"]) * 118, 132, 112, 22)
                    cur = ed.get("arn", 0) == mi
                    pygame.draw.rect(screen, (250, 230, 120) if cur else ARMORS[nm]["color"],
                                     mr, border_radius=5)
                    pygame.draw.rect(screen, BLACK, mr, 1, border_radius=5)
                    mt = fit_surf(armor_name(nm), small, 14, mr.w - 8, BLACK)
                    screen.blit(mt, mt.get_rect(center=mr.center))
                    g["_ed_mats"][mi] = mr
                if ARMOR_ORDER[ed.get("arn", 0)] == "爆反":
                    # 爆反放置预览(吸附成功显示块体, 悬空显示✕)
                    # 屏幕坐标→关卡900系参与吸附, 结果平移回屏幕画
                    lvps = [dict(p, cx=p["cx"] - RES_X, cy=p["cy"] - RES_Y)
                            for p in lv["plates"]]
                    lvpg = [dict(q, x=q["x"] - RES_X,
                                 y=(q["y"] - RES_Y) if q.get("y") is not None else None)
                            for q in lv["pigs"]]
                    snap = era_snap((emx - RES_X, emy - RES_Y), lvps, lvpg,
                                    "爆反", ed["T"], level_mm2px(lv))
                    if snap is not None:
                        demo = Plate(snap["cx"] + RES_X, snap["cy"] + RES_Y,
                                     snap["ln"], snap["t"], snap["ang"], "爆反",
                                     snap.get("eq"), level_mm2px(lv))
                        demo.draw(screen, small)
                    else:
                        screen.blit(fit_surf(tr("editor.era_invalid"), small, 14,
                                             500, C_RED), (emx + 14, emy - 24))
            # 参数读出(装甲=右上角只显等效厚度; 材质名已在下方材质条里)
            if ed["tool"] == "plate":
                prm = tr("editor.thickness_readout").format(t=ed["T"])
                _pt = fit_surf(prm, font, 18, 400, BLACK)
                screen.blit(_pt, _pt.get_rect(topright=(W - 10, 116)))
            elif ed["tool"] == "rack":
                prm = tr("editor.charge_readout").format(g=ed["charge_g"])
                screen.blit(fit_surf(prm, font, 18, 860, BLACK), (10, 116))
            elif ed["tool"] == "nail":
                prm = tr("editor.nail_hint")
                screen.blit(fit_surf(prm, font, 18, 860, BLACK), (10, 116))
            else:
                prm = tr("editor.bvvd_radius").format(r=ed["r"])
                screen.blit(fit_surf(prm, font, 18, 860, BLACK), (10, 116))
            # 关卡槽位按钮: 窗口宽=4.2个槽位。完整显示4个; 还有前后关卡时
            # 在窗口边缘露出下一/上一槽的一小条(可点, 点中后自动滚到完整可见)。
            _sv = SLOT_VISIBLE
            ed["slot_scroll"] = max(0, min(ed.get("slot_scroll", 0),
                                           max(0, len(levels) - _sv)))
            # 当前关卡变化(切关/新建/删关)且滚出可视区时才自动跟随;
            # 不能每帧都夹——否则滚轮翻到别的槽位会被当前关卡拉回, 看起来滚不动
            _ec = ed.get("cur", 0)
            if _ec != ed.get("_slot_cur_seen"):
                ed["_slot_cur_seen"] = _ec
                if _ec < ed["slot_scroll"]:
                    ed["slot_scroll"] = _ec
                elif _ec >= ed["slot_scroll"] + _sv:
                    ed["slot_scroll"] = _ec - _sv + 1
            # 槽位条像素偏移: 正常每页移动一个槽距; 最后一页夹到最右, 左边自然露出前一槽。
            _slot_max_off = max(0, (len(levels) - 1) * SLOT_PITCH + SLOT_W - SLOT_VIEW_W)
            _slot_off = min(ed["slot_scroll"] * SLOT_PITCH, _slot_max_off)
            _slot_clip = pygame.Rect(10, 10, SLOT_VIEW_W, 30)
            screen.set_clip(_slot_clip)
            g["_ed_slots"] = {}
            for i, l in enumerate(levels):
                r_ = pygame.Rect(10 + i * SLOT_PITCH - _slot_off, 10, SLOT_W, 30)
                _vis = r_.clip(_slot_clip)
                if _vis.w <= 0:
                    continue
                cur = i == ed.get("cur", 0)
                pygame.draw.rect(screen, YELLOW if cur else (220, 220, 220), r_, border_radius=6)
                pygame.draw.rect(screen, BLACK, r_, 2, border_radius=6)
                tt = fit_surf(f"{i + 1}.{l.get('name', '')}", small, 14,
                              r_.w - 12, BLACK)
                screen.blit(tt, (r_.x + 6, r_.y + 6))
                g["_ed_slots"][i] = _vis
            screen.set_clip(None)
            # 新建按钮固定在4.2个槽位窗口右侧(不随关卡数右移, 关卡数无上限)
            _nx = 10 + SLOT_VIEW_W + 10
            r_ = pygame.Rect(_nx, 10, 80, 30)
            pygame.draw.rect(screen, (200, 230, 200), r_, border_radius=6)
            pygame.draw.rect(screen, BLACK, r_, 2, border_radius=6)
            tt = fit_surf(tr("editor.new"), small, 14, r_.w - 12, BLACK)
            screen.blit(tt, tt.get_rect(center=r_.center))
            g["_ed_new"] = r_
            if ed["saved"] > 0:
                ed["saved"] -= 1
                _saved_txt = fit_surf(tr("editor.saved"), mid, 22, 300,
                                      (30, 140, 50), True)
                screen.blit(_saved_txt, (W - 10 - _saved_txt.get_width(), 46))
            # 改名/删关/弹药按钮(第二行, 槽位行下方)
            _rb = pygame.Rect(10, 46, 76, 26)
            _db = pygame.Rect(92, 46, 76, 26)
            _ab = pygame.Rect(174, 46, 76, 26)
            for _br, _bkey, _bcol in (
                    (_rb, "editor.rename", (200, 220, 250)),
                    (_db, "editor.delete_level", (250, 200, 200)),
                    (_ab, "editor.ammo", (210, 240, 210))):
                pygame.draw.rect(screen, _bcol, _br, border_radius=6)
                pygame.draw.rect(screen, BLACK, _br, 2, border_radius=6)
                _bt = fit_surf(tr(_bkey), small, 14, _br.w - 16, BLACK)
                screen.blit(_bt, _bt.get_rect(center=_br.center))
            g["_ed_rename"] = _rb
            g["_ed_del"] = _db
            g["_ed_ammo"] = _ab
            # ---- 弹药设置面板(左=全部弹种, 点一下右舱+1; 右=本关弹舱, 点一下删1) ----
            if ed.get("ammo_open"):
                _lv = levels[ed.get("cur", 0)]
                _bay = list(_lv.get("bay") or [])   # 本关弹舱(缺省=空舱)
                _pan = pygame.Rect(W // 2 - 320, 80, 640, 420)
                pygame.draw.rect(screen, PANEL, _pan, border_radius=8)
                pygame.draw.rect(screen, BLACK, _pan, 3, border_radius=8)
                screen.blit(fit_surf(tr("editor.ammo_help"), font, 18,
                                     _pan.w - 28, BLACK), (_pan.x + 14, _pan.y + 8))
                # 左栏: 全部弹种(每种一行, 显示右舱已有数量; 可滚动)
                _LX, _LY, _LW, _LH = _pan.x + 14, _pan.y + 36, 300, _pan.h - 60
                pygame.draw.rect(screen, (245, 245, 245), (_LX, _LY, _LW, _LH), border_radius=6)
                pygame.draw.rect(screen, (160, 160, 160), (_LX, _LY, _LW, _LH), 1, border_radius=6)
                _cnt = {}
                for _nm in _bay:
                    if _nm in SHELL_DICT:    # 已删除弹种不在左栏(没有行可点), 只在右栏灰显
                        _cnt[_nm] = _cnt.get(_nm, 0) + 1
                _rows_h = len(SHELLS) * 30
                _max_off = max(0, _rows_h - _LH + 4)
                ed["mag_scroll"] = max(0, min(ed.get("mag_scroll", 0), _max_off))
                _my = _LY + 2 - ed["mag_scroll"]
                g["_ed_mag_rows"] = {}
                for _mi, _dd in enumerate(SHELLS):
                    _row = pygame.Rect(_LX + 6, _my + _mi * 30, _LW - 12, 26)
                    if _row.bottom < _LY or _row.top > _LY + _LH:
                        continue
                    pygame.draw.rect(screen, (250, 230, 120), _row, border_radius=5)
                    pygame.draw.rect(screen, BLACK, _row, 1, border_radius=5)
                    _icn = MINI.get(_dd["name"])
                    if _icn:
                        screen.blit(_icn, _icn.get_rect(midleft=(_row.x + 3, _row.centery)))
                    screen.blit(fit_surf(_dd["name"], font, 18,
                                         _LW - 36 - 52, BLACK),
                                (_row.x + 36, _row.y + 4))
                    if _cnt.get(_dd["name"]):
                        screen.blit(font.render(f"×{_cnt[_dd['name']]}", True, C_RED),
                                    (_row.right - 44, _row.y + 4))
                    g["_ed_mag_rows"][_mi] = _row
                if _max_off > 0:
                    _sb = max(10, int(_LH * _LH / _rows_h))
                    _sbx = min(ed["mag_scroll"] / _max_off, 1.0)
                    pygame.draw.rect(screen, (150, 150, 150),
                                     (_LX + _LW - 3, _LY + int((_LH - _sb) * _sbx), 3, _sb))
                # 右栏: 本关弹舱(点击一行删1发; 可滚动, 一行一发)
                _RX, _RY = _pan.x + _pan.w - 314, _pan.y + 36
                _RW, _RH = 300, _pan.h - 60
                pygame.draw.rect(screen, (230, 240, 250), (_RX, _RY, _RW, _RH), border_radius=6)
                pygame.draw.rect(screen, (160, 160, 160), (_RX, _RY, _RW, _RH), 1, border_radius=6)
                screen.blit(fit_surf(tr("editor.bay_header").format(n=len(_bay)),
                                     small, 14, _RW - 16, (90, 90, 90)),
                            (_RX + 8, _RY + 4))
                _bay_h = max(1, len(_bay)) * 30
                _boff = max(0, _bay_h - _RH + 30)
                ed["bay_scroll"] = max(0, min(ed.get("bay_scroll", 0), _boff))
                g["_ed_bay_rows"] = {}
                for _bi, _nm in enumerate(_bay):
                    _cell = pygame.Rect(_RX + 8, _RY + 26 + _bi * 30 - ed["bay_scroll"],
                                        _RW - 16, 26)
                    if _cell.bottom < _RY + 24 or _cell.top > _RY + _RH:
                        continue
                    _dd = SHELL_DICT.get(_nm)
                    _gone = _dd is None       # 弹种已从data/shells.csv删除: 灰显仍可点删
                    pygame.draw.rect(screen, (225, 225, 225) if _gone else (200, 235, 200),
                                     _cell, border_radius=5)
                    pygame.draw.rect(screen, BLACK, _cell, 1, border_radius=5)
                    _icn = MINI.get(_nm)
                    if _icn:
                        screen.blit(_icn, _icn.get_rect(midleft=(_cell.x + 3, _cell.centery)))
                    _nm_txt = f"{_bi + 1}.{_nm}" + (tr("editor.deleted_shell") if _gone else "")
                    screen.blit(fit_surf(_nm_txt, small, 14, _RW - 16 - 36 - 8,
                                         (150, 150, 150) if _gone else BLACK),
                                (_cell.x + 36, _cell.y + 5))
                    g["_ed_bay_rows"][_bi] = _cell
                if _boff > 0:
                    _sb = max(10, int(_RH * _RH / _bay_h))
                    _sbx = min(ed["bay_scroll"] / _boff, 1.0)
                    pygame.draw.rect(screen, (150, 150, 150),
                                     (_RX + _RW - 3, _RY + int((_RH - _sb) * _sbx), 3, _sb))
                screen.blit(fit_surf(tr("editor.ammo_footer"), small, 14,
                                     _pan.w - 28, (120, 120, 120)),
                            (_pan.x + 14, _pan.bottom - 22))
                # ---- 悬停信息卡: 左栏弹种上停≥2秒弹出, 移开即消失 ----
                _hs = ed.get("hover_show")
                if _hs is not None and 0 <= _hs < len(SHELLS):
                    _dd = SHELLS[_hs]
                    _lines = [f"{_dd['name']} ({_dd['typ']})",
                              tr("hover.speed").format(v0=_dd["v0"])
                              + (tr("hover.filler").format(fill=_dd["fill"])
                                 if _dd["fill"] else "")]
                    if _dd["pen"] is not None:
                        _lines.append(tr("hover.kinetic_pen").format(pen=_dd["pen"]))
                    if _dd["jet_pen"] is not None:
                        _lines.append(tr("hover.explosive_pen").format(jet=_dd["jet_pen"]))
                    if _dd["blast"]:
                        _lines.append(tr("hover.blast_radius").format(
                            r=_dd["blast"] / PX_PER_M))
                    _lines += [(tr("detail.trait_label") + shell_trait(_dd)).split("·")[0]]
                    # 尺寸随内容变化: 宽=最长行(略小于右栏300), 高=行数×20
                    _tw = min(292, max(fit_font(l, 14, 276).size(l)[0]
                                       for l in _lines) + 16)
                    _th = len(_lines) * 20 + 10
                    _tx = _RX + (_RW - _tw) // 2        # 中心对齐右栏正中
                    _ty = _RY + _RH // 2 - _th // 2
                    _tip = pygame.Rect(_tx, _ty, _tw, _th)
                    pygame.draw.rect(screen, (255, 253, 240), _tip, border_radius=8)
                    pygame.draw.rect(screen, BLACK, _tip, 2, border_radius=8)
                    _yy = _ty + 6
                    for _ln in _lines:
                        screen.blit(fit_surf(_ln, small, 14, _tw - 16, BLACK),
                                    (_tx + 8, _yy))
                        _yy += 20
            # 改名输入框(组词中的拼音灰显在已上屏字后, 光标跟随)
            if ed.get("rename") is not None:
                _ib = pygame.Rect(W // 2 - 180, 60, 360, 34)
                pygame.draw.rect(screen, PANEL, _ib, border_radius=6)
                pygame.draw.rect(screen, YELLOW if (pygame.time.get_ticks() // 500) % 2
                                 else BLACK, _ib, 2, border_radius=6)
                _ime = ed.get("ime", "")
                # 输入框同样按框宽自动缩字(含输入法组词), 并给光标留出空间。
                _inp_font = fit_font(ed["rename"] + _ime, 18, _ib.w - 24)
                _inp_y = _ib.centery - _inp_font.get_height() // 2
                _inp_img = _inp_font.render(ed["rename"], True, BLACK)
                screen.blit(_inp_img, (_ib.x + 8, _inp_y))
                _cur_x = _ib.x + 8 + _inp_img.get_width()
                if _ime:                        # 输入法组词中的拼音(未上屏)灰显
                    _it = _inp_font.render(_ime, True, (150, 150, 150))
                    screen.blit(_it, (_cur_x, _inp_y))
                    _cur_x += _it.get_width()
                screen.blit(_inp_font.render("|", True, BLACK), (_cur_x, _inp_y))
                # 候选窗锚到输入框: SDL开SDL_IME_SHOW_UI后由系统画在光标处
                # (set_text_input_rect要窗口物理坐标: 缩放居中模式下换算)
                if WIN_W == W and WIN_H == H:
                    pygame.key.set_text_input_rect(_ib)
                else:
                    _k, _ox, _oy = view_rect()
                    pygame.key.set_text_input_rect(pygame.Rect(
                        round(_ib.x * _k) + _ox, round(_ib.y * _k) + _oy,
                        round(_ib.w * _k), round(_ib.h * _k)))
                screen.blit(fit_surf(tr("editor.rename_hint").format(n=LEVEL_NAME_MAX),
                                     small, 14,
                                     620, (90, 90, 90)),
                            (_ib.x, _ib.y + 40))
            help1 = fit_surf(tr("editor.help_armor"), small, 14, 760, BLACK)
            help2 = fit_surf(tr("editor.help_other"), small, 14, 760, BLACK)
            screen.blit(help1, (96, H - 52))     # 让开左下角返回按钮
            screen.blit(help2, (96, H - 28))
            # 厚度换算滑条(最左侧竖直, 圆形滑块): 上端=MM2PX_MAX, 下端=MM2PX_MIN
            # 画在最上层, 不被板/BVVD/弹药面板遮挡
            _k = level_mm2px(lv)
            _trk_h = MM2PX_SLIDER_BOT - MM2PX_SLIDER_TOP
            pygame.draw.rect(screen, (110, 110, 110),
                             (MM2PX_SLIDER_X - 3, MM2PX_SLIDER_TOP, 6, _trk_h),
                             border_radius=3)
            _frac = (_k - MM2PX_MIN) / (MM2PX_MAX - MM2PX_MIN)
            _knob_y = MM2PX_SLIDER_BOT - _frac * _trk_h
            pygame.draw.circle(screen, C_ORANGE,
                               (MM2PX_SLIDER_X, round(_knob_y)), MM2PX_SLIDER_R)
            pygame.draw.circle(screen, BLACK,
                               (MM2PX_SLIDER_X, round(_knob_y)), MM2PX_SLIDER_R, 2)
            _slbl = fit_surf(f"{_k:.2f}", small, 12, 60, BLACK)
            screen.blit(_slbl, _slbl.get_rect(center=(MM2PX_SLIDER_X, MM2PX_SLIDER_TOP - 12)))
            _slbl2 = fit_surf("mm→px", small, 11, 60, (90, 90, 90))
            screen.blit(_slbl2, _slbl2.get_rect(center=(MM2PX_SLIDER_X, MM2PX_SLIDER_BOT + 16)))

        # 右下角BGM音符开关(全模式常驻)
        if mode != "play":               # play模式在handle_play里已画(盖在胜负层上)
            draw_bgm_btn(screen, g.get("bgm_on", True))
        # 左下角返回按钮(全模式常驻, 相当于ESC)
        draw_back_btn(screen)
        # 逻辑画布900×600 → 窗口: 自由拖拽窗口大小, 画面等比缩放锁3:2比例
        if WIN_W == W and WIN_H == H:
            window.blit(screen, (0, 0))
        else:
            k, ox, oy = view_rect()
            tw, th = int(W * k), int(H * k)
            # smoothscale要求目标surface尺寸==给定尺寸; RESIZABLE的display
            # surface=窗口真实大小(933×601这类任意值), 直接当目标必炸。
            # 不传dst=每次返回新surface再blit(多余部分黑边, 居中黑边等宽)。
            _scaled = pygame.transform.smoothscale(screen, (tw, th))
            window.fill((0, 0, 0))           # 3:2外黑边
            window.blit(_scaled, (ox, oy))
        pygame.display.flip()
        tick_bgm(AUD, g.get("bgm_on", True))   # BGM循环轮播(播完切下一首; 关=停)
        clock.tick(60)
    pygame.quit()





def _dash_line(surf, color, p0, p1, width=2, dash=8, gap=6):
    """在surf上从p0到p1画虚线(段长dash, 间隔gap, 线宽width)。"""
    x0, y0 = p0
    x1, y1 = p1
    d = math.hypot(x1 - x0, y1 - y0)
    if d <= 0:
        return
    ux, uy = (x1 - x0) / d, (y1 - y0) / d
    t = 0.0
    while t < d:
        e = min(t + dash, d)
        pygame.draw.line(surf, color,
                         (round(x0 + ux * t), round(y0 + uy * t)),
                         (round(x0 + ux * e), round(y0 + uy * e)), width)
        t += dash + gap


def level_mm2px(level):
    """关卡装甲换算系数(mm→px): 缺省/非法回退全局默认 MM2PX, 夹在滑条范围 [0.01, 0.3]。"""
    try:
        v = float(level.get("mm2px", MM2PX))
    except (TypeError, ValueError):
        v = MM2PX
    return max(MM2PX_MIN, min(MM2PX_MAX, v))


_THUMB_CACHE = {}
THUMB_CROP_TOP = 1.0 / 5.0     # 缩略图顶部裁掉世界高度的 1/5(只留地面+下半空区)


def _thumb_sig(level):
    """缩略图缓存键: 关卡内容签名(内容变了自动重画, 无需手动清缓存)。"""
    try:
        return json.dumps(level, sort_keys=True, ensure_ascii=False,
                          default=str)
    except Exception:
        return repr(level)


def level_thumb(level, tw, th, radius=6):
    """关卡缩略图(Surface, 带圆角): 实时按关卡几何绘制, 缓存复用。
    世界 900×600 等比缩放进 tw×th, 顶部裁掉 THUMB_CROP_TOP(1/5)后余下
    部分铺满框(地面/空区比例仍与作战画面一致); 画地面、发射架、弹药架、
    装甲板、BVVD、钉子。只画静态几何, 不跑物理/不缩放贴图(性能可忽略)。"""
    key = (id(level), tw, th, radius, _thumb_sig(level))
    surf = _THUMB_CACHE.get(key)
    if surf is not None:
        return surf
    # 清掉同一关卡对象的旧签名缓存(编辑器改关后不堆积)
    for k in [k for k in _THUMB_CACHE if k[0] == id(level) and k != key]:
        _THUMB_CACHE.pop(k, None)
    surf = pygame.Surface((tw, th), pygame.SRCALPHA)
    surf.fill((0, 0, 0, 0))
    y0 = H * THUMB_CROP_TOP                       # 可见世界区域: [y0, H)
    sc = min(tw / float(W), th / float(H - y0))
    ox = (tw - W * sc) / 2.0
    oy = (th - (H - y0) * sc) / 2.0

    def P(x, y):
        return (ox + x * sc, oy + (y - y0) * sc)

    # 天空 + 地面(与作战画面同一比例: GROUND 以下 75px 为地面)
    surf.fill(SKY)
    gy = oy + (GROUND - y0) * sc
    pygame.draw.rect(surf, BROWN,
                     pygame.Rect(round(ox), round(gy),
                                 round(W * sc), round(th - gy) + 1))
    # 只画可见区域(顶部裁掉的世界部分不画出来)
    surf.set_clip(pygame.Rect(round(ox), round(oy),
                              round(W * sc), round((H - y0) * sc)))
    # 发射架(与作战同款两条斜线)
    for lx0, ly0, lx1, ly1 in (
            (ANCHOR[0] - 12, GROUND, ANCHOR[0], ANCHOR[1]),
            (ANCHOR[0] + 12, GROUND, ANCHOR[0], ANCHOR[1])):
        pygame.draw.line(surf, BLACK, P(lx0, ly0), P(lx1, ly1),
                         max(1, round(5 * sc)))
    k_mm = level_mm2px(level)
    # 弹药架(最底层, 同作战绘制顺序)
    for rk in level.get("racks", []):
        w = float(rk.get("size") or 36.0)
        h = float(rk.get("size_h") or w)
        x_, y_ = P(rk["cx"] - w / 2, rk["cy"] - h / 2)
        r_ = pygame.Rect(round(x_), round(y_),
                         max(2, round(w * sc)), max(2, round(h * sc)))
        pygame.draw.rect(surf, RACK_BODY, r_)
        pygame.draw.rect(surf, RACK_EDGE, r_, 1)
    # 装甲板(颜色=材质色, 厚度=显示厚度×缩放, 缩略图里最小 1px)
    for p in level.get("plates", []):
        a = math.radians(p.get("ang", 0))
        dx, dy = math.cos(a) * p["ln"] / 2, math.sin(a) * p["ln"] / 2
        cx, cy = p["cx"], p["cy"]
        nx, ny = -math.sin(a), math.cos(a)
        # 最小 1px 按缩略图像素算, 再换算回世界坐标(quad 点还要经 P() 乘 sc)
        w_px = max(1.0, plate_disp_w(p, k_mm) * sc)
        hw = w_px / sc / 2.0
        quad = [P(cx - dx + nx * hw, cy - dy + ny * hw),
                P(cx + dx + nx * hw, cy + dy + ny * hw),
                P(cx + dx - nx * hw, cy + dy - ny * hw),
                P(cx - dx - nx * hw, cy - dy - ny * hw)]
        col = ARMORS.get(p.get("arn", "轧压均质"),
                         ARMORS["轧压均质"])["color"]
        pygame.draw.polygon(surf, col, quad)
        # 细板(<2px)多边形可能整条落在像素中心之间被漏画, 沿中心线补一条 1px 线
        if w_px < 2.0:
            x0, y0_ = P(cx - dx, cy - dy)
            x1, y1_ = P(cx + dx, cy + dy)
            pygame.draw.line(surf, col, (round(x0), round(y0_)),
                             (round(x1), round(y1_)), 1)
    # BVVD(圆; 半径按世界半径×缩放, 最小2px)
    for q in level.get("pigs", []):
        qy = q["y"] if q.get("y") is not None else GROUND - q["r"]
        pygame.draw.circle(surf, (150, 190, 110),
                           (round(ox + q["x"] * sc), round(oy + (qy - y0) * sc)),
                           max(2, round(q["r"] * sc)))
    # 钉子(深色小点)
    for nl in level.get("nails", []):
        pygame.draw.circle(surf, (45, 48, 56),
                           (round(ox + nl["x"] * sc), round(oy + (nl["y"] - y0) * sc)),
                           max(1, round(3 * sc)))
    # 圆角裁切(倒角方形)
    surf.set_clip(None)
    if radius > 0:
        mask = pygame.Surface((tw, th), pygame.SRCALPHA)
        mask.fill((0, 0, 0, 0))
        pygame.draw.rect(mask, (255, 255, 255, 255),
                         pygame.Rect(0, 0, tw, th), border_radius=radius)
        surf.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    _THUMB_CACHE[key] = surf
    return surf


def plate_disp_w(p, mm2px=None):
    """关卡板dict的显示/碰撞厚度(px): 与Plate.__init__同口径 —
    倍率型 = t×mul, *固定型 = 固定mm; 再×本关换算系数(缺省=全局MM2PX)。"""
    ar = ARMORS.get(p.get("arn", "轧压均质"), ARMORS["轧压均质"])
    if ar["mul_fixed"] is not None:
        disp_mm = ar["mul_fixed"]
    else:
        disp_mm = p.get("t", 0) * ar["mul"]
    k = MM2PX if mm2px is None else mm2px
    return max(2.0, disp_mm * k)


def plate_point_hit(p, px, py, pad=6.0, mm2px=None):
    """鼠标逻辑坐标是否点在关卡板dict的板体矩形内(旋转AABB, 板局部坐标判定)。
    悬停高亮与删除命中共用此判定, 保证点哪块高亮哪块、删哪块。"""
    a = math.radians(p.get("ang", 0))
    ca, sa = math.cos(a), math.sin(a)
    dx, dy = px - p["cx"], py - p["cy"]
    lx = dx * ca + dy * sa          # 板局部: 沿长轴
    ly = -dx * sa + dy * ca         # 板局部: 沿法向(厚)
    w = plate_disp_w(p, mm2px)      # 与Plate.w同款(含倍率/固定厚)
    return abs(lx) <= p["ln"] / 2 + pad and abs(ly) <= w / 2 + pad


# ---- 关卡/工具辅助 ----
def lv_name_safe(levels, i):
    return levels[i].get("name", f"关卡{i + 1}") if 0 <= i < len(levels) else ""


def get_cur_level():
    return _CUR_LEVEL[0]


def set_cur_level(i):
    _CUR_LEVEL[0] = i


_CUR_LEVEL = [0]


def plate_end_xy(p):
    """关卡dict板条目 → 中心到长轴端点的偏移(编辑器删除命中判定用,
    端点=(cx±dx, cy±dy); 返回的只是偏移量不是绝对坐标)。"""
    a = math.radians(p.get("ang", 0))
    dx, dy = math.cos(a) * p["ln"] / 2, math.sin(a) * p["ln"] / 2
    return (dx, dy)


ERA_LN = 34          # 爆反块边长(px, ≈BVVD头一半: r=18的头直径36的一半)
ERA_BODY_MM = 50     # 爆反块体几何厚度(mm): 与data/armors.csv爆反*50固定块体一致; 滚轮调的"等效厚度"不改块体
ERA_T_DEFAULT = 30   # 爆反默认等效厚度mm(滚轮可调, 只进判定eq字段不进块体t)
ERA_GAP = 2          # 爆反块之间最小间距(px)


def era_snap(pos, plates, pigs, arn="爆反", T=None, mm2px=None):   # T=滚轮等效厚度, 存eq字段
    """爆反块吸附放置: 找鼠标附近可贴附的表面 → 返回关卡板dict或None。
    贴钢板: 中心吸附到板长轴上最近点, 角度=板角(严格平行); 沿板长轴错开已有块。
    贴BVVD头: 中心吸附到圆周上(头的外侧), 切向角度=圆周切向。
    块体几何厚度固定ERA_BODY_MM(外观); 滚轮调的T存进eq字段=判定用等效厚度。
    mm2px=本关换算系数(缺省=全局MM2PX)。
    都贴不上 → None(悬空爆反不允许)。"""
    px, py = pos
    k = MM2PX if mm2px is None else mm2px
    best = None
    # ---- 吸附到钢板 ----
    for p in plates:
        if p.get("arn") == arn:
            continue                     # 同类装甲不贴同类
        ex, ey = plate_end_xy(p)
        cxp, cyp = seg_closest(px, py, p["cx"] - ex, p["cy"] - ey,
                               p["cx"] + ex, p["cy"] + ey)
        d = math.hypot(px - cxp, py - cyp)
        if d < 26 and (best is None or d < best[0]):
            ang = p.get("ang", 0)
            # 法向偏移: 爆反中心推到钢板外侧表面贴合(宿主半厚+爆反块体半厚),
            # 装甲有实体厚度 — 爆反贴在板面上而不是嵌进板中轴线
            ox, oy = px - p["cx"], py - p["cy"]
            # 贴附面在长轴哪一侧取鼠标在哪侧
            ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))
            side = (ox * ca + oy * sa) * 0 + (-ox * sa + oy * ca)   # 局部法向分量
            off = 1 if side > 0 else -1
            nrm = (-sa, ca)
            host_hw = plate_disp_w(p, k) / 2.0                # 宿主板半厚(px, 与Plate.w同口径)
            era_hw = ERA_BODY_MM * k / 2.0                    # 爆反块体半厚(px)
            bx, by = cxp + nrm[0] * off * (host_hw + era_hw), \
                cyp + nrm[1] * off * (host_hw + era_hw)
            best = (d, dict(cx=round(bx, 1), cy=round(by, 1), ln=ERA_LN,
                            t=ERA_BODY_MM, eq=T or ERA_T_DEFAULT, ang=ang, arn=arn))
    if best:
        return best[1]
    # ---- 吸附到BVVD头(圆周) ----
    for q in pigs:
        qx = q["x"]
        qy = q.get("y", GROUND - q["r"])
        d = math.hypot(px - qx, py - qy)
        if q["r"] * 0.7 < d < q["r"] + 24:
            ang_p = math.atan2(py - qy, px - qx)      # 圆心→鼠标方向
            # 贴外表面: BVVD圆周(r) + 爆反块体半厚
            era_hw = ERA_BODY_MM * k / 2.0
            bx = qx + math.cos(ang_p) * (q["r"] + era_hw)
            by = qy + math.sin(ang_p) * (q["r"] + era_hw)
            tang = math.degrees(ang_p) + 90           # 切向
            return dict(cx=round(bx, 1), cy=round(by, 1), ln=ERA_LN,
                        t=ERA_BODY_MM, eq=T or ERA_T_DEFAULT, ang=tang, arn=arn)
    return None

if __name__ == "__main__":
    main()
