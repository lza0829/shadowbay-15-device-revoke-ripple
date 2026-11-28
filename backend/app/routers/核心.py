import json
import uuid

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.db import 互斥失败, 写事务, 连接, 预置目录
from app.modules import 设备吊销涟漪 as 涟漪
from app.seed import 现在

api = APIRouter()


def 行(r):
    return dict(r) if r is not None else None


def _读预置(名: str) -> dict:
    p = 预置目录 / f"{名}.json"
    if not p.exists():
        raise HTTPException(404, f"缺少预置 {名}")
    return json.loads(p.read_text(encoding="utf-8"))


def _设备状态(设备键: str):
    c = 连接()
    try:
        return c.execute("SELECT * FROM 设备册 WHERE 设备键=?", (设备键,)).fetchone()
    finally:
        c.close()


@api.get("/健康")
def 健康():
    return {"ok": True, "服务": "影湾"}


@api.get("/总览")
def 总览():
    c = 连接()
    out = {
        "设备": c.execute("SELECT COUNT(*) n FROM 设备册").fetchone()["n"],
        "在线": c.execute("SELECT COUNT(*) n FROM 设备册 WHERE 在线='在线'").fetchone()["n"],
        "已吊销": c.execute("SELECT COUNT(*) n FROM 设备册 WHERE 吊销态='已吊销'").fetchone()["n"],
        "影子已齐": c.execute("SELECT COUNT(*) n FROM 影子台 WHERE 对齐态='已齐'").fetchone()["n"],
        "在途指令": c.execute("SELECT COUNT(*) n FROM 指令廊 WHERE 状态='在途'").fetchone()["n"],
        "作废指令": c.execute("SELECT COUNT(*) n FROM 指令廊 WHERE 状态='作废'").fetchone()["n"],
        "积压补投": c.execute("SELECT COUNT(*) n FROM 补投条 WHERE 状态='积压'").fetchone()["n"],
        "凭证轮次": c.execute("SELECT COUNT(*) n FROM 凭证轮").fetchone()["n"],
        "空桩": c.execute("SELECT COUNT(*) n FROM 空桩").fetchone()["n"],
    }
    c.close()
    return out


@api.get("/空桩")
def 空桩列表():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 空桩 ORDER BY 名").fetchall()]
    c.close()
    return rows


@api.get("/设备册")
def 列设备():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 设备册 ORDER BY 更新时 DESC").fetchall()]
    c.close()
    return rows


class 设备入(BaseModel):
    设备键: str
    别名: str
    凭证指纹: str = "fp-init"


@api.post("/设备册")
def 写设备(body: 设备入):
    """登记/更新设备。已吊销设备的重登被拒：吊销不可逆，必须显式解吊。"""
    try:
        with 写事务() as c:
            旧 = c.execute("SELECT * FROM 设备册 WHERE 设备键=?", (body.设备键,)).fetchone()
            if 旧 and 旧["吊销态"] == 涟漪.已吊销:
                raise 涟漪.涟漪违规(
                    409,
                    f"设备已吊销（吊销时刻 {旧['吊销时']}）；吊销不可逆，重登未生效，请先显式解吊",
                )
            ts = 现在()
            if 旧:
                c.execute(
                    "UPDATE 设备册 SET 别名=?, 凭证指纹=?, 更新时=? WHERE 设备键=?",
                    (body.别名, body.凭证指纹, ts, body.设备键),
                )
            else:
                c.execute(
                    "INSERT INTO 设备册(设备键,别名,在线,凭证指纹,入册时,更新时) "
                    "VALUES(?,?,'离线',?,?,?)",
                    (body.设备键, body.别名, body.凭证指纹, ts, ts),
                )
                c.execute(
                    "INSERT INTO 影子台(设备键,期望载荷,上报载荷,对齐态,期望版,上报版,更新时) "
                    "VALUES(?,'{}','{}','未齐',0,0,?)",
                    (body.设备键, ts),
                )
    except 涟漪.涟漪违规 as e:
        raise HTTPException(e.码, e.文案) from e
    except 互斥失败 as e:
        raise HTTPException(503, f"写事务互斥失败，未登记：{e}") from e
    return {"ok": True, "设备键": body.设备键}


