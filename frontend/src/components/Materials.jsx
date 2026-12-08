import { useEffect, useRef, useState } from "react";
import { api } from "../api.js";
import { ErrorBox } from "./common.jsx";

const FALLBACK_FORMATS = [
  { extension: ".pdf", max_mb: 20 },
  { extension: ".pptx", max_mb: 20 },
  { extension: ".docx", max_mb: 20 },
  { extension: ".txt", max_mb: 5 },
];

const ICON = { ".pdf": "📕", ".pptx": "📊", ".docx": "📘", ".txt": "📄" };

function fmtSize(b) {
  return b > 1024 * 1024 ? `${(b / 1024 / 1024).toFixed(1)} MB` : `${Math.max(1, Math.round(b / 1024))} KB`;
}

export default function Materials({ materials, selected, setSelected, refresh }) {
  const [formats, setFormats] = useState(FALLBACK_FORMATS);
  const [uploading, setUploading] = useState([]);
  const [errors, setErrors] = useState([]);
  const [drag, setDrag] = useState(false);
  const input = useRef(null);

  useEffect(() => {
    api.formats().then(setFormats).catch(() => {});
  }, []);

  const accept = formats.map((f) => f.extension).join(",");

  function precheck(file) {
    const ext = "." + (file.name.split(".").pop() || "").toLowerCase();
    const f = formats.find((x) => x.extension === ext);
    if (!f) return `“${file.name}”: formato não suportado. Use ${formats.map((x) => x.extension.slice(1).toUpperCase()).join(", ")}.`;
    if (file.size > f.max_mb * 1024 * 1024) return `“${file.name}”: excede o limite de ${f.max_mb} MB.`;
    return null;
  }

  async function handleFiles(files) {
    const list = Array.from(files);
    setErrors([]);
    for (const file of list) {
      const problem = precheck(file);
      if (problem) {
        setErrors((e) => [...e, problem]);
        continue;
      }
      setUploading((u) => [...u, file.name]);
      try {
        const m = await api.upload(file);
        setSelected((s) => [...s, m.id]);
      } catch (err) {
        setErrors((e) => [...e, `“${file.name}”: ${err.message}`]);
      } finally {
        setUploading((u) => u.filter((n) => n !== file.name));
        refresh().catch(() => {});
      }
    }
  }

  async function remove(m) {
    if (!confirm(`Excluir o material “${m.original_name}”?`)) return;
    try {
      await api.deleteMaterial(m.id);
    } catch (err) {
      setErrors([err.message]);
    }
    refresh().catch(() => {});
  }

  const toggle = (id) => setSelected((s) => (s.includes(id) ? s.filter((x) => x !== id) : [...s, id]));
  const ready = materials.filter((m) => m.status === "pronto");

  return (
    <aside className="sidebar">
      <h2>Meus materiais</h2>
      <div
        className={drag ? "dropzone drag" : "dropzone"}
        onClick={() => input.current?.click()}
        onDragOver={(e) => {
          e.preventDefault();
          setDrag(true);
        }}
        onDragLeave={() => setDrag(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDrag(false);
          handleFiles(e.dataTransfer.files);
        }}
        role="button"
        tabIndex={0}
        onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && input.current?.click()}
      >
        <div className="dz-icon">📎</div>
        <strong>Enviar material</strong>
        <small>Clique ou arraste arquivos aqui</small>
        <small className="muted">
          {formats.map((f) => `${f.extension.slice(1).toUpperCase()} (${f.max_mb} MB)`).join(" · ")}
        </small>
        <input
          ref={input}
          type="file"
          accept={accept}
          multiple
          hidden
          onChange={(e) => {
            handleFiles(e.target.files);
            e.target.value = "";
          }}
        />
      </div>

      {errors.map((e, i) => (
        <ErrorBox key={i} error={e} onClose={() => setErrors((x) => x.filter((_, j) => j !== i))} />
      ))}

      {uploading.map((n) => (
        <div key={n} className="material processing">
          <span className="spinner" /> <span className="name">{n}</span>
          <small>Processando...</small>
        </div>
      ))}

      {ready.length > 0 && (
        <div className="select-bar">
          <small className="muted">
            {selected.length ? `${selected.length} selecionado(s)` : "Nenhum selecionado — perguntas usam todos"}
          </small>
          <button className="link" onClick={() => setSelected(selected.length === ready.length ? [] : ready.map((m) => m.id))}>
            {selected.length === ready.length ? "Limpar" : "Todos"}
          </button>
        </div>
      )}

      <ul className="material-list">
        {materials.map((m) => (
          <li key={m.id} className={`material ${m.status}`}>
            <label title={m.original_name}>
              <input
                type="checkbox"
                disabled={m.status !== "pronto"}
                checked={selected.includes(m.id)}
                onChange={() => toggle(m.id)}
              />
              <span className="ficon">{ICON[m.extension] || "📄"}</span>
              <span className="name">{m.original_name}</span>
            </label>
            <div className="meta">
              <small>
                {fmtSize(m.size_bytes)}
                {m.status === "erro" && <span className="badge err" title={m.error}> erro</span>}
              </small>
              <button className="icon" onClick={() => remove(m)} aria-label={`Excluir ${m.original_name}`} title="Excluir">
                🗑️
              </button>
            </div>
            {m.status === "erro" && <small className="err-text">{m.error}</small>}
          </li>
        ))}
      </ul>
      {materials.length === 0 && uploading.length === 0 && (
        <p className="muted small">Você ainda não enviou materiais. Comece enviando uma apostila, slide ou anotação.</p>
      )}
    </aside>
  );
}
