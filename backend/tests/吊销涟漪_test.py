"""设备吊销涟漪 · 自动化。

两条主自动化分跑：
- 积压后吊销再重连（两种策略分夹具对照）
- 吊销后新令（拒绝 + 文案带吊销时刻）

另有：并发失败闭、不可逆/显式解吊、查验口径与廊筛同源、对影验失败可解释。
"""

import json
import sqlite3

import pytest
from fastapi.testclient import TestClient

from app.main import app

键作废 = "dev-revoke-01"
键放旧 = "dev-revoke-hold-01"


@pytest.fixture()
def 客(临时库, monkeypatch):
    monkeypatch.setenv("数据目录", str(临时库))
    # app.db 在导入时已固化路径，测试内重定向
    import app.db as db

    db.数据目录 = 临时库
    db.库路径 = 临时库 / "影湾.db"
    import app.seed as seed

    seed.初始化库()
    with TestClient(app) as c:
        yield c


def _注册(客, 键, 指纹="fp-init", 别名="测试设备"):
    r = 客.post("/设备册", json={"设备键": 键, "别名": 别名, "凭证指纹": 指纹})
    assert r.status_code == 200, r.text
    return r.json()


def _对齐(客, 键):
    payload = {"mode": "edge", "relay": "on"}
    assert 客.post("/影子台/期望", json={"设备键": 键, "期望载荷": payload}).status_code == 200
    assert 客.post("/影子台/上报", json={"设备键": 键, "上报载荷": payload}).status_code == 200


def _积压(客, 键, 条数=2):
    assert 客.post("/设备册/断线", json={"设备键": 键}).status_code == 200
    令们 = []
    for i in range(条数):
        r = 客.post("/指令廊/下发", json={"设备键": 键, "动作": f"动作{i}", "载荷": {"seq": i}})
        assert r.status_code == 200, r.text
        assert r.json()["状态"] == "在途"
        令们.append(r.json()["令号"])
    return 令们


def _吊销(客, 键, 策略, 原因="测试吊销"):
    r = 客.post("/设备册/吊销", json={"设备键": 键, "策略": 策略, "原因": 原因})
    assert r.status_code == 200, r.text
    return r.json()


# ───────────────────────── 口径一：涟漪作废 ─────────────────────────


def test_积压后吊销再重连_涟漪作废_补投失败闭且积压作废(客):
    _注册(客, 键作废)
    _对齐(客, 键作废)
    令们 = _积压(客, 键作废)
    吊 = _吊销(客, 键作废, "涟漪作废")
    assert 吊["吊销态"] == "已吊销"
    assert sorted(吊["波及令号列表"]) == sorted(令们)
    assert 吊["处置"] == "作废"
    assert 吊["作废数"] == len(令们)

    廊 = 客.get("/指令廊", params={"设备键": 键作废}).json()
    assert {r["令号"]: r["状态"] for r in 廊} == {令: "作废" for 令 in 令们}
    assert all("吊销涟漪作废" in r["说明"] for r in 廊 if r["令号"] in 令们)
    assert {r["涟漪号"] for r in 廊 if r["令号"] in 令们} == {吊["涟漪号"]}

    条 = 客.get("/补投条", params={"设备键": 键作废}).json()
    assert all(x["状态"] == "作废" for x in 条)

    重连 = 客.post("/设备册/重连补投", json={"设备键": 键作废})
    assert 重连.status_code == 409
    assert "已吊销" in 重连.json()["detail"]
    assert 吊["吊销时刻"] in 重连.json()["detail"]

    # 重连没有复活任何令
    after = 客.get("/指令廊", params={"设备键": 键作废}).json()
    assert all(r["状态"] == "作废" for r in after if r["令号"] in 令们)
    assert 客.get("/设备册").json()[0]["在线"] == "离线"


def test_吊销后新令_涟漪作废_拒令带吊销时刻(客):
    _注册(客, 键作废)
    _对齐(客, 键作废)
    吊 = _吊销(客, 键作废, "涟漪作废")
    r = 客.post("/指令廊/下发", json={"设备键": 键作废, "动作": "读配置", "载荷": {}})
    assert r.status_code == 200
    body = r.json()
    assert body["状态"] == "拒令"
    assert body["吊销时刻"] == 吊["吊销时刻"]
    assert 吊["吊销时刻"] in body["说明"]
    assert "拒绝新令" in body["说明"]
    廊 = 客.get("/指令廊", params={"设备键": 键作废, "状态": "拒令"}).json()
    assert [x["令号"] for x in 廊] == [body["令号"]]
    # 拒令不投补投条
    assert 客.get("/补投条", params={"设备键": 键作废}).json() == []