class 吊销入(BaseModel):
    设备键: str
    策略: str | None = None
    原因: str = ""


@api.post("/设备册/吊销")
def 吊销设备(body: 吊销入):
    try:
        with 写事务() as c:
            结果 = 涟漪.吊销(c, body.设备键, body.策略, body.原因)
    except 涟漪.涟漪违规 as e:
        raise HTTPException(e.码, e.文案) from e
    except 互斥失败 as e:
        raise HTTPException(503, f"吊销与并发写互斥，吊销未生效：{e}") from e
    return 结果


class 解吊入(BaseModel):
    设备键: str
    说明: str = ""


@api.post("/设备册/解吊")
def 解吊设备(body: 解吊入):
    try:
        with 写事务() as c:
            结果 = 涟漪.解吊(c, body.设备键, 说明=body.说明)
    except 涟漪.涟漪违规 as e:
        raise HTTPException(e.码, e.文案) from e
    except 互斥失败 as e:
        raise HTTPException(503, f"解吊与并发写互斥，未生效：{e}") from e
    return 结果


@api.get("/设备册/吊销查验")
def 吊销查验(设备键: str):
    c = 连接()
    try:
        结果 = 涟漪.查验(c, 设备键)
    except 涟漪.涟漪违规 as e:
        raise HTTPException(e.码, e.文案) from e
    finally:
        c.close()
    return 结果


@api.get("/吊销涟漪")
def 列涟漪(设备键: str | None = None):
    c = 连接()
    if 设备键:
        rows = c.execute(
            "SELECT * FROM 吊销涟漪 WHERE 设备键=? ORDER BY rowid", (设备键,)
        ).fetchall()
    else:
        rows = c.execute("SELECT * FROM 吊销涟漪 ORDER BY rowid").fetchall()
    c.close()
    return [行(r) for r in rows]


@api.get("/吊销审计")
def 列审计(设备键: str | None = None):
    c = 连接()
    if 设备键:
        rows = c.execute(
            "SELECT * FROM 吊销审计 WHERE 设备键=? ORDER BY rowid", (设备键,)
        ).fetchall()
    else:
        rows = c.execute("SELECT * FROM 吊销审计 ORDER BY rowid").fetchall()
    c.close()
    return [行(r) for r in rows]


@api.get("/影子台")
def 列影子():
    c = 连接()
    rows = [行(r) for r in c.execute(
        "SELECT s.*, d.别名, d.在线 FROM 影子台 s LEFT JOIN 设备册 d ON d.设备键=s.设备键 "
        "ORDER BY s.更新时 DESC"
    ).fetchall()]
    c.close()
    return rows


class 期望入(BaseModel):
    设备键: str
    期望载荷: dict = Field(default_factory=dict)


@api.post("/影子台/期望")
def 写期望(body: 期望入):
    try:
        with 写事务() as c:
            设备 = c.execute("SELECT * FROM 设备册 WHERE 设备键=?", (body.设备键,)).fetchone()
            if not 设备:
                raise 涟漪.涟漪违规(400, "设备不在册")
            if 设备["吊销态"] == 涟漪.已吊销:
                raise 涟漪.涟漪违规(
                    409,
                    f"设备已吊销（吊销时刻 {设备['吊销时']}）：不可写期望，请先显式解吊",
                )
            ts = 现在()
            影 = c.execute("SELECT * FROM 影子台 WHERE 设备键=?", (body.设备键,)).fetchone()
            期望文 = json.dumps(body.期望载荷, ensure_ascii=False, sort_keys=True)
            上报文 = 影["上报载荷"] if 影 else "{}"
            对齐 = "已齐" if 期望文 == 上报文 else "未齐"
            版 = (影["期望版"] + 1) if 影 else 1
            c.execute(
                "INSERT INTO 影子台(设备键,期望载荷,上报载荷,对齐态,期望版,上报版,更新时) "
                "VALUES(?,?,?,?,?,?,?) "
                "ON CONFLICT(设备键) DO UPDATE SET 期望载荷=excluded.期望载荷,对齐态=excluded.对齐态,"
                "期望版=excluded.期望版,更新时=excluded.更新时",
                (body.设备键, 期望文, 上报文, 对齐, 版, 影["上报版"] if 影 else 0, ts),
            )
    except 涟漪.涟漪违规 as e:
        raise HTTPException(e.码, e.文案) from e
    except 互斥失败 as e:
        raise HTTPException(503, f"写期望与并发写互斥，未生效：{e}") from e
    return {"ok": True, "对齐态": 对齐, "期望版": 版}


