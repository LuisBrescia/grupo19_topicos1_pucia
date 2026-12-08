import { useEffect, useState } from "react";
import { api } from "../api.js";
import { Empty, ErrorBox, Loading, Markdown, Notice } from "./common.jsx";

const DETAIL = [
  { id: "curto", label: "Curto" },
  { id: "medio", label: "Médio" },
  { id: "detalhado", label: "Detalhado" },
];

export default function SummaryTab({ ready, selected }) {
  const [materialId, setMaterialId] = useState("");
  const [detail, setDetail] = useState("medio");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState(null);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    if (!ready.some((m) => m.id === materialId)) setMaterialId(selected[0] || ready[0]?.id || "");
  }, [ready, selected, materialId]);

  if (ready.length === 0)
    return (
      <Empty icon="📝" title="Nenhum material disponível">
        Envie um material na barra lateral para gerar um resumo.
      </Empty>
    );

  async function run() {
    setBusy(true);
    setError("");
    setResult(null);
    try {
      setResult(await api.summary(materialId, detail));
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="tool">
      <div className="toolbar">
        <label>
          Material
          <select value={materialId} onChange={(e) => setMaterialId(e.target.value)}>
            {ready.map((m) => (
              <option key={m.id} value={m.id}>
                {m.original_name}
              </option>
            ))}
          </select>
        </label>
        <div className="field">
          <span>Tamanho</span>
          <div className="segmented">
            {DETAIL.map((d) => (
              <button key={d.id} className={detail === d.id ? "on" : ""} onClick={() => setDetail(d.id)} type="button">
                {d.label}
              </button>
            ))}
          </div>
        </div>
        <button className="primary" onClick={run} disabled={busy || !materialId}>
          {busy ? "Gerando..." : "Gerar resumo"}
        </button>
      </div>

      <ErrorBox error={error} />
      {busy && <Loading text="Lendo o material e preparando o resumo..." />}
      {result && (
        <article className="card result">
          <div className="result-head">
            <h3>Resumo — {result.material_name}</h3>
            {!result.insufficient && (
              <button
                className="ghost"
                onClick={() => {
                  navigator.clipboard.writeText(result.summary);
                  setCopied(true);
                  setTimeout(() => setCopied(false), 1500);
                }}
              >
                {copied ? "Copiado ✓" : "Copiar"}
              </button>
            )}
          </div>
          {result.insufficient ? <Notice>{result.summary}</Notice> : <Markdown>{result.summary}</Markdown>}
        </article>
      )}
    </div>
  );
}