# ───────────────────────── 口径二：拒新放旧 ─────────────────────────


def test_积压后吊销再重连_拒新放旧_按原序补投收口(客):
    _注册(客, 键放旧)
    _对齐(客, 键放旧)
    令们 = _积压(客, 键放旧)
    吊 = _吊销(客, 键放旧, "拒新放旧")
    assert 吊["吊销态"] == "已吊销"
    assert 吊["处置"] == "放行"
    assert sorted(吊["波及令号列表"]) == sorted(令们)

    # 吊销不清队列
    assert all(r["状态"] == "在途" for r in 客.get("/指令廊", params={"设备键": 键放旧}).json())
    assert all(x["状态"] == "积压" for x in 客.get("/补投条", params={"设备键": 键放旧}).json())

    重连 = 客.post("/设备册/重连补投", json={"设备键": 键放旧})
    assert 重连.status_code == 200, 重连.text
    assert 重连.json()["补投数"] == len(令们)
    assert 重连.json()["令号"] == 令们  # 原序

    廊 = {r["令号"]: r for r in 客.get("/指令廊", params={"设备键": 键放旧}).json()}
    assert all(廊[令]["状态"] == "送达" for 令 in 令们)
    assert all(廊[令]["说明"] == "重连补投" for 令 in 令们)


def test_吊销后新令_拒新放旧_仍拒且带吊销时刻(客):
    _注册(客, 键放旧)
    _对齐(客, 键放旧)
    令们 = _积压(客, 键放旧)
    吊 = _吊销(客, 键放旧, "拒新放旧")
    r = 客.post("/指令廊/下发", json={"设备键": 键放旧, "动作": "读配置", "载荷": {}})
    body = r.json()
    assert body["状态"] == "拒令"
    assert 吊["吊销时刻"] in body["说明"]
    # 老令未被新令扰动
    in_flight = {x["令号"]: x for x in 客.get("/指令廊", params={"设备键": 键放旧, "状态": "在途"}).json()}
    assert sorted(in_flight) == sorted(令们)
    assert body["令号"] not in in_flight


# ───────────────────────── 查验口径 / 波及令同源 ─────────────────────────


def test_查验返回设备状态_valid_波及令号_与廊筛同源(客):
    _注册(客, 键作废)
    _对齐(客, 键作废)
    令们 = _积压(客, 键作废)
    吊 = _吊销(客, 键作废, "涟漪作废")

    查 = 客.get("/设备册/吊销查验", params={"设备键": 键作废}).json()
    assert 查["设备状态"] == "已吊销"
    assert 查["valid"] is False
    assert 查["吊销时刻"] == 吊["吊销时刻"]
    assert sorted(查["波及令号列表"]) == sorted(令们)
    assert all(x["处置"] == "作废" for x in 查["波及令"])

    # 设备册显示已吊销（物化）
    册 = {d["设备键"]: d for d in 客.get("/设备册").json()}
    assert 册[键作废]["吊销态"] == "已吊销"
    assert 册[键作废]["吊销时"] == 吊["吊销时刻"]

    # 指令廊能按作废原因筛到：状态=作废 且说明含作废前缀
    筛 = 客.get("/指令廊", params={"设备键": 键作废, "状态": "作废"}).json()
    assert sorted(x["令号"] for x in 筛) == sorted(令们)
    assert all("吊销涟漪作废" in x["说明"] for x in 筛)

    # 同一口径：查验的波及令号 == 廊筛作废的令号
    assert sorted(x["令号"] for x in 筛) == sorted(查["波及令号列表"])

    # 审计时刻可查
    assert any(a["动作"] == "吊销" and a["时刻"] == 吊["吊销时刻"] for a in 查["审计"])


