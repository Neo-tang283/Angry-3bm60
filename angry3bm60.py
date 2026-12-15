# -*- coding: utf-8 -*-
"""愤怒的3bm60 (angry3bm60)
装甲 = 可旋转长方形(中心+长度+厚度+倾角, 严格矩形绘制)
关卡模式 = 选关 → 逐关作战(胜利按N进下一关) ; 关卡设计模式 = 拖拽画板/放置BVVD, 存 levels.json
弹种数据 = shells.csv (真实单位): name,type,img,v0,pen,fill,mass,jet_pen,rico,normalize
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
MM2PX = 0.1                # 装甲尺寸换算系数: 1mm → 0.1px (装甲显示/碰撞厚度 = 厚度mm×此值)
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


# 弹种数据从 shells.csv 读取: SHELLS=按文件顺序的列表, SHELL_DICT=按名称的字典
# 字段说明见 shells.csv 文件头注释; 改数据不用动代码
def load_shells():
    """读 shells.csv(真实单位) → 游戏数据(内部 px/帧)。
    换算: v0(m/s)→满拉弓出速px/帧; 穿深/装药保持真实单位。"""
    import csv
    out = []
    with open(os.path.join(BASE, "shells.csv"), encoding="utf-8-sig") as f:
        rows = [r for r in csv.reader(f)
                if r and not r[0].startswith("#") and r[0] != "name"]
    for r in rows:
        (name, typ, img, v0, pen, fill, mass, jet_pen, rico, normalize,
         fuze_mm, jet_n, boom_ang, trait, intro) = r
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
        d["trait"] = "特性: " + trait
        d["intro"] = intro.split("|")
        d["spd"] = v0_ms * SPEED_K / (MAX_DRAG * POWER_BASE)   # 出速→拉弓倍率
        # 重力倍率: 弹头越重弹道越沉(质量15kg→1.25, 4.5kg→0.85), 导弹恒0.25
        if d["guided"]:
            d["grav"] = 0.25
        elif d["mass"]:
            d["grav"] = max(0.6, min(1.3, 0.7 + d["mass"] / 40.0))
        else:
            d["grav"] = 1.0
        out.append(d)
    return out


SHELLS = load_shells()
SHELL_DICT = {d["name"]: d for d in SHELLS}   # 按弹种名称随时读取/修改数据


def load_armors():
    """读 armors.csv → 装甲类型字典(名称→数据)。
    字段: name, mul(厚度倍率, *前缀=显示厚固定该mm不参与计算),
    color, hits(-1=无限/N=剩余受击次数), snap(1=吸附), ke_pen, he_pen。"""
    import csv
    out = {}
    with open(os.path.join(BASE, "armors.csv"), encoding="utf-8-sig") as f:
        for r in csv.reader(f):
            if not r or r[0].startswith("#") or r[0] == "name":
                continue
            (name, mul, color, hits, snap, ke_pen, he_pen, trait, intro) = r
            m = mul.strip()
            fixed = m.startswith("*")            # *前缀: 显示厚固定, 不参与计算
            mul_v = float(m.lstrip("*"))
            out[name] = dict(name=name, mul=mul_v, mul_fixed=mul_v if fixed else None,
                             k=1.0,               # 旧字段兼容(不再使用)
                             color=tuple(int(c) for c in color.split(",")),
                             hits=int(hits),
                             snap=bool(int(snap)),          # 吸附=不参与坠落
                             ke_pen=None if ke_pen in ("", "NULL") else float(ke_pen),
                             he_pen=None if he_pen in ("", "NULL") else float(he_pen),
                             trait="特性: " + trait, intro=intro.split("|"))
    return out


ARMORS = load_armors()        # 装甲类型表(armors.csv)
ARMOR_ORDER = list(ARMORS)    # 编辑器按此顺序切换类型


def load_pic(name, size):
    """加载 pic/ 下图片, 平滑缩放。RGBA透明底。"""
    img = pygame.image.load(os.path.join(PIC, name)).convert_alpha()
    return pygame.transform.smoothscale(img, (size, size))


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
    s.blit(load_pic(DETAIL_OVERRIDE.get(d["typ"], d["img"]) if top else d["img"], size), (0, 0))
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
    """跳弹: 保留切向速度为主, 法向小幅反弹(贴着表面弹飞, 而不是镜像弹回)。"""
    dot = sh.vx * nx + sh.vy * ny
    sh.vx = (sh.vx - dot * nx) * 0.85 - dot * nx * 0.25
    sh.vy = (sh.vy - dot * ny) * 0.85 - dot * ny * 0.25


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

    def __init__(self, cx, cy, ln, t, ang, arn="轧压均质", eq=None):
        self.cx, self.cy, self.ln, self.t = float(cx), float(cy), float(ln), float(t)
        self.eq = float(eq) if eq is not None else None   # 爆反: 判定用等效厚度(≠块体t)
        self.ang = float(ang)
        self.arn = arn if arn in ARMORS else "轧压均质"
        self.ar = ARMORS[self.arn]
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
        self.w = max(2.0, disp_mm * MM2PX)
        self.hp = self.maxhp = self.t * ARMOR_HP_K
        # 剩余受击次数(用户口径): -1=无限, 0=已被炸飞(消失), N=还剩N次;
        # 表里其他装甲=-1(无限), 爆反=1(剩一次); consume_hit扣到0即炸飞
        self.hits = self.ar["hits"]
        self.alive = True
        self.ghost = 0                  # 被爆炸炸毁后的视觉残留帧数: 判定当帧即死
                                        # (物理/后续股即时生效), 扇形画完才从画面消失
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
        """爆炸穿深等效(mm): 爆炸/射流逐层判定用。armors.csv he_pen列=倍数:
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
            if self.ghost > 0:          # 被炸毁的视觉残留: 还画本体(不画高亮/标注)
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
        # 图标宽=r*2.2: 图片实体占画布92% → 躯体半宽≈r×1.01, 与碰撞圆对齐
        # (旧r*3导致视觉半径25>碰撞圆18, 看着打中却判偏心跳弹)
        self.icon = pygame.transform.smoothscale(BVVD_IMG, (int(r * 2.2),) * 2)

    def contact(self, plates):
        """脚下接触的支撑面(用户口径: 只要下面有任何物体接触支撑就不坠落)。
        BVVD圆与板体矩形(长轴线段±半厚)接触即算, 板中间也能站 — 不再只认
        上端点。返回(支撑面y, 支撑板)最高一个, 落地=GROUND; 无=None。
        吸附型装甲(爆反, snap=1)不参与力的作用: 不算支撑也不推挤。"""
        bottom = self.y + self.r
        best_y, best_pl = None, None
        for pl in plates:
            if not pl.alive:
                continue
            if pl.host is self:            # 自己头上吸附的爆反: 不算自己的支撑面
                continue                    # (否则站在自己挂的爆反上无限爬升)
            if pl.ar.get("snap"):
                continue                    # 吸附型装甲不与任何物体有力的作用
            cxp, cyp = pl.closest(self.x, self.y)
            dx, dy = self.x - cxp, self.y - cyp
            dist = math.hypot(dx, dy)
            min_d = self.r + pl.w / 2
            if dist <= min_d + 2.0:
                # 支撑=接触点在圆心"下方"(y更大, 屏幕向下): 支撑力只能往上推,
                # 板侧面/头顶贴着(dy≤0)不算托, 杜绝竖直板把BVVD"吸"在半空乱跳。
                # 接触点在圆心稍下(0<dy≤半厚余量)也认托(斜板贴合); 支撑面y=
                # 接触点沿法向退半厚(板表面按实体厚度承托)
                if dy > -2.0 and (best_y is None or cyp - pl.w / 2 < best_y):
                    best_y, best_pl = cyp - pl.w / 2, pl
        if bottom >= GROUND - 3:
            if best_y is None or GROUND < best_y:
                best_y, best_pl = GROUND, None
        return (best_y, best_pl)

    def support(self, plates):
        """兼容旧调用: 只返回支撑面y(无则None)。"""
        return self.contact(plates)[0]

    def contact_forces(self, plates):
        """受力分析(用户口径): 只取圆心"下半圆"(下方180°)的接触点算支撑 —
        支撑力只能从下面来, 头顶/侧面的接触不产生向上的力(根治被挤上板)。
        返回(合力ax, ay, 支撑板列表): 合力=重力+各支撑法向力+摩擦力。
        摩擦: 库仑模型, |f|≤μ·N 且与相对滑动趋势反向; μ=FRICTION_MU(手感系数),
        tan(坡角)≤μ 的斜坡上切向被静摩擦完全抵消 → 不需要额外的角度特判。"""
        gx, gy = 0.0, PIG_G                  # 重力(向下)
        contacts = []                        # (板, 接触点, 法向单位向量[朝圆心])
        for pl in plates:
            if not pl.alive or pl.host is self:
                continue                     # 自己头上吸附的爆反不算支撑
            if pl.ar.get("snap"):
                continue                     # 吸附型装甲(爆反)不与任何物体有力的作用
            cxp, cyp = pl.closest(self.x, self.y)
            dx, dy = self.x - cxp, self.y - cyp
            dist = math.hypot(dx, dy)
            min_d = self.r + pl.w / 2
            if dist <= min_d + 2.0 and dy > -2.0:   # 接触点在下半圆(圆心下方)
                n = (dx / dist, dy / dist) if dist > 1e-6 else (0.0, -1.0)
                contacts.append((pl, (cxp, cyp), n))
        on_ground = self.y + self.r >= GROUND - 3
        if not contacts and not on_ground:
            return (0.0, PIG_G, [])          # 空中: 纯重力自由坠落
        if not contacts:                     # 只站地面: 水平地面全支撑
            return (0.0, 0.0, [None])
        # 合成支撑: 取最"正上"的支撑面为主支撑(法向朝上分量最大), 其余只算碰撞挤开
        main = max(contacts, key=lambda c: c[2][1])
        nmx, nmy = main[2]                   # n̂=接触点→圆心(背离表面方向)
        # 主支撑法向力N = 重力压进表面的分量(重力·(-n̂)), 不为负
        N = max(0.0, -(gx * nmx + gy * nmy))
        # 切向单位向量t̂(沿板面); ft=重力切向驱动分量(下坡方向为正)
        tx, ty = -nmy, nmx
        ft = gx * tx + gy * ty
        fric = max(-N * FRICTION_MU, min(N * FRICTION_MU, ft))   # 摩擦≤μN且反向
        # 合力 = 重力 + 支撑力(N·n̂) + 摩擦(-fric·t̂): 法向相消, 切向剩净驱动
        ax = gx + N * nmx - fric * tx
        ay = gy + N * nmy - fric * ty
        return (ax, ay, [main[0]])

    def physics(self, plates, floats, pigs=None):
        """BVVD物理(用户口径, 受力方程解算): contact_forces解出合力驱动运动。
        有支撑 → 贴面+切向运动(摩擦已解算, 无需角度特判); 无支撑 → 自由坠落
        +推挤。砸死判定(废除落差制): 撞击速度超过 CRUSH_SPD 即砸死。"""
        if not self.alive:
            return
        ax, ay, _sup = self.contact_forces(plates)
        if ay <= 1e-9 and _sup:
            # 法向被支撑力抵消: 贴住支撑面, 切向合力驱动滑动
            sup_y, sup_pl = self.contact(plates)
            if self.vy > CRUSH_SPD:
                self.alive = False
                floats.append(["砸死!", self.x, self.y - 30, 60, C_RED])
            if sup_y is not None:
                self.y = sup_y - self.r
            self.vy = 0.0
            self.vx += ax
            self.x += self.vx
            if sup_pl is not None and abs(self.vx) > 0.01:
                cxp, cyp = sup_pl.closest(self.x, self.y)
                if self.y + self.r > cyp + 2:
                    self.y = cyp - self.r
            return
        # ---- 自由坠落(空中/擦边): 合力(=重力)+推挤 ----
        self.vy += ay
        self.y += self.vy
        # 空中保留水平滑速(离开板缘后惯性继续), 空气阻力缓降
        self.vx = self.vx * 0.98 + ax
        self.x += self.vx
        # ---- 与装甲板碰撞: 圆心到板长轴距离 < r+半厚 → 推到板外 ----
        for pl in plates:
            if not pl.alive or pl.ar.get("snap"):
                continue        # 吸附型装甲(爆反)不推挤BVVD(无力的作用)
            cxp, cyp = pl.closest(self.x, self.y)
            dx, dy = self.x - cxp, self.y - cyp
            dist = math.hypot(dx, dy)
            min_d = self.r + pl.w / 2
            if dist < min_d and dist > 0.01:
                if self.vy > CRUSH_SPD:
                    self.alive = False
                    floats.append(["砸死!", self.x, self.y - 30, 60, C_RED])
                    return
                push = (min_d - dist) / dist
                self.x += dx * push
                self.y += dy * push
                if dy < 0:            # 从上方顶开: 消除下落速度
                    self.vy = min(self.vy, 0.0)
            elif dist <= 0.01:        # 圆心恰在板内: 沿法线弹出
                self.y -= min_d
        if not self.alive:
            return
        # ---- BVVD互砸: 相对下落速度超过阈值 → 双双(或被砸方)砸死 ----
        if pigs:
            for q in pigs:
                if q is self or not q.alive:
                    continue
                if math.hypot(self.x - q.x, self.y - q.y) < self.r + q.r:
                    rel = abs(self.vy - q.vy)
                    if rel > CRUSH_SPD:
                        # 快的一方砸死慢的一方, 自己若也在砸也死
                        self.alive = False
                        q.alive = False
                        floats.append(["砸死!", self.x, self.y - 30, 60, C_RED])
                    break
        if not self.alive:
            return
        if self.y + self.r > GROUND:   # 兜底落地
            self.y = GROUND - self.r
            if self.vy > CRUSH_SPD:
                self.alive = False
                floats.append(["砸死!", self.x, self.y - 30, 60, C_RED])
            self.vy = 0.0

    def draw(self, s):
        if self.alive:
            s.blit(self.icon, self.icon.get_rect(center=(round(self.x), round(self.y))))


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