class 上报入(BaseModel):
    设备键: str
    上报载荷: dict = Field(default_factory=dict)


@api.post("/影子台/上报")
def 写上报(body: 上报入):
    try:
        with 写事务() as c:
            设备 = c.execute("SELECT * FROM 设备册 WHERE 设备键=?", (body.设备键,)).fetchone()
            if not 设备:
                raise 涟漪.涟漪违规(400, "设备不在册")
            if 设备["吊销态"] == 涟漪.已吊销:
                raise 涟漪.涟漪违规(
                    409,
                    f"设备已吊销（吊销时刻 {设备['吊销时']}）：拒绝上报回声，请先显式解吊",
                )
            ts = 现在()
            影 = c.execute("SELECT * FROM 影子台 WHERE 设备键=?", (body.设备键,)).fetchone()
            上报文 = json.dumps(body.上报载荷, ensure_ascii=False, sort_keys=True)
            期望文 = 影["期望载荷"] if 影 else "{}"
            对齐 = "已齐" if 期望文 == 上报文 else "未齐"
            版 = (影["上报版"] + 1) if 影 else 1
            c.execute(
                "INSERT INTO 影子台(设备键,期望载荷,上报载荷,对齐态,期望版,上报版,更新时) "
                "VALUES(?,?,?,?,?,?,?) "
                "ON CONFLICT(设备键) DO UPDATE SET 上报载荷=excluded.上报载荷,对齐态=excluded.对齐态,"
                "上报版=excluded.上报版,更新时=excluded.更新时",
                (body.设备键, 期望文, 上报文, 对齐, 影["期望版"] if 影 else 0, 版, ts),
            )
            c.execute("UPDATE 设备册 SET 在线='在线', 更新时=? WHERE 设备键=?", (ts, body.设备键))
    except 涟漪.涟漪违规 as e:
        raise HTTPException(e.码, e.文案) from e
    except 互斥失败 as e:
        raise HTTPException(503, f"上报与并发写互斥，未生效：{e}") from e
    return {"ok": True, "对齐态": 对齐, "上报版": 版}


@api.get("/指令廊")
def 列指令(设备键: str | None = None, 状态: str | None = None):
    c = 连接()
    条件 = []
    参 = []
    if 设备键:
        条件.append("设备键=?")
        参.append(设备键)
    if 状态:
        条件.append("状态=?")
        参.append(状态)
    附加 = (" WHERE " + " AND ".join(条件)) if 条件 else ""
    rows = [
        行(r)
        for r in c.execute(
            f"SELECT * FROM 指令廊{附加} ORDER BY 下发时 DESC LIMIT 100", 参
        ).fetchall()
    ]
    c.close()
    return rows


class 指令入(BaseModel):
    设备键: str
    动作: str
    载荷: dict = Field(default_factory=dict)
    凭证指纹: str | None = None


