import React, { useEffect, useState } from "react";
import { get, post } from "../api.js";

function 演练({ 名, 路径, 述 }) {
  const [d, setD] = useState(null);
  const [err, setErr] = useState("");
  const 跑 = () =>
    post(路径)
      .then((x) => {
        setErr("");
        setD(x);
      })
      .catch((e) => setErr(String(e)));
  return (
    <section className="验具">
      <div className="验眉">{名}</div>
      <p className="淡">{述}</p>
      <button className="主钮" onClick={跑}>
        分跑演练
      </button>
      {err && <div className="坏">{err}</div>}
      {d && (
        <div style={{ marginTop: "0.7rem", fontFamily: "var(--mono)", fontSize: "0.8rem" }}>
          <div>
            吊销 <b className="坏">{d.吊销.吊销态}</b> · {d.吊销.吊销时刻} · {d.吊销.吊销策略}
          </div>
          <div className="淡">涟漪 {d.吊销.涟漪号} · {d.吊销.处置} {d.吊销.波及数} 条</div>
          <div className="淡">波及令号 {d.吊销.波及令号列表.join(" / ")}</div>
          <div style={{ marginTop: "0.4rem" }}>
            吊销后新令{" "}
            <b className={d.吊销后新令.状态 === "拒令" ? "好" : "坏"}>{d.吊销后新令.状态}</b>
            <div className="淡">{d.吊销后新令.说明}</div>
          </div>
          <div style={{ marginTop: "0.4rem" }}>
            吊销后重连{" "}
            <b className={d.吊销后重连.ok ? "好" : "坏"}>
              {d.吊销后重连.ok ? `补投 ${d.吊销后重连.补投数} 条` : `失败闭 · ${d.吊销后重连.状态码}`}
            </b>
            <div className="淡">{d.吊销后重连.说明 || (d.吊销后重连.令号 || []).join(" / ")}</div>
          </div>
          <div style={{ marginTop: "0.4rem" }}>
            查验 valid{" "}
            <b className={d.查验.valid ? "好" : "坏"}>{String(d.查验.valid)}</b> · 设备状态{" "}
            {d.查验.设备状态} · 波及 {d.查验.波及令号列表.length} 条 · 作废 {d.查验.作废数}
          </div>
          <div className="淡">对影验：{d.对影验[0]?.说明}</div>
        </div>
      )}
    </section>
  );
}

export default function 吊销涟漪() {
  const [册, set册] = useState([]);
  const [选, set选] = useState("");
  const [查, set查] = useState(null);
  const [msg, setMsg] = useState("");
  const [策略, set策略] = useState("涟漪作废");
  const 刷册 = () => get("/设备册").then(set册);
  const 刷查 = (键) =>
    键 &&
    get(`/设备册/吊销查验?设备键=${encodeURIComponent(键)}`)
      .then(set查)
      .catch((e) => setMsg(String(e)));
  useEffect(() => {
    刷册().catch(() => {});
  }, []);
  useEffect(() => {
    刷查(选);
  }, [选]);

  const 吊销 = () =>
    post("/设备册/吊销", { 设备键: 选, 策略, 原因: "吊销涟漪页手工吊销" })
      .then((x) => {
        setMsg(`已吊销 · 波及 ${x.波及数} 条 · ${x.处置}`);
        刷册();
        刷查(选);
      })
      .catch((e) => setMsg(String(e)));
  const 解吊 = () =>
    post("/设备册/解吊", { 设备键: 选 })
      .then(() => {
        setMsg("已显式解吊");
        刷册();
        刷查(选);
      })
      .catch((e) => setMsg(String(e)));

  const 已吊 = 查 && 查.设备状态 === "已吊销";

  return (
    <div>
      <h2 className="题">吊销涟漪</h2>
      <p className="述">
        吊销瞬间处置在途与积压：涟漪作废（全部作废、重连失败闭）或拒新放旧（只拒新令、积压按原序收口）。
        两条口径分夹具对照，互不串味。
      </p>

      <div className="双跑">
        <演练
          名="夹具 · 涟漪作废"
          路径="/演示/吊销涟漪作废"
          述="断线积压 → 吊销（作废）→ 重连失败闭 → 新令拒且带吊销时刻"
        />
        <演练
          名="夹具 · 拒新放旧"
          路径="/演示/吊销拒新放旧"
          述="断线积压 → 吊销（放旧）→ 重连按原序收口 → 新令仍拒"
        />
      </div>

      <h3 className="题" style={{ fontSize: "1.2rem", marginTop: "1.6rem" }}>
        吊销查验
      </h3>
      <div className="行">
        <select value={选} onChange={(e) => set选(e.target.value)}>
          <option value="">选择设备</option>
          {册.map((d) => (
            <option key={d.设备键} value={d.设备键}>
              {d.别名} · {d.设备键} · {d.吊销态}
            </option>
          ))}
        </select>
        <select value={策略} onChange={(e) => set策略(e.target.value)}>
          <option>涟漪作废</option>
          <option>拒新放旧</option>
        </select>
        <button className="危钮" disabled={!选 || 已吊} onClick={吊销}>
          吊销
        </button>
        <button className="铜钮" disabled={!已吊} onClick={解吊}>
          显式解吊
        </button>
        <button onClick={() => 刷查(选)}>刷新</button>
        {msg && <span className="讯">{msg}</span>}
      </div>

      {查 && (
        <>
          {已吊 && <div className="吊销大字">{查.设备状态}</div>}
          <div className="带条">
            <div className="带项">
              <b>{查.设备状态}</b>
              <span>设备状态</span>
            </div>
            <div className="带项">
              <b className={查.valid ? "好" : "坏"}>{String(查.valid)}</b>
              <span>valid</span>
            </div>
            <div className="带项">
              <b>{查.波及令号列表.length}</b>
              <span>波及令</span>
            </div>
            <div className="带项">
              <b>{查.作废数}</b>
              <span>作废</span>
            </div>
            <div className="带项">
              <b>{查.积压数}</b>
              <span>积压</span>
            </div>
          </div>
          <p className="淡">
            吊销时刻 {查.吊销时刻 || "—"} · 策略 {查.吊销策略 || "—"} · 原因 {查.吊销原因 || "—"}
            {查.解吊时 ? ` · 解吊于 ${查.解吊时}` : ""}
          </p>
          <table>
            <thead>
              <tr>
                <th>令号</th>
                <th>序</th>
                <th>动作</th>
                <th>原状态</th>
                <th>处置</th>
                <th>现行状态</th>
                <th>说明</th>
              </tr>
            </thead>
            <tbody>
              {查.波及令.map((r) => (
                <tr key={r.令号}>
                  <td>{r.令号}</td>
                  <td>{r.序}</td>
                  <td>{r.动作}</td>
                  <td className="淡">{r.原状态}</td>
                  <td className={r.处置 === "作废" ? "坏" : "好"}>{r.处置}</td>
                  <td className="淡">{r.现行状态}</td>
                  <td className="淡">{r.说明}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <h4 className="淡" style={{ marginTop: "1rem" }}>
            吊销审计
          </h4>
          <table>
            <thead>
              <tr>
                <th>事件号</th>
                <th>动作</th>
                <th>时刻</th>
                <th>策略</th>
                <th>说明</th>
              </tr>
            </thead>
            <tbody>
              {查.审计.map((a) => (
                <tr key={a.事件号}>
                  <td>{a.事件号}</td>
                  <td>{a.动作}</td>
                  <td>{a.时刻}</td>
                  <td className="淡">{a.策略}</td>
                  <td className="淡">{a.说明}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}
    </div>
  );
}
