import React, { useEffect, useState } from "react";
import { get, post } from "../api.js";

const 状态们 = ["全部", "在途", "送达", "拒令", "作废"];

export default function 指令廊() {
  const [rows, setRows] = useState([]);
  const [last, setLast] = useState(null);
  const [态, set态] = useState("全部");
  const [设备, set设备] = useState("");
  const 参 = () => {
    const q = new URLSearchParams();
    if (态 !== "全部") q.set("状态", 态);
    if (设备.trim()) q.set("设备键", 设备.trim());
    const s = q.toString();
    return s ? `?${s}` : "";
  };
  const 刷 = () => get("/指令廊" + 参()).then(setRows);
  useEffect(() => {
    刷().catch(() => {});
  }, [态]);
  return (
    <div>
      <h2 className="题">指令廊</h2>
      <p className="述">
        在线直达为送达；离线入在途并进补投条；指纹不符或设备已吊销即拒令。作废原因可筛。
      </p>
      <div className="行">
        <button
          className="主钮"
          onClick={() =>
            post("/演示/下发").then((x) => {
              setLast(x);
              刷();
            })
          }
        >
          推演示令
        </button>
        <button onClick={刷}>刷新</button>
        <select value={态} onChange={(e) => set态(e.target.value)}>
          {状态们.map((s) => (
            <option key={s}>{s}</option>
          ))}
        </select>
        <input
          placeholder="按设备键筛"
          value={设备}
          onChange={(e) => set设备(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && 刷()}
          style={{ maxWidth: "12rem" }}
        />
        {last && (
          <span className="讯">
            最近 {last.令号} · {last.状态}
            {last.吊销时刻 ? ` · 吊销于 ${last.吊销时刻}` : ""}
          </span>
        )}
      </div>
      <table>
        <thead>
          <tr>
            <th>令号</th>
            <th>设备</th>
            <th>动作</th>
            <th>状态</th>
            <th>指纹</th>
            <th>说明</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.令号}>
              <td>{r.令号}</td>
              <td>{r.设备键}</td>
              <td>{r.动作}</td>
              <td
                className={
                  r.状态 === "拒令" || r.状态 === "作废"
                    ? "坏"
                    : r.状态 === "送达"
                    ? "好"
                    : "淡"
                }
              >
                {r.状态}
              </td>
              <td className="淡">{r.凭证指纹}</td>
              <td className="淡">
                {r.说明}
                {r.涟漪号 ? <div className="淡">涟漪 {r.涟漪号}</div> : null}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