@api.post("/指令廊/下发")
def 下发指令(body: 指令入):
    """下发令。已吊销设备一律拒新令，拒令入廊并带吊销时刻（失败闭，不投队列）。"""
    令号 = "CMD-" + uuid.uuid4().hex[:10]
    try:
        with 写事务() as c:
            设备 = c.execute("SELECT * FROM 设备册 WHERE 设备键=?", (body.设备键,)).fetchone()
            if not 设备:
                raise 涟漪.涟漪违规(400, "设备不在册")
            ts = 现在()
            if 设备["吊销态"] == 涟漪.已吊销:
                文案 = 涟漪.拒令文案(设备)
                c.execute(
                    "INSERT INTO 指令廊(令号,设备键,动作,载荷,状态,凭证指纹,下发时,闭环时,说明) "
                    "VALUES(?,?,?,?,'拒令',?,?,?,?)",
                    (
                        令号,
                        body.设备键,
                        body.动作,
                        json.dumps(body.载荷, ensure_ascii=False),
                        body.凭证指纹 or "",
                        ts,
                        ts,
                        文案,
                    ),
                )
                c.execute(
                    "INSERT INTO 吊销审计(事件号,设备键,动作,时刻,策略,说明) VALUES(?,?,?,?,?,?)",
                    (
                        "AUD-" + uuid.uuid4().hex[:10],
                        body.设备键,
                        "拒新令",
                        ts,
                        设备["吊销策略"],
                        f"{令号} 被拒：{文案}",
                    ),
                )
                return {"令号": 令号, "状态": "拒令", "说明": 文案, "吊销时刻": 设备["吊销时"]}

            指纹 = body.凭证指纹 or 设备["凭证指纹"]
            if 指纹 != 设备["凭证指纹"]:
                c.execute(
                    "INSERT INTO 指令廊(令号,设备键,动作,载荷,状态,凭证指纹,下发时,闭环时,说明) "
                    "VALUES(?,?,?,?,'拒令',?,?,?,?)",
                    (
                        令号,
                        body.设备键,
                        body.动作,
                        json.dumps(body.载荷, ensure_ascii=False),
                        指纹,
                        ts,
                        ts,
                        "凭证指纹与在册不符",
                    ),
                )
                return {"令号": 令号, "状态": "拒令", "说明": "凭证指纹与在册不符"}

            if 设备["在线"] == "离线":
                c.execute(
                    "INSERT INTO 指令廊(令号,设备键,动作,载荷,状态,凭证指纹,下发时,说明) "
                    "VALUES(?,?,?,?,'在途',?,?,'离线积压')",
                    (令号, body.设备键, body.动作, json.dumps(body.载荷, ensure_ascii=False), 指纹, ts),
                )
                序 = c.execute(
                    "SELECT COALESCE(MAX(序),0)+1 n FROM 补投条 WHERE 设备键=? AND 状态='积压'",
                    (body.设备键,),
                ).fetchone()["n"]
                条号 = "Q-" + uuid.uuid4().hex[:10]
                c.execute(
                    "INSERT INTO 补投条(条号,设备键,令号,序,状态,入条时) VALUES(?,?,?,?,'积压',?)",
                    (条号, body.设备键, 令号, 序, ts),
                )
                return {
                    "令号": 令号,
                    "状态": "在途",
                    "说明": "离线积压",
                    "条号": 条号,
                }

            c.execute(
                "INSERT INTO 指令廊(令号,设备键,动作,载荷,状态,凭证指纹,下发时,闭环时,说明) "
                "VALUES(?,?,?,?,'送达',?,?,?,'在线直达')",
                (令号, body.设备键, body.动作, json.dumps(body.载荷, ensure_ascii=False), 指纹, ts, ts),
            )
            return {"令号": 令号, "状态": "送达", "说明": "在线直达"}
    except 涟漪.涟漪违规 as e:
        raise HTTPException(e.码, e.文案) from e
    except 互斥失败 as e:
        raise HTTPException(503, f"下发与并发写互斥，未下发：{e}") from e