def default_level():
    """第1关: 复刻经典布局(旋转长方形板)。"""
    return dict(
        name="钢铁防线",
        shots=10,
        shells=None, ammo=None,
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
                magazine=[], bay=[], plates=[], pigs=[])


def load_levels():
    """读 levels.json; 不存在则内置默认关卡。"""
    if os.path.exists(LEVELS_PATH):
        try:
            with open(LEVELS_PATH, encoding="utf-8") as f:
                data = json.load(f)
            if data.get("levels"):
                return data["levels"]
        except Exception:
            pass
    return [default_level()]


def save_levels(levels):
    with open(LEVELS_PATH, "w", encoding="utf-8") as f:
        json.dump({"levels": levels}, f, ensure_ascii=False, indent=1)


def spawn_level(level, sprites):
    """关卡dict → (plates, pigs, ammo)。
    关卡数据恒存900×600基准坐标; 生成时按RES_X/RES_Y平移到当前分辨率
    (地面线对齐), 元素大小1:1不变, 战场更宽时关卡居中。
    吸附型装甲(爆反)自动绑定宿主(接触的钢板/BVVD头): 宿主动随之动,
    宿主消失时爆反一起消失(era_follow)。
    弹药(用户口径): level["shells"]=本关可用弹种名列表(缺省=全部);
    level["ammo"]={弹名:数量}(缺省=每弹shots发; "shots"=总弹药数仍有效)。"""
    plates = [Plate(p["cx"] + RES_X, p["cy"] + RES_Y, p["ln"], p["t"],
                    p.get("ang", 0), p.get("arn", "轧压均质"), p.get("eq"))
              for p in level["plates"]]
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
    # 弹舱里已从shells.csv删除的弹种: 数据保留(不丢失/保存时不被清掉)但隐藏
    # 不可用 — ammo里记为-1占位, 选弹栏/图标/数字键名单都按"在SHELL_DICT里"过滤。
    ammo = {}
    for n in (level.get("bay") or []):
        if n in SHELL_DICT:
            ammo[n] = ammo.get(n, 0) + 1
        else:
            ammo[n] = -1                    # 已删除弹种占位: 显示为0发且不可选
    return plates, pigs, ammo