def test_解吊后再吊销_查验累积全部涟漪_与廊筛同源(客):
    _注册(客, 键作废)
    _对齐(客, 键作废)
    旧令 = _积压(客, 键作废)
    一 = _吊销(客, 键作废, "涟漪作废")
    assert 客.post("/设备册/解吊", json={"设备键": 键作废}).status_code == 200

    新 = 客.post("/指令廊/下发", json={"设备键": 键作废, "动作": "第二波", "载荷": {}}).json()
    二 = _吊销(客, 键作废, "涟漪作废")

    查 = 客.get("/设备册/吊销查验", params={"设备键": 键作废}).json()
    assert sorted(查["波及令号列表"]) == sorted(旧令 + [新["令号"]])
    assert set(查["涟漪号列表"]) == {一["涟漪号"], 二["涟漪号"]}
    assert 查["涟漪号"] == 二["涟漪号"]  # 最近一次

    筛 = 客.get("/指令廊", params={"设备键": 键作废, "状态": "作废"}).json()
    assert sorted(x["令号"] for x in 筛) == sorted(查["波及令号列表"])
    assert {x["涟漪号"] for x in 筛} == {一["涟漪号"], 二["涟漪号"]}


def test_对影验_吊销设备失败且可解释(客):
    _注册(客, 键作废)
    _对齐(客, 键作废)
    assert 客.get("/对影验", params={"设备键": 键作废}).json()[0]["通过"] is True
    吊 = _吊销(客, 键作废, "涟漪作废")
    验 = 客.get("/对影验", params={"设备键": 键作废}).json()[0]
    assert 验["通过"] is False
    assert 验["设备状态"] == "已吊销"
    assert "已吊销" in 验["说明"]
    assert 吊["吊销时刻"] in 验["说明"]


# ───────────────────────── 不可逆 / 显式解吊 ─────────────────────────


def test_吊销不可逆_重复吊销被拒_重登被拒(客):
    _注册(客, 键作废)
    一 = _吊销(客, 键作废, "涟漪作废")
    再 = 客.post("/设备册/吊销", json={"设备键": 键作废, "策略": "拒新放旧"})
    assert 再.status_code == 409
    assert 一["吊销时刻"] in 再.json()["detail"]

    重登 = 客.post("/设备册", json={"设备键": 键作废, "别名": "改头换面", "凭证指纹": "fp-x"})
    assert 重登.status_code == 409
    assert "显式解吊" in 重登.json()["detail"]


def test_显式解吊后恢复_但已作废令不复活(客):
    _注册(客, 键作废)
    _对齐(客, 键作废)
    令们 = _积压(客, 键作废)
    吊 = _吊销(客, 键作废, "涟漪作废")

    解 = 客.post("/设备册/解吊", json={"设备键": 键作废})
    assert 解.status_code == 200, 解.text
    assert 解.json()["吊销态"] == "在册"
    assert 解.json()["原吊销时刻"] == 吊["吊销时刻"]

    查 = 客.get("/设备册/吊销查验", params={"设备键": 键作废}).json()
    assert 查["设备状态"] == "在册"
    assert 查["valid"] is True
    assert 查["解吊时"]
    # 历史波及令仍保留，且仍作废
    assert sorted(查["波及令号列表"]) == sorted(令们)
    assert all(x["现行状态"] == "作废" for x in 查["波及令"])

    # 解吊后新令可下发（设备离线 → 在途积压）
    r = 客.post("/指令廊/下发", json={"设备键": 键作废, "动作": "读配置", "载荷": {}})
    assert r.json()["状态"] == "在途"

    再解 = 客.post("/设备册/解吊", json={"设备键": 键作废})
    assert 再解.status_code == 409


def test_解吊后重连只补新积压_不复活已作废(客):
    _注册(客, 键作废)
    _对齐(客, 键作废)
    旧令 = _积压(客, 键作废)
    _吊销(客, 键作废, "涟漪作废")
    assert 客.post("/设备册/解吊", json={"设备键": 键作废}).status_code == 200

    新 = 客.post("/指令廊/下发", json={"设备键": 键作废, "动作": "新生效令", "载荷": {}}).json()
    assert 新["状态"] == "在途"

    重连 = 客.post("/设备册/重连补投", json={"设备键": 键作废})
    assert 重连.status_code == 200
    assert 重连.json()["令号"] == [新["令号"]]

    廊 = {r["令号"]: r["状态"] for r in 客.get("/指令廊", params={"设备键": 键作废}).json()}
    assert 廊[新["令号"]] == "送达"
    assert all(廊[x] == "作废" for x in 旧令)