@api.get("/补投条")
def 列补投(设备键: str | None = None, 状态: str | None = None):
    c = 连接()
    条件 = []
    参 = []
    if 设备键:
        条件.append("设备键=?")
        参.append(设备键)
    if 状态:
        条件.append("状态=?")
        参.append(状态)
    附加 = (" WHERE " + " AND ".join(条件)) if 条件 else ""
    rows = [行(r) for r in c.execute(f"SELECT * FROM 补投条{附加} ORDER BY 设备键, 序", 参).fetchall()]
    c.close()
    return rows


class 断线入(BaseModel):
    设备键: str


@api.post("/设备册/断线")
def 断线(body: 断线入):
    try:
        with 写事务() as c:
            if not c.execute("SELECT 1 FROM 设备册 WHERE 设备键=?", (body.设备键,)).fetchone():
                raise 涟漪.涟漪违规(400, "设备不在册")
            ts = 现在()
            c.execute("UPDATE 设备册 SET 在线='离线', 更新时=? WHERE 设备键=?", (ts, body.设备键))
    except 涟漪.涟漪违规 as e:
        raise HTTPException(e.码, e.文案) from e
    except 互斥失败 as e:
        raise HTTPException(503, f"断线与并发写互斥，未生效：{e}") from e
    return {"ok": True, "在线": "离线"}


@api.post("/设备册/重连补投")
def 重连补投(body: 断线入):
    """重连收口。已吊销：涟漪作废 → 失败闭（积压已作废、不再补投）；
    拒新放旧 → 按原序补投；在册 → 正常补投。"""
    try:
        with 写事务() as c:
            设备 = c.execute("SELECT * FROM 设备册 WHERE 设备键=?", (body.设备键,)).fetchone()
            if not 设备:
                raise 涟漪.涟漪违规(400, "设备不在册")
            ts = 现在()
            if not 涟漪.可重连补投(设备):
                raise 涟漪.涟漪违规(
                    409,
                    f"设备已吊销（吊销时刻 {设备['吊销时']}，策略 {设备['吊销策略']}）："
                    "积压已随吊销作废，重连补投失败闭；请显式解吊后重新下发",
                )
            c.execute("UPDATE 设备册 SET 在线='在线', 更新时=? WHERE 设备键=?", (ts, body.设备键))
            条们 = c.execute(
                "SELECT * FROM 补投条 WHERE 设备键=? AND 状态='积压' ORDER BY 序",
                (body.设备键,),
            ).fetchall()
            完成 = []
            for 条 in 条们:
                c.execute(
                    "UPDATE 补投条 SET 状态='已补', 补投时=? WHERE 条号=?",
                    (ts, 条["条号"]),
                )
                c.execute(
                    "UPDATE 指令廊 SET 状态='送达', 闭环时=?, 说明='重连补投' "
                    "WHERE 令号=? AND 状态='在途'",
                    (ts, 条["令号"]),
                )
                完成.append(条["令号"])
    except 涟漪.涟漪违规 as e:
        raise HTTPException(e.码, e.文案) from e
    except 互斥失败 as e:
        raise HTTPException(503, f"重连补投与吊销并发互斥，补投未执行：{e}") from e
    return {"ok": True, "补投数": len(完成), "令号": 完成, "吊销态": 设备["吊销态"]}


@api.get("/凭证轮")
def 列凭证():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 凭证轮 ORDER BY 生效时 DESC").fetchall()]
    c.close()
    return rows


class 轮换入(BaseModel):
    设备键: str
    新指纹: str


