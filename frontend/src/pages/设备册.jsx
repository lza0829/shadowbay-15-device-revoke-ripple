import React, { useEffect, useState } from "react";
import { get, post } from "../api.js";

const 策略们 = ["涟漪作废", "拒新放旧"];

export default function 设备册() {
  const [rows, setRows] = useState([]);
  const [msg, setMsg] = useState("");
  const [策略, set策略] = useState("涟漪作废");
  const 刷 = () => get("/设备册").then(setRows);
  useEffect(() => {
    刷().catch((e) => setMsg(String(e)));
  }, []);

  const 吊销 = (键) =>
    post("/设备册/吊销", { 设备键: 键, 策略, 原因: "设备册手工吊销" })
      .then((x) => {
        setMsg(`已吊销 ${x.设备键} · ${x.吊销策略} · 波及 ${x.波及数} 条 · ${x.吊销时刻}`);
        刷();
      })
      .catch((e) => setMsg(String(e)));

  const 解吊 = (键) =>
    post("/设备册/解吊", { 设备键: 键 })
      .then((x) => {
        setMsg(`已解吊 ${x.设备键}（原吊销时刻 ${x.原吊销时刻}）`);
        刷();
      })
      .catch((e) => setMsg(String(e)));

  return (
    <div>
      <h2 className="题">设备册</h2>
      <p className="述">
        吊销是物化状态，不只翻在线：吊销时刻入册、波及令进查验口；吊销不可逆，恢复须显式解吊。
      </p>
      <div className="行">
        <button className="主钮" onClick={() => post("/演示/入册").then(刷)}>
          登记演示设备
        </button>
        <button onClick={刷}>刷新</button>
        <label className="淡">
          吊销策略{" "}
          <select value={策略} onChange={(e) => set策略(e.target.value)}>
            {策略们.map((s) => (
              <option key={s}>{s}</option>
            ))}
          </select>
        </label>
        {msg && <span className="讯">{msg}</span>}
      </div>
      <table>
        <thead>
          <tr>
            <th>设备键</th>
            <th>别名</th>
            <th>在线</th>
            <th>吊销态</th>
            <th>凭证指纹</th>
            <th>更新时</th>
            <th>操作</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => {
            const 已吊 = r.吊销态 === "已吊销";
            return (
              <tr key={r.设备键}>
                <td>{r.设备键}</td>
                <td>{r.别名}</td>
                <td className={r.在线 === "在线" ? "好" : "淡"}>{r.在线}</td>
                <td>
                  {已吊 ? (
                    <>
                      <div className="吊销大字">已吊销</div>
                      <div className="淡">{r.吊销时}</div>
                      <div className="淡">
                        {r.吊销策略} · {r.吊销原因}
                      </div>
                    </>
                  ) : (
                    <span className="好">在册</span>
                  )}
                </td>
                <td className="淡">{r.凭证指纹}</td>
                <td className="淡">{r.更新时}</td>
                <td>
                  {已吊 ? (
                    <button className="铜钮" onClick={() => 解吊(r.设备键)}>
                      显式解吊
                    </button>
                  ) : (
                    <button className="危钮" onClick={() => 吊销(r.设备键)}>
                      吊销
                    </button>
                  )}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