# ───────────────────────── 并发失败闭 ─────────────────────────


def test_与补投并发_抢不到写锁即失败闭(客):
    """吊销与补投同票：补投写事务持锁期间吊销抢锁失败，吊销不生效（不留半吊子）。"""
    _注册(客, 键放旧)
    _对齐(客, 键放旧)
    _积压(客, 键放旧)

    import app.db as db

    锁 = db.独占连接(超时=0.2)
    锁.execute("BEGIN IMMEDIATE")
    try:
        r = 客.post("/设备册/吊销", json={"设备键": 键放旧, "策略": "拒新放旧"})
        assert r.status_code == 503, r.text
        assert "互斥" in r.json()["detail"]
    finally:
        锁.execute("ROLLBACK")
        锁.close()

    # 吊销未生效：既没吊销态，也没动队列
    查 = 客.get("/设备册/吊销查验", params={"设备键": 键放旧}).json()
    assert 查["设备状态"] == "在册"
    assert 查["valid"] is True
    assert len(客.get("/补投条", params={"设备键": 键放旧, "状态": "积压"}).json()) == 2

    # 锁释放后吊销可正常完成
    ok = 客.post("/设备册/吊销", json={"设备键": 键放旧, "策略": "拒新放旧"})
    assert ok.status_code == 200
    assert ok.json()["吊销态"] == "已吊销"


def test_吊销与补投同票_要么全做要么全不做(客):
    """吊销成功后，设备册吊销态、涟漪明细、审计在同一事务内一致落库。"""
    _注册(客, 键作废)
    _对齐(客, 键作废)
    令们 = _积压(客, 键作废)
    吊 = _吊销(客, 键作废, "涟漪作废")

    import app.db as db

    c = sqlite3.connect(str(db.库路径))
    c.row_factory = sqlite3.Row
    设 = c.execute("SELECT 吊销态, 吊销时, 吊销策略 FROM 设备册 WHERE 设备键=?", (键作废,)).fetchone()
    波 = c.execute("SELECT COUNT(*) n FROM 吊销涟漪 WHERE 涟漪号=?", (吊["涟漪号"],)).fetchone()["n"]
    审 = c.execute(
        "SELECT COUNT(*) n FROM 吊销审计 WHERE 设备键=? AND 动作='吊销'", (键作废,)
    ).fetchone()["n"]
    c.close()
    assert 设["吊销态"] == "已吊销"
    assert 设["吊销时"] == 吊["吊销时刻"]
    assert 设["吊销策略"] == "涟漪作废"
    assert 波 == len(令们)
    assert 审 == 1


# ───────────────────────── 只改在线态不算吊销 ─────────────────────────


def test_断线只改在线态_不产生吊销态(客):
    _注册(客, 键作废)
    客.post("/设备册/断线", json={"设备键": 键作废})
    查 = 客.get("/设备册/吊销查验", params={"设备键": 键作废}).json()
    assert 查["设备状态"] == "在册"
    assert 查["valid"] is True
    assert 查["在线"] == "离线"


# ───────────────────────── 夹具可重跑 ─────────────────────────


@pytest.mark.parametrize(
    "路径,策略,预期处置,重连码",
    [
        ("/演示/吊销涟漪作废", "涟漪作废", "作废", 409),
        ("/演示/吊销拒新放旧", "拒新放旧", "放行", 200),
    ],
)
def test_演示可重跑_重跑前显式解吊(客, 路径, 策略, 预期处置, 重连码):
    for _ in (1, 2):
        d = 客.post(路径).json()
        assert d["吊销"]["吊销策略"] == 策略
        assert d["吊销"]["处置"] == 预期处置
        assert d["吊销"]["波及数"] == 2
        assert d["吊销后新令"]["状态"] == "拒令"
        assert d["吊销"]["吊销时刻"] in d["吊销后新令"]["说明"]
        assert d["吊销后重连"]["状态码" if 重连码 != 200 else "补投数"] == (
            重连码 if 重连码 != 200 else 2
        )
        assert d["查验"]["设备状态"] == "已吊销"
        assert d["查验"]["valid"] is False