@api.post("/凭证轮/轮换")
def 轮换凭证(body: 轮换入):
    try:
        with 写事务() as c:
            设备 = c.execute("SELECT * FROM 设备册 WHERE 设备键=?", (body.设备键,)).fetchone()
            if not 设备:
                raise 涟漪.涟漪违规(400, "设备不在册")
            if 设备["吊销态"] == 涟漪.已吊销:
                raise 涟漪.涟漪违规(
                    409,
                    f"设备已吊销（吊销时刻 {设备['吊销时']}）：不可轮换凭证，请先显式解吊",
                )
            if body.新指纹 == 设备["凭证指纹"]:
                raise 涟漪.涟漪违规(400, "新指纹须不同于当前")
            ts = 现在()
            轮号 = "ROT-" + uuid.uuid4().hex[:10]
            旧 = 设备["凭证指纹"]
            c.execute(
                "INSERT INTO 凭证轮(轮号,设备键,旧指纹,新指纹,生效时,说明) "
                "VALUES(?,?,?,?,?,'轮换生效')",
                (轮号, body.设备键, 旧, body.新指纹, ts),
            )
            c.execute(
                "UPDATE 设备册 SET 凭证指纹=?, 更新时=? WHERE 设备键=?",
                (body.新指纹, ts, body.设备键),
            )
    except 涟漪.涟漪违规 as e:
        raise HTTPException(e.码, e.文案) from e
    except 互斥失败 as e:
        raise HTTPException(503, f"轮换与并发写互斥，未生效：{e}") from e
    return {"ok": True, "轮号": 轮号, "旧指纹": 旧, "新指纹": body.新指纹}


@api.get("/对影验")
def 对影验(设备键: str | None = None):
    c = 连接()
    if 设备键:
        设备们 = c.execute("SELECT * FROM 设备册 WHERE 设备键=?", (设备键,)).fetchall()
    else:
        设备们 = c.execute("SELECT * FROM 设备册 ORDER BY 设备键").fetchall()
    结果 = []
    for d in 设备们:
        键 = d["设备键"]
        影 = c.execute("SELECT * FROM 影子台 WHERE 设备键=?", (键,)).fetchone()
        在途 = c.execute(
            "SELECT COUNT(*) n FROM 指令廊 WHERE 设备键=? AND 状态='在途'", (键,)
        ).fetchone()["n"]
        积压 = c.execute(
            "SELECT COUNT(*) n FROM 补投条 WHERE 设备键=? AND 状态='积压'", (键,)
        ).fetchone()["n"]
        最近轮 = c.execute(
            "SELECT * FROM 凭证轮 WHERE 设备键=? ORDER BY 生效时 DESC LIMIT 1", (键,)
        ).fetchone()
        说明 = []
        ok = True
        if d["吊销态"] == 涟漪.已吊销:
            ok = False
            说明.append(
                f"设备已吊销（吊销时刻 {d['吊销时']}，策略 {d['吊销策略'] or '—'}），对影验失败"
            )
        if not 影 or 影["对齐态"] != "已齐":
            ok = False
            说明.append("影子未齐")
        if 在途 > 0:
            ok = False
            说明.append(f"仍有{在途}条在途")
        if 积压 > 0:
            ok = False
            说明.append(f"仍有{积压}条积压")
        if 最近轮 and 最近轮["新指纹"] != d["凭证指纹"]:
            ok = False
            说明.append("凭证轮与在册指纹不一致")
        if ok:
            说明.append("影子已齐 · 指令无在途积压 · 凭证一致")
        结果.append(
            {
                "设备键": 键,
                "别名": d["别名"],
                "通过": ok,
                "对齐态": 影["对齐态"] if 影 else "无",
                "在线": d["在线"],
                "设备状态": d["吊销态"],
                "吊销时刻": d["吊销时"],
                "吊销策略": d["吊销策略"],
                "凭证指纹": d["凭证指纹"],
                "说明": "；".join(说明),
            }
        )
    c.close()
    return 结果


@api.post("/演示/入册")
def 演示入册():
    data = _读预置("预置设备")
    return 写设备(设备入(**data))


@api.post("/演示/期望")
def 演示期望():
    data = _读预置("预置期望")
    return 写期望(期望入(**data))


@api.post("/演示/上报")
def 演示上报():
    data = _读预置("预置上报")
    return 写上报(上报入(**data))


@api.post("/演示/下发")
def 演示下发():
    data = _读预置("预置指令")
    return 下发指令(指令入(**data))


