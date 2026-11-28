import React, { useEffect, useState } from "react";
import { get, post } from "../api.js";

const DEV = "dev-bay-01";

export default function 断线补投() {
  const [rows, setRows] = useState([]);
  const [msg, setMsg] = useState("");
  const [坏, set坏] = useState(false);
  const 刷 = () => get("/补投条").then(setRows);
  useEffect(() => {
    刷().catch(() => {});
  }, []);
  return (
    <div>
      <h2 className="题">断线补投</h2>
      <p className="述">
        离线时下发的指令按序积压；重连后逐条补投并闭环为送达。设备已吊销时按策略处置：
        涟漪作废 → 重连失败闭；拒新放旧 → 仍按原序收口。
      </p>
      <div className="行">
        <button
          className="铜钮"
          onClick={() =>
            post("/设备册/断线", { 设备键: DEV })
              .then(() => {
                set坏(false);
                setMsg("已断线");
              })
              .catch((e) => setMsg(String(e)))
          }
        >
          模拟断线
        </button>
        <button
          className="主钮"
          onClick={() =>
            post("/设备册/重连补投", { 设备键: DEV })
              .then((x) => {
                set坏(false);
                setMsg(`补投 ${x.补投数} 条`);
                刷();
              })
              .catch((e) => {
                set坏(true);
                setMsg(String(e));
                刷();
              })
          }
        >
          重连并补投
        </button>
        <button onClick={刷}>刷新</button>
        {msg && <span className={坏 ? "讯 坏" : "讯"}>{msg}</span>}
      </div>
      <table>
        <thead>
          <tr>
            <th>条号</th>
            <th>序</th>
            <th>令号</th>
            <th>状态</th>
            <th>入条</th>
            <th>补投</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.条号}>
              <td>{r.条号}</td>
              <td>{r.序}</td>
              <td>{r.令号}</td>
              <td className={r.状态 === "已补" ? "好" : r.状态 === "作废" ? "坏" : "淡"}>
                {r.状态}
              </td>
              <td className="淡">{r.入条时}</td>
              <td className="淡">{r.补投时 || "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
