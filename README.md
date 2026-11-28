# 影湾 Shadowbay

系统与底层 · IoT 开发底座。

- 前端 http://127.0.0.1:7100
- 接口 http://127.0.0.1:12100

```powershell
docker compose up -d --build
```

本机开发：

```powershell
# 后端
cd backend
pip install -r requirements.txt
$env:预置目录 = (Resolve-Path ..\fixtures)
uvicorn app.main:app --reload --port 12100

# 前端
cd frontend
npm install
npm run dev
```

## 设备吊销涟漪

吊销动作与设备册、指令廊、补投条同票（`BEGIN IMMEDIATE` 写事务）：吊销态物化在设备册，
在途令与积压条同一事务内处置，抢不到写锁即失败闭（503，无半吊子状态）。

两种口径，二选一，按设备显式选定：

- **涟漪作废**（默认）：吊销瞬间在途与积压全部作废/取消；重连补投失败闭，已作废令不复活。
- **拒新放旧**：吊销后只拒绝新下发；已积压仍按原序补投收口。

共同硬约束：吊销后新令一律拒，文案带吊销时刻；吊销不可逆，重复吊销/重登被拒，恢复须显式解吊。

观测与接口：

- `POST /设备册/吊销` `{设备键, 策略, 原因}` → 吊销态、吊销时刻、涟漪号、波及令号列表
- `POST /设备册/解吊` `{设备键}` → 显式恢复；历史上已作废的令不复活
- `GET /设备册/吊销查验?设备键=` → 设备状态、`valid`、波及令号列表/明细、审计时刻
- `GET /指令廊?设备键=&状态=` → 可按作废原因筛（与查验同源口径）
- `POST /演示/吊销涟漪作废` / `POST /演示/吊销拒新放旧` → 两条夹具分跑

前端「设备册」大字显示已吊销，「吊销涟漪」页双夹具对照并展示查验口与审计。

自动化（两条主场景分跑）：

```powershell
cd backend
pip install -r requirements.txt
pip install pytest httpx
python -m pytest tests -q
```