@api.post("/演示/对影闭环")
def 演示对影闭环():
    """0-1：入册 → 期望/上报对齐 → 在线送达 → 断线积压 → 重连补投 → 轮换后旧证拒令。"""
    设备 = _读预置("预置设备")
    写设备(设备入(**设备))
    键 = 设备["设备键"]
    写期望(期望入(**_读预置("预置期望")))
    写上报(上报入(**_读预置("预置上报")))
    直达 = 下发指令(指令入(**_读预置("预置指令")))
    断线(断线入(设备键=键))
    积压 = 下发指令(
        指令入(设备键=键, 动作="重启模组", 载荷={"delay_sec": 3})
    )
    补 = 重连补投(断线入(设备键=键))
    轮 = 轮换凭证(轮换入(设备键=键, 新指纹="fp-rotated-01"))
    拒 = 下发指令(
        指令入(
            设备键=键,
            动作="读配置",
            载荷={},
            凭证指纹=设备["凭证指纹"],
        )
    )
    验 = 对影验(设备键=键)
    return {
        "ok": True,
        "直达": 直达,
        "积压": 积压,
        "补投": 补,
        "轮换": 轮,
        "旧证拒令": 拒,
        "对影验": 验,
    }


def _准备积压(键: str, 别名: str) -> dict:
    """夹具：登记 → 对齐 → 断线 → 连下两条积压令。

    演练可重跑：设备若已吊销，先走显式解吊（吊销不可逆，重跑同样必须显式解吊）。
    """
    已有 = _设备状态(键)
    if 已有 and 已有["吊销态"] == 涟漪.已吊销:
        解吊设备(解吊入(设备键=键, 说明="演练重置：显式解吊后重跑"))
    写设备(设备入(设备键=键, 别名=别名, 凭证指纹="fp-init"))
    写期望(期望入(设备键=键, 期望载荷={"mode": "edge", "relay": "on"}))
    写上报(上报入(设备键=键, 上报载荷={"mode": "edge", "relay": "on"}))
    断线(断线入(设备键=键))
    一 = 下发指令(指令入(设备键=键, 动作="重启模组", 载荷={"seq": 1}))
    二 = 下发指令(指令入(设备键=键, 动作="同步影子", 载荷={"seq": 2}))
    return {"设备键": 键, "积压令": [一, 二]}


def _演练吊销(策略: str, 键: str, 别名: str, 原因: str = "") -> dict:
    准备 = _准备积压(键, 别名)
    吊 = 吊销设备(吊销入(设备键=键, 策略=策略, 原因=原因 or "演练：断线积压后吊销"))
    新令 = 下发指令(指令入(设备键=键, 动作="读配置", 载荷={}))
    try:
        重连 = 重连补投(断线入(设备键=键))
    except HTTPException as e:
        重连 = {"ok": False, "状态码": e.status_code, "说明": e.detail}
    验 = 对影验(设备键=键)
    查验 = 吊销查验(设备键=键)
    return {
        "ok": True,
        "策略": 策略,
        "准备": 准备,
        "吊销": 吊,
        "吊销后新令": 新令,
        "吊销后重连": 重连,
        "对影验": 验,
        "查验": 查验,
    }


@api.post("/演示/吊销涟漪作废")
def 演示吊销涟漪作废():
    """夹具一：积压后吊销（涟漪作废）→ 重连补投失败闭 → 新令拒且带吊销时刻。"""
    预 = _读预置("预置吊销")
    return _演练吊销(
        涟漪.策略作废, 预["设备键"], 预.get("别名", "吊销演练·作废"), 预.get("原因", "")
    )


@api.post("/演示/吊销拒新放旧")
def 演示吊销拒新放旧():
    """夹具二：积压后吊销（拒新放旧）→ 重连按原序补投收口 → 新令仍拒。"""
    预 = _读预置("预置吊销放旧")
    return _演练吊销(
        涟漪.策略放旧, 预["设备键"], 预.get("别名", "吊销演练·放旧"), 预.get("原因", "")
    )