_LOGIC_MOUSE = [900.0, 300.0]   # 鼠标的逻辑坐标(step引导/悬停用; main每帧更新)


def handle_play(screen, g, font, small, mid, big, SPRITES, MINI, BIG_ICON,
                DETAIL_TOP, mini_rects, big_rect, reset_level, swap_shell,
                explode, hit_plate, add_float, get_levels, set_lv):
    """play模式的物理更新与全部绘制(事件处理在main主循环里)。"""
    sh = g["shell"]
    sh.step()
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
        for pl in g["plates"]:
            if pl.alive and hit_plate(sh, pl, (sh.px, sh.py), (sh.x, sh.y)):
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
                        add_float("跳弹!", p.x, p.y - 30, C_BLUE)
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

    # ---- BVVD 坠落物理(含互砸判定) ----
    for p in g["pigs"]:
        p.physics(g["plates"], g["floats"], g["pigs"])

    # ---- 装甲板坠落物理: 无支撑(下方无别的板/地面)的板也往下掉 ----
    plates_fall(g["plates"])

    # ---- 吸附型装甲(爆反)跟随宿主: 宿主动随之动, 宿主亡随之消 ----
    era_follow(g["plates"], g["pigs"])

    # 胜负与装填
    if not g["over"]:
        if not any(p.alive for p in g["pigs"]):
            g["over"] = "win"
        elif sh.state == "done":
            if any(v > 0 for v in g["ammo"].values()):
                swap_shell()
            else:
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
    if sh.state == "fly":
        sh.draw(screen)
    # 厚度标注(最上层, 鼠标右侧): 材质名+最终等效穿深(只显计算结果, 无过程)
    if _hov_pl is not None:
        _hp = _hov_pl
        _lbl = f"{_hp.arn} {_hp.eff_ke():g}mm"
        _lv = font.render(_lbl, True, C_HOVER)
        # 橙字白描边(描边层四周偏移1px, 不然看不清)
        for _dx, _dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            screen.blit(font.render(_lbl, True, (255, 255, 255)),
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
        t2 = mid.render(f[0], True, f[4])
        screen.blit(t2, (f[1] - t2.get_width() // 2, f[2] - (60 - f[3])))

    # ---- HUD: 左上一行(用户口径: 关卡x · 剩余弹药 · 剩余BVVD, 不再写操作提示行) ----
    d = SHELLS and g["shell"].d
    _tot = sum(max(0, v) for v in g["ammo"].values())   # 已删除弹种(-1)不计入总数
    t1 = (f"关卡{get_cur_level() + 1}   剩余弹药数：{_tot}   "
          f"剩余bvvd数：{sum(p.alive for p in g['pigs'])}")
    screen.blit(mid.render(t1, True, BLACK), (10, 8))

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
        screen.blit(top_img, top_img.get_rect(midright=(panel.right - 30, panel.y + 70)))
        screen.blit(mid.render(d["name"], True, BLACK), (px, yy))
        yy += 30
        screen.blit(font.render(f"种类: {d['typ']}    初速: {d['v0']}", True, BLACK), (px, yy))
        yy += 24
        if d["pen"] is not None:
            screen.blit(font.render(f"动能穿深: {d['pen']:g} mm", True, C_RED), (px, yy))
            yy += 24
        if d["jet_pen"] is not None:
            screen.blit(font.render(f"爆炸穿深: {d['jet_pen']:g} mm", True, C_RED), (px, yy))
            yy += 24
        screen.blit(font.render(f"装药: {d['fill']:g} kg" if d["fill"] else "装药: 无",
                                True, BLACK), (px, yy))
        yy += 24
        if d["mass"]:
            screen.blit(font.render(f"弹头质量: {d['mass']:g} kg", True, BLACK), (px, yy))
            yy += 24
        ra = d.get("rico")
        screen.blit(font.render(f"强制跳弹角: {ra:g}°" if ra is not None else "跳弹: 无",
                                True, C_BLUE), (px, yy))
        yy += 24
        screen.blit(font.render(f"转正角: {d['normalize']:+g}°",
                                True, (150, 60, 180)), (px, yy))
        yy += 24
        fm = d.get("fuze_mm")
        if fm is not None:
            txt = f"引信灵敏度: {fm:g} mm" if fm > 0 else "引信: 瞬发"
            screen.blit(font.render(txt, True, (150, 60, 180)), (px, yy))
            yy += 24
        if d["blast"]:
            ba = d.get("boom_ang")
            bt = f"爆炸半径: {d['blast'] / PX_PER_M:g} m"
            if ba is not None:
                bt += f" · 扇形{ba[0]:g}~{ba[1]:g}°" + ("*" if d.get("boom_world") else "")
            screen.blit(font.render(bt, True, (200, 120, 20)), (px, yy))
            yy += 24
        yy += 4
        screen.blit(mid.render(d["trait"], True, (0, 110, 60)), (px, yy))
        yy += 30
        for ln in d["intro"]:
            screen.blit(font.render(ln, True, BLACK), (px, yy))
            yy += 22
        screen.blit(small.render("(点击任意处关闭)", True, (150, 150, 150)),
                    (px, panel.bottom - 26))

    # 胜负
    if g["over"]:
        msg, color = (("胜利! BVVD被歼灭", (30, 140, 50)) if g["over"] == "win"
                      else ("失败... 还有BVVD存活", C_RED))
        t3 = big.render(msg, True, color)
        screen.blit(t3, t3.get_rect(center=(W // 2, H // 2 - 40)))
        hint = "按 N 进入下一关 · R 重打本关" if g["over"] == "win" else "按 R 重新开始 · ESC选关"
        t4 = mid.render(hint, True, BLACK)
        screen.blit(t4, t4.get_rect(center=(W // 2, H // 2 + 20)))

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


def fan_damage_g(g, add_float, x, y, d, base_dir, jet_n=1):
    """统一爆炸判定(用户口径): 爆炸穿深×爆炸角度两个变量控制一切爆炸 —
    榴弹=0-360全圆, 射流=小角度扇, 全圆也只是36个小扇拼满, 显示与计算完全一致。
    流程=先统一计算、后统一生效: 每个小扇(射线)带着全额爆炸穿深、对着
    本轮开始时的完整装甲构型独立判定, 互不消耗 — 同一块装甲参与所有小扇
    的计算, 不会因某个小扇先接触到而让别的小扇跳过它; 全部算完再一次性
    删板/杀BVVD/画扇形。
      - 射线途中每块板: 爆炸穿深 > 板等效厚度 → 标记消失, 穿深扣板厚
        再减半继续向外; 穿不透 → 该射线截断在此板(板后不受伤害);
      - 射线走廊内的BVVD直接死。
    base_dir=扇形0°朝向(弧度, 屏幕坐标); boom_ang=(负界,正界)顺时针展开。
    jet_n=爆炸次数(引信触发后循环判定几遍): 0=不爆, 1=一次, 2=串联(前股
    完全判完、板真删了再算后股), 3=三连…股间顺序生效(后股跟着前股开洞)。"""
    if d["boom_ang"] is None or jet_n <= 0 or not d["boom_pen"]:
        return                     # 无扇形/爆炸0次/爆炸穿深0(如纯钢针): 什么都不发生
    r = d["blast"]
    if r <= 0:
        r = BLAST_MIN_M * PX_PER_M      # 无装药破甲: 保底喷BLAST_MIN_M一圈
    a0d, a1d = d["boom_ang"]
    a0 = base_dir + math.radians(a0d)   # 始边
    full = (a1d - a0d) >= 359.9         # 0-360全圆
    pen0 = d["boom_pen"]
    plates = g["plates"]
    pigs = g["pigs"]
    dead_pigs = []                      # 全程被杀的BVVD(跨股累计)
    for _jn in range(max(0, jet_n)):    # 爆炸次数: 0=不爆; 股间顺序(前股完全判完再算后股)
        reaches = [0.0] * JET_RAYS      # 每条射线画到的距离(每股独立一张扇形动画)
        round_plates = []               # 本股炸毁的板(股内对所有小扇可见性不变)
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
            for tt, pl in hits:
                eff = pl.eff_he()       # 爆炸逐层用爆炸穿深等效(=动能等效×he_pen)
                if rem > eff:           # 爆炸穿深>板爆炸等效厚度(不考虑角度等效)
                    if pl not in round_plates:
                        round_plates.append(pl)
                    rem = (rem - eff) / 2.0   # 扣板厚再减半
                else:
                    reach = tt          # 穿不透: 射线截断在此板
                    break
            reaches[i] = reach
            # 射线杀伤BVVD(只到截断点为止, 板后BVVD受装甲保护不会隔板被杀)
            ex, ey = x + rdx * reach, y + rdy * reach
            for p in pigs:
                if p.alive and p not in dead_pigs and \
                   seg_dist(p.x, p.y, x, y, ex, ey) < JET_KILL:
                    dead_pigs.append(p)
        # ---- 本股收尾: 统一生效+渲染本轮扇形, 再进下一股 ----
        for pl in round_plates:         # 本股战果立即生效: 串联下一股对"前股开洞后"的构型判定
            pl.alive = False
            # 视觉残留: 板先画到该股扇形整个放完(JET_SEQ_GAP×股序+JET_T帧)才消失,
            # 扇形"吃"装甲的过程看得见(判定/物理仍当帧生效, 不受影响)
            pl.ghost = max(pl.ghost, JET_SEQ_GAP * _jn + JET_T)
        # 全圆(榴弹类)补充: 圆内BVVD无死角杀伤(36条射线采样有间隙);
        # 隔板保护: 爆心→BVVD连线被"本股没炸掉的存活板"挡住则炸不到
        if full:
            for p in pigs:
                if p.alive and p not in dead_pigs and \
                   math.dist((x, y), (p.x, p.y)) < r and \
                   not any(pl.alive and pl not in round_plates and
                           seg_seg_dist((x, y), (p.x, p.y),
                                        pl.p1, pl.p2) < pl.w / 2
                           for pl in plates):
                    dead_pigs.append(p)
        # 本股未穿提示: 全部射线被截断且一块板都没炸掉 → 扇形整体未穿
        if pen0 > 0 and not round_plates and min(reaches) < r - 1.0:
            add_float("未穿!", x, y - 24, C_RED)
        # 扇形可视化(每股一张): 第n股起始帧=-JET_SEQ_GAP×n, 帧差单独可调 —
        # 调小=两股重叠更连贯, ≥JET_T=前股画完后股才出现: 统一黄橙填充
        # 扇(全圆=36小扇拼满的整圆), 逐射线画到截断处; 不再另画圆形爆炸动画 —
        # 显示的就是判定用的扇形本身
        g["jets"].append([x, y, r, a1d - a0d, FAN_COL, a0,
                          -JET_SEQ_GAP * _jn, reaches])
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


def plates_fall(plates):
    """装甲板无支撑坠落+板间碰撞支撑(细化): 板体线段与下方其他板体线段
    距离≤两板半厚之和+2 → 算被托住(任意角度交叉/搭接都成立)。
    无支撑整板下落速度与BVVD空中的下落一致(匀加速 vy+=0.4);
    落到支撑面上贴住停稳。吸附型装甲(爆反, armors.csv snap=1)焊死不下坠。"""
    for pl in plates:
        if not pl.alive or pl.ar.get("snap"):
            continue
        seg1 = pl.p1, pl.p2
        half1 = pl.w / 2
        low = max(pl.p1, pl.p2, key=lambda e: e[1])     # 最低端点
        sup = None
        if low[1] >= GROUND - 6:                 # 端点离地面6px内算落地支撑
            sup = GROUND
        else:
            for o in plates:
                if o is pl or not o.alive or o.ar.get("snap"):
                    continue    # 吸附型(爆反)不与任何物体有力的作用: 不托任何板
                seg2 = o.p1, o.p2
                # 用户口径: 只要与任何物体接触就有支撑(任意角度交叉/搭接都成立)。
                # 方向用接触点判: 对方板上离本板端点最近的接触点不高于本板中心
                # → 是"在下面托着"(排除挂在他板下沿)
                if seg_seg_dist(*seg1, *seg2) < half1 + o.w / 2 + 2:
                    c1 = seg_closest(pl.p1[0], pl.p1[1], o.p1[0], o.p1[1],
                                     o.p2[0], o.p2[1])
                    c2 = seg_closest(pl.p2[0], pl.p2[1], o.p1[0], o.p1[1],
                                     o.p2[0], o.p2[1])
                    cp = c1 if math.dist(pl.p1, c1) <= math.dist(pl.p2, c2) else c2
                    if cp[1] >= pl.cy - 2:
                        sup = o.top_edge()[1] if sup is None else \
                            min(sup, o.top_edge()[1])
        if sup is not None:
            # 有支撑: 若还在下落中, 平移贴住支撑面后停住
            if getattr(pl, "vy", 0.0):
                pl.cy += sup - low[1] if sup - low[1] < 8 else 0
                pl.vy = 0.0
                a = math.radians(pl.ang)
                dx, dy = math.cos(a) * pl.ln / 2, math.sin(a) * pl.ln / 2
                pl.p1 = (pl.cx - dx, pl.cy - dy)
                pl.p2 = (pl.cx + dx, pl.cy + dy)
        else:
            # 无支撑: 匀加速下落(与BVVD同款 vy+=0.4), 端点重算
            pl.vy = getattr(pl, "vy", 0.0) + 0.4
            pl.cy += pl.vy
            a = math.radians(pl.ang)
            dx, dy = math.cos(a) * pl.ln / 2, math.sin(a) * pl.ln / 2
            pl.p1 = (pl.cx - dx, pl.cy - dy)
            pl.p2 = (pl.cx + dx, pl.cy + dy)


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
    # ---- 爆反(ERA): 一次性, 被任何弹种命中即引爆自身报废(用户口径)。
    #      顺序关键: 瞬发起爆时先 explode 再 consume_hit — explode同步跑完全部
    #      射流判定, 爆反全程可见(射线扫到它按爆炸等效拦/扣), 判完才报废;
    #      若先标死, 射线绕过它直击身后装甲。非瞬发(动能/延时引信): 接触即
    #      扣穿深+当场报废, 弹继续飞(账不清等下一次 — 纯动能弹不起爆就赖账了)
    if pl.arn == "爆反":
        sparks_local(g, cx, cy, 8, (255, 170, 60))
        g["booms"].append([cx, cy, 18, 0])
        if instant:
            sh.state = "done"
            boom_dir = 0.0 if sh.d["boom_world"] else math.atan2(uy, ux)
            explode(cx, cy, sh.d, boom_dir, jet_n=max(0, int(sh.d.get("jet_n", 1))))
            pl.consume_hit()             # 判定完全结束后才报废(射线全程可见)
            return True
        sh.worn += min(max(sh.pen(), sh.d["boom_pen"]),
                       pl.eff_he())      # 爆反削穿深按其爆炸等效(=动能等效×he_pen)
        pl.consume_hit()                 # 剩1次 → 扣到0=被炸飞(一次性)
        return False                     # 弹不消耗, 减穿深后继续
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
        sh.x = cx + nx * (pl.w / 2 + 14)
        sh.y = cy + ny * (pl.w / 2 + 14)
        add_float("跳弹!", cx, cy - 24, C_BLUE)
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
    add_float("未穿!", cx, cy - 24, C_RED)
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
    音效: sound/soundeffect/<name>.mp3|wav|ogg 按需触发(缺文件=不响)。
    事件→文件对照: 发射=launch · 爆炸/射流=boom · 击穿=penetrate ·
    未穿/跳弹=nonpen · BVVD阵亡=bvvdboom · 导弹推进=导弹飞行。"""
    out = {"ok": False, "bgm": [], "fx": {}}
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


def main():
    global BVVD_IMG
    os.environ["SDL_IME_SHOW_UI"] = "1"   # 输入法候选框跟随光标显示(改名打拼音用)
    pygame.init()
    # 固定1920x1080窗口; 真1:1像素, 世界坐标随分辨率扩展
    window = apply_disp()
    pygame.display.set_caption("angry3bm60")
    pygame.key.stop_text_input()  # 屏蔽输入法，防止中文输入法吞掉按键
    # 逻辑画布=窗口同尺寸Surface: 所有绘制/事件坐标都是原生像素, 无任何缩放
    screen = pygame.Surface((W, H))

    def to_logic(mx, my):
        """物理窗口坐标 → 逻辑画布坐标: 画面等比缩放, 逆缩放换算。"""
        if WIN_W == W and WIN_H == H:
            return mx, my
        return mx * W / WIN_W, my * H / WIN_H
    clock = pygame.time.Clock()
    # 字体: 直接加载随包分发的 font/ 字体文件, 不走 SysFont —— SysFont 首次调用会扫注册表
    # 全部字体, 个别机器注册表里某条字体值是整数(REG_DWORD), pygame 拿它当路径
    # splitext 就崩(打包 exe 后尤其常见); 字体文件放包里则彻底不碰注册表, 换机器也不缺字体
    def load_font(size, bold=False):
        names = ("msyhbd.ttc",) if bold else ("msyh.ttc",)
        for name in names:
            path = os.path.join(BASE, "font", name)
            if os.path.isfile(path):
                try:
                    return pygame.font.Font(path, size)
                except pygame.error:
                    continue
        for name in ("msyh.ttc", "msyhbd.ttc" if bold else "msyh.ttf",
                     "simhei.ttf", "simsun.ttc", "arial.ttf"):   # 兜底: 系统字体
            path = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts", name)
            if os.path.isfile(path):
                try:
                    return pygame.font.Font(path, size)
                except pygame.error:
                    continue
        return pygame.font.Font(None, size)   # 最后兜底: pygame 内置字体
    font = load_font(18)
    small = load_font(14)
    mid = load_font(22, bold=True)
    big = load_font(50, bold=True)

    BVVD_IMG = pygame.image.load(os.path.join(PIC, "bvvd.png")).convert_alpha()

    AUD = init_audio()               # BGM循环+音效(缺文件静默)

    # 弹丸贴图(pic弹图朝上, 缩到34px; 带"="的说明图只用于UI, 飞行弹丸用等号前的本体图)
    SPRITES = {d["img"]: load_pic(d["img"].split("=")[0] + (".png" if "=" in d["img"] else ""), 34)
               for d in SHELLS}
    MINI = {d["name"]: compose_icon(d, 30, top=True) for d in SHELLS}
    BIG_ICON = {d["name"]: compose_icon(d, 120, top=True) for d in SHELLS}
    DETAIL_TOP = {}
    for d in SHELLS:
        ov = DETAIL_OVERRIDE.get(d["typ"])
        DETAIL_TOP[d["name"]] = load_pic(ov, 120) if ov else load_pic(d["img"], 120)

    levels = load_levels()
    cur_level = 0
    mode = "menu"            # menu | select | play | edit
    sel = 0
    info_open = False
    bgm_on = True            # BGM开关(右下角音符按钮, 进游戏默认开启)
    ed = {"tool": "plate", "T": 100, "r": 18, "drag": None, "saved": 0, "arn": 0,
          "rename": None,          # rename=None非输入态, 字符串=改名输入缓冲
          "ammo_open": False}      # 弹药设置面板开(左库点加/右舱点删)
    g = {}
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
        plates, pigs, ammo = spawn_level(levels[cur_level], SPRITES)
        # 选弹按本关弹舱重置: 上一关的sel若本关没有(或已被删/0发), 回到本关第一个可用弹
        nonlocal sel
        _have = [i for i, dd in enumerate(SHELLS) if ammo.get(dd["name"], 0) > 0]
        sel = _have[0] if _have else 0
        g.update(plates=plates, pigs=pigs, ammo=ammo,
                 shell=Shell(SHELLS[sel], SPRITES[SHELLS[sel]["img"]]),
                 over=None, booms=[], floats=[], jets=[], parts=[], aim=None,
                 _aud=AUD)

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
        _fx = {"击穿": "penetrate", "未穿": "nonpen", "跳弹": "nonpen",
               "砸死": "bvvdboom"}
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
                # 限6字符(汉字/字母都按1个算)
                if len(ed["rename"]) + len(e.text) <= 6:
                    ed["rename"] += e.text
                ed["ime"] = ""                 # 上屏后清组词缓冲
            elif e.type == pygame.KEYDOWN:
                if mode == "edit" and ed.get("rename") is not None and \
                        sc == pygame.KSCAN_ESCAPE:
                    ed["ime"] = ""
                sc = e.scancode
                if mode == "menu":
                    if sc == pygame.KSCAN_RETURN or sc == pygame.KSCAN_SPACE:
                        mode = "select"
                elif mode == "select":
                    if sc == pygame.KSCAN_ESCAPE:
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
                        mode = "select"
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
                                lv["name"] = ed["rename"].strip()[:6]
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
                    elif sc == pygame.KSCAN_1:
                        ed["tool"] = "plate"
                    elif sc == pygame.KSCAN_2:
                        ed["tool"] = "pig"
                    elif sc == pygame.KSCAN_3:
                        ed["tool"] = "erase"
            elif e.type == pygame.WINDOWRESIZED:
                sync_window()            # 画面在绘制段按窗口尺寸等比缩放
            elif e.type == pygame.MOUSEWHEEL:
                if mode == "select":           # 选关: 上下翻卡牌页
                    g["select_scroll"] = max(0, g.get("select_scroll", 0) - e.y)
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
                        ed["slot_scroll"] = max(0, ed.get("slot_scroll", 0) - e.y)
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
                    elif new_r and new_r.collidepoint(pos) and len(levels) < 8:
                        levels.append(empty_level())
                        save_levels(levels)
                        ed["cur"] = len(levels) - 1
                        set_cur_level(len(levels) - 1)
                    elif pos[1] < 60 or pos[1] > GROUND:
                        pass                     # 顶部按钮区/地面下不画板
                    elif ed["tool"] == "plate":
                        # 等效厚度调节(用户口径, 所有装甲无上限):
                        # 上滚且>=20 → +10; 上滚且<20 → +1; 下滚反之
                        d_ = 10 if ed["T"] >= 20 else 1
                        ed["T"] = max(1, ed["T"] + (d_ if e.y > 0 else -d_))
                    else:
                        ed["r"] = max(10, min(30, ed["r"] + (2 if e.y > 0 else -2)))
            elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                pos = to_logic(*e.pos)
                # 右下角BGM音符开关(全模式常驻可用)
                if bgm_btn().collidepoint(pos):
                    bgm_on = not bgm_on
                    if not bgm_on:
                        pygame.mixer.music.stop()
                    continue
                if mode == "menu":
                    btns = g.get("_menu_btns", [])
                    if len(btns) > 1:
                        if btns[0].collidepoint(pos):
                            mode = "select"
                        elif btns[1].collidepoint(pos):
                            mode = "edit"
                            ed.setdefault("cur", 0)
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
                                lv["name"] = ed["rename"].strip()[:6]
                            ed["rename"] = None
                            ed["ime"] = ""
                            save_levels(levels)
                            ed["saved"] = 90
                            pygame.key.stop_text_input()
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
                        ed["rename"] = lv_name_safe(levels, ed.get("cur", 0))[:6]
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
                    for i, (_, key) in enumerate([("1 装甲", "plate"), ("2 BVVD", "pig"),
                                                  ("3 删除", "erase")]):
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
                            elif new_r and new_r.collidepoint(pos) and len(levels) < 8:
                                levels.append(empty_level())
                                save_levels(levels)
                                ed["cur"] = len(levels) - 1
                                set_cur_level(len(levels) - 1)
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
                                                        ed["T"])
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
                            elif ed["tool"] == "erase":
                                lv = levels[ed.get("cur", 0)]
                                # 删除命中: 鼠标→关卡坐标系再判
                                epx, epy = pos[0] - RES_X, pos[1] - RES_Y
                                for q in lv["pigs"][:]:
                                    if math.dist((epx, epy),
                                                 (q["x"], q.get("y", GROUND - q["r"] - RES_Y))) < q["r"] + 10:
                                        lv["pigs"].remove(q)
                                        break
                                else:
                                    for p in lv["plates"][:]:
                                        if plate_point_hit(p, epx, epy):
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
                elif mode == "edit" and ed.get("drag"):
                    if len(ed["drag"]) < 4:
                        ed["drag"] = None
                        continue
                    x0, y0, x1, y1 = ed["drag"]
                    ed["drag"] = None
                    if math.hypot(x1 - x0, y1 - y0) > 20:
                        lv = levels[ed.get("cur", 0)]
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
            t1 = big.render("愤怒的3bm60", True, BLACK)
            screen.blit(t1, t1.get_rect(center=(W // 2, 170)))
            btns = [pygame.Rect(W // 2 - 130, 280, 260, 54),
                    pygame.Rect(W // 2 - 130, 350, 260, 54)]
            for r_, txt, col in zip(btns, ("开始作战", "关卡设计"),
                                    (YELLOW, (170, 220, 250))):
                pygame.draw.rect(screen, col, r_, border_radius=10)
                pygame.draw.rect(screen, BLACK, r_, 3, border_radius=10)
                tt = mid.render(txt, True, BLACK)
                screen.blit(tt, tt.get_rect(center=r_.center))
            g["_menu_btns"] = btns

        elif mode == "select":
            t1 = big.render("选择关卡", True, BLACK)
            screen.blit(t1, t1.get_rect(center=(W // 2, 80)))
            # 关卡卡牌(用户口径: 只写"1.名字", 不写详情/点击开始; 无新建按钮)。
            # 超过一屏可上下滚动(select_scroll=顶部可见卡号)
            cols, card_w, card_h = 4, 190, 120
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
                tt = mid.render(f"{i + 1}.{lv.get('name', '?')}", True, BLACK)
                screen.blit(tt, (r_.x + 12, r_.y + 12))
                g["_select_rects"][i] = r_
            if _max_off > 0:                            # 滚动条(右侧细条)
                _sb = max(20, int(2 * (card_h + 24) * 2 / (rows * (card_h + 24))))
                _sy = 200 + int((2 * (card_h + 24) - _sb) *
                                (_sel_scroll / _max_off))
                pygame.draw.rect(screen, (150, 150, 150), (W - 14, _sy, 4, _sb))
            tip = small.render("点击关卡卡牌开始作战 · 滚轮翻页 · ESC返回主菜单", True, (90, 90, 90))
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
            # 现有板/BVVD(用游戏同款绘制; 关卡900坐标→屏幕平移+RES_X/RES_Y)
            tmp_plates = [Plate(p["cx"] + RES_X, p["cy"] + RES_Y, p["ln"], p["t"],
                                p.get("ang", 0), p.get("arn", "轧压均质"), p.get("eq"))
                          for p in lv["plates"]]
            emx, emy = _LOGIC_MOUSE
            hover_i = -1
            if ed["tool"] == "erase":
                for i, p in enumerate(lv["plates"]):
                    if plate_point_hit(p, emx - RES_X, emy - RES_Y):
                        hover_i = i     # 只高亮鼠标正压着的那一块
                        break
            for pl in tmp_plates:
                pl.draw(screen, small, hover=False)
            if hover_i >= 0:
                tmp_plates[hover_i].draw(screen, small, hover=True)
                # 厚度标注(鼠标右侧, 最上层): 材质名+最终等效穿深(只显结果, 橙字白描边)
                _hp = tmp_plates[hover_i]
                _lbl = f"{_hp.arn} {_hp.eff_ke():g}mm"
                _lv = small.render(_lbl, True, C_HOVER)
                for _dx, _dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    screen.blit(small.render(_lbl, True, (255, 255, 255)),
                                (emx + 16 + _dx, emy - 10 + _dy))
                screen.blit(_lv, (emx + 16, emy - 10))
            for q in lv["pigs"]:
                ic = pygame.transform.smoothscale(BVVD_IMG, (int(q["r"] * 2.2),) * 2)
                qy = (q["y"] + RES_Y) if q.get("y") is not None else GROUND - q["r"]
                screen.blit(ic, ic.get_rect(center=(q["x"] + RES_X, qy)))
            # 正在拖拽的板预览(拖拽坐标已存关卡系, 绘制时平移)
            if ed.get("drag") and len(ed["drag"]) == 4:
                x0, y0, x1, y1 = ed["drag"]
                sx0, sy0, sx1, sy1 = x0 + RES_X, y0 + RES_Y, x1 + RES_X, y1 + RES_Y
                pygame.draw.line(screen, C_ORANGE, (sx0, sy0), (sx1, sy1), max(2, int(round(ed["T"] * MM2PX))))
                pygame.draw.circle(screen, C_ORANGE, (sx0, sy0), 5)
                ln = round(math.hypot(x1 - x0, y1 - y0))
                ang = round(math.degrees(math.atan2(y1 - y0, x1 - x0)))
                info = small.render(f"长{ln}px 厚{ed['T']}mm 角{ang}°", True, C_ORANGE)
                screen.blit(info, (sx1 + 12, sy1 - 24))
            # 工具栏
            tools = [("1 装甲", "plate"), ("2 BVVD", "pig"), ("3 删除", "erase")]
            for i, (txt, key) in enumerate(tools):
                r_ = pygame.Rect(10 + i * 110, 80, 100, 28)
                cur = ed["tool"] == key
                pygame.draw.rect(screen, YELLOW if cur else (200, 200, 200),
                                 r_, border_radius=6)
                pygame.draw.rect(screen, BLACK, r_, 2, border_radius=6)
                tt = small.render(txt, True, BLACK)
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
                    mt = small.render(nm, True, BLACK)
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
                                    "爆反", ed["T"])
                    if snap is not None:
                        demo = Plate(snap["cx"] + RES_X, snap["cy"] + RES_Y,
                                     snap["ln"], snap["t"], snap["ang"], "爆反",
                                     snap.get("eq"))
                        demo.draw(screen, small)
                    else:
                        screen.blit(small.render("✕ 只能贴在装甲板或BVVD上", True, C_RED),
                                    (emx + 14, emy - 24))
            # 参数读出(装甲=右上角只显等效厚度; 材质名已在下方材质条里)
            if ed["tool"] == "plate":
                prm = f"T={ed['T']}mm"
                _pt = font.render(prm, True, BLACK)
                screen.blit(_pt, _pt.get_rect(topright=(W - 10, 116)))
            else:
                prm = f"BVVD半径 r={ed['r']}"
                screen.blit(font.render(prm, True, BLACK), (10, 116))
            # 关卡槽位按钮(横向滚动: ed["slot_scroll"]=最左可见槽位)
            _sv = W // 130 - 2                     # 可视槽位数(留右侧空隙)
            ed["slot_scroll"] = max(0, min(ed.get("slot_scroll", 0),
                                           max(0, len(levels) - 1)))
            g["_ed_slots"] = {}
            for i, l in enumerate(levels):
                if i < ed["slot_scroll"] or i >= ed["slot_scroll"] + _sv:
                    continue
                r_ = pygame.Rect(10 + (i - ed["slot_scroll"]) * 130, 10, 120, 30)
                cur = i == ed.get("cur", 0)
                pygame.draw.rect(screen, YELLOW if cur else (220, 220, 220), r_, border_radius=6)
                pygame.draw.rect(screen, BLACK, r_, 2, border_radius=6)
                tt = small.render(f"{i + 1}.{l.get('name', '')[:8]}", True, BLACK)
                screen.blit(tt, (r_.x + 6, r_.y + 6))
                g["_ed_slots"][i] = r_
            if len(levels) < 8:
                # 新建按钮锁定在4号槽右侧(用户口径: 不随关卡数右移, 少于4关也固定)
                _nx = 10 + 4 * 130 - ed["slot_scroll"]
                r_ = pygame.Rect(_nx, 10, 60, 30)
                if r_.right > 10:               # 滚出可视区就不画
                    pygame.draw.rect(screen, (200, 230, 200), r_, border_radius=6)
                    pygame.draw.rect(screen, BLACK, r_, 2, border_radius=6)
                    tt = small.render("＋新建", True, BLACK)
                    screen.blit(tt, (r_.x + 6, r_.y + 6))
                    g["_ed_new"] = r_
            if ed["saved"] > 0:
                ed["saved"] -= 1
                screen.blit(mid.render("已保存 ✓", True, (30, 140, 50)), (W - 120, 12))
            # 改名/删关/弹药按钮(第二行, 槽位行下方)
            _rb = pygame.Rect(10, 46, 56, 26)
            _db = pygame.Rect(72, 46, 56, 26)
            _ab = pygame.Rect(134, 46, 56, 26)
            pygame.draw.rect(screen, (200, 220, 250), _rb, border_radius=6)
            pygame.draw.rect(screen, BLACK, _rb, 2, border_radius=6)
            screen.blit(small.render("改名", True, BLACK),
                        (_rb.x + 8, _rb.y + 5))
            pygame.draw.rect(screen, (250, 200, 200), _db, border_radius=6)
            pygame.draw.rect(screen, BLACK, _db, 2, border_radius=6)
            screen.blit(small.render("删关", True, BLACK),
                        (_db.x + 8, _db.y + 5))
            pygame.draw.rect(screen, (210, 240, 210), _ab, border_radius=6)
            pygame.draw.rect(screen, BLACK, _ab, 2, border_radius=6)
            screen.blit(small.render("弹药", True, BLACK),
                        (_ab.x + 8, _ab.y + 5))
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
                screen.blit(font.render("左: 全部弹种(点击=加入右舱1发) · 右: 本关弹舱(点击=移除) · 滚轮滚动",
                                        True, BLACK), (_pan.x + 14, _pan.y + 8))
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
                    screen.blit(font.render(_dd["name"], True, BLACK),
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
                screen.blit(small.render(f"本关弹舱 ×{len(_bay)}(点击移除)", True, (90, 90, 90)),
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
                    _gone = _dd is None       # 弹种已从shells.csv删除: 灰显仍可点删
                    pygame.draw.rect(screen, (225, 225, 225) if _gone else (200, 235, 200),
                                     _cell, border_radius=5)
                    pygame.draw.rect(screen, BLACK, _cell, 1, border_radius=5)
                    _icn = MINI.get(_nm)
                    if _icn:
                        screen.blit(_icn, _icn.get_rect(midleft=(_cell.x + 3, _cell.centery)))
                    _nm_txt = f"{_bi + 1}.{_nm}" + ("(已删除弹种)" if _gone else "")
                    screen.blit(small.render(_nm_txt, True, (150, 150, 150) if _gone else BLACK),
                                (_cell.x + 36, _cell.y + 5))
                    g["_ed_bay_rows"][_bi] = _cell
                if _boff > 0:
                    _sb = max(10, int(_RH * _RH / _bay_h))
                    _sbx = min(ed["bay_scroll"] / _boff, 1.0)
                    pygame.draw.rect(screen, (150, 150, 150),
                                     (_RX + _RW - 3, _RY + int((_RH - _sb) * _sbx), 3, _sb))
                screen.blit(small.render("点左加弹 · 点右删弹 · 出战弹药=弹舱实载", True,
                                        (120, 120, 120)),
                            (_pan.x + 14, _pan.bottom - 22))
                # ---- 悬停信息卡: 左栏弹种上停≥2秒弹出, 移开即消失 ----
                _hs = ed.get("hover_show")
                if _hs is not None and 0 <= _hs < len(SHELLS):
                    _dd = SHELLS[_hs]
                    _lines = [f"{_dd['name']} ({_dd['typ']})",
                              f"初速: {_dd['v0']}" + (f" · 装药: {_dd['fill']:g}kg"
                                                      if _dd["fill"] else "")]
                    if _dd["pen"] is not None:
                        _lines.append(f"动能穿深: {_dd['pen']:g}mm")
                    if _dd["jet_pen"] is not None:
                        _lines.append(f"爆炸穿深: {_dd['jet_pen']:g}mm")
                    if _dd["blast"]:
                        _lines.append(f"爆炸半径: {_dd['blast'] / PX_PER_M:g}m")
                    _lines += _dd["trait"].replace("特性: ", "特性: ").split("·")[0:1]
                    # 尺寸随内容变化: 宽=最长行(略小于右栏300), 高=行数×20
                    _tw = min(292, max(font.size(l)[0] for l in _lines) + 16)
                    _th = len(_lines) * 20 + 10
                    _tx = _RX + (_RW - _tw) // 2        # 中心对齐右栏正中
                    _ty = _RY + _RH // 2 - _th // 2
                    _tip = pygame.Rect(_tx, _ty, _tw, _th)
                    pygame.draw.rect(screen, (255, 253, 240), _tip, border_radius=8)
                    pygame.draw.rect(screen, BLACK, _tip, 2, border_radius=8)
                    _yy = _ty + 6
                    for _ln in _lines:
                        screen.blit(small.render(_ln, True, BLACK), (_tx + 8, _yy))
                        _yy += 20
            # 改名输入框(组词中的拼音灰显在已上屏字后, 光标跟随)
            if ed.get("rename") is not None:
                _ib = pygame.Rect(W // 2 - 180, 60, 360, 34)
                pygame.draw.rect(screen, PANEL, _ib, border_radius=6)
                pygame.draw.rect(screen, YELLOW if (pygame.time.get_ticks() // 500) % 2
                                 else BLACK, _ib, 2, border_radius=6)
                _ime = ed.get("ime", "")
                screen.blit(font.render(ed["rename"], True, BLACK),
                            (_ib.x + 8, _ib.y + 8))
                _cur_x = _ib.x + 8 + font.size(ed["rename"])[0]
                if _ime:                        # 输入法组词中的拼音(未上屏)灰显
                    _it = font.render(_ime, True, (150, 150, 150))
                    screen.blit(_it, (_cur_x, _ib.y + 8))
                    _cur_x += _it.get_width()
                screen.blit(font.render("|", True, BLACK), (_cur_x, _ib.y + 8))
                # 候选窗锚到输入框: SDL开SDL_IME_SHOW_UI后由系统画在光标处
                pygame.key.set_text_input_rect(_ib)
                screen.blit(small.render("输入新关卡名(最多6字) · 回车确认 · ESC取消", True, (90, 90, 90)),
                            (_ib.x, _ib.y + 40))
            help1 = small.render("装甲工具: 点材质条选类型 · 装甲板类拖拽画 · 爆反点击贴附(贴装甲板/BVVD表面) · 1/2/3切工具", True, BLACK)
            help2 = small.render("S 保存到levels.json · X 清空本关 · 点槽位切关 · 改名/删关按钮 · ESC返回", True, BLACK)
            screen.blit(help1, (10, H - 52))
            screen.blit(help2, (10, H - 28))

        # 右下角BGM音符开关(全模式常驻)
        if mode != "play":               # play模式在handle_play里已画(盖在胜负层上)
            draw_bgm_btn(screen, bgm_on)
        # 逻辑画布900×600 → 窗口: 自由拖拽窗口大小, 画面等比缩放锁3:2比例
        if WIN_W == W and WIN_H == H:
            window.blit(screen, (0, 0))
        else:
            k = min(WIN_W / W, WIN_H / H)
            tw, th = int(W * k), int(H * k)
            # smoothscale要求目标surface尺寸==给定尺寸; RESIZABLE的display
            # surface=窗口真实大小(933×601这类任意值), 直接当目标必炸。
            # 不传dst=每次返回新surface再blit(多余部分黑边)。
            _scaled = pygame.transform.smoothscale(screen, (tw, th))
            window.fill((0, 0, 0))           # 3:2外黑边
            window.blit(_scaled, (0, 0))
        pygame.display.flip()
        tick_bgm(AUD, bgm_on)            # BGM循环轮播(播完切下一首; 关=停)
        clock.tick(60)
    pygame.quit()





def plate_point_hit(p, px, py, pad=6.0):
    """鼠标逻辑坐标是否点在关卡板dict的板体矩形内(旋转AABB, 板局部坐标判定)。
    悬停高亮与删除命中共用此判定, 保证点哪块高亮哪块、删哪块。"""
    a = math.radians(p.get("ang", 0))
    ca, sa = math.cos(a), math.sin(a)
    dx, dy = px - p["cx"], py - p["cy"]
    lx = dx * ca + dy * sa          # 板局部: 沿长轴
    ly = -dx * sa + dy * ca         # 板局部: 沿法向(厚)
    w = max(2.0, p["t"] * MM2PX)             # 与Plate.w同款(mm×换算系数)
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
ERA_BODY_MM = 50     # 爆反块体几何厚度(mm): 与armors.csv爆反*50固定块体一致; 滚轮调的"等效厚度"不改块体
ERA_T_DEFAULT = 30   # 爆反默认等效厚度mm(滚轮可调, 只进判定eq字段不进块体t)
ERA_GAP = 2          # 爆反块之间最小间距(px)


def era_snap(pos, plates, pigs, arn="爆反", T=None):   # T=滚轮等效厚度, 存eq字段
    """爆反块吸附放置: 找鼠标附近可贴附的表面 → 返回关卡板dict或None。
    贴钢板: 中心吸附到板长轴上最近点, 角度=板角(严格平行); 沿板长轴错开已有块。
    贴BVVD头: 中心吸附到圆周上(头的外侧), 切向角度=圆周切向。
    块体几何厚度固定ERA_BODY_MM(外观); 滚轮调的T存进eq字段=判定用等效厚度。
    都贴不上 → None(悬空爆反不允许)。"""
    px, py = pos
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
            host_hw = max(2.0, p.get("t", 0) * MM2PX) / 2.0   # 宿主板半厚(px)
            era_hw = ERA_BODY_MM * MM2PX / 2.0                # 爆反块体半厚(px)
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
            era_hw = ERA_BODY_MM * MM2PX / 2.0
            bx = qx + math.cos(ang_p) * (q["r"] + era_hw)
            by = qy + math.sin(ang_p) * (q["r"] + era_hw)
            tang = math.degrees(ang_p) + 90           # 切向
            return dict(cx=round(bx, 1), cy=round(by, 1), ln=ERA_LN,
                        t=ERA_BODY_MM, eq=T or ERA_T_DEFAULT, ang=tang, arn=arn)
    return None

if __name__ == "__main__":
    main()
