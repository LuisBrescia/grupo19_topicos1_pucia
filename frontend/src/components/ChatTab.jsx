import { useEffect, useRef, useState } from "react";
import { api } from "../api.js";
import { Empty, Markdown } from "./common.jsx";

const SUGGESTIONS = [
  "Quais são os conceitos principais deste material?",
  "Explique o tema central com um exemplo simples.",
  "Qual a diferença entre os dois primeiros conceitos apresentados?",
];

export default function ChatTab({ chat, setChat, selected, ready }) {
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const end = useRef(null);

  useEffect(() => {
    end.current?.scrollIntoView({ behavior: "smooth" });
  }, [chat, busy]);

  async function send(question) {
    const q = question.trim();
    if (!q || busy) return;
    setText("");
    const history = chat.filter((m) => !m.error).map(({ role, content }) => ({ role, content }));
    setChat((c) => [...c, { role: "user", content: q }]);
    setBusy(true);
    try {
      const res = await api.ask(q, selected, history.slice(-10));
      setChat((c) => [...c, { role: "assistant", content: res.answer, citations: res.citations, insufficient: res.insufficient }]);
    } catch (err) {
      setChat((c) => [...c, { role: "assistant", content: err.message, error: true }]);
    } finally {
      setBusy(false);
    }
  }

  const scope = selected.length
    ? `${selected.length} material(is) selecionado(s)`
    : ready.length
      ? "todos os seus materiais"
      : "nenhum material enviado";

  return (
    <div className="chat">
      <div className="chat-scroll">
        {chat.length === 0 && (
          <Empty icon="💬" title="Pergunte sobre suas disciplinas">
            As respostas são baseadas nos materiais que você enviou, com citação dos trechos usados.
            {ready.length > 0 && (
              <span className="suggestions">
                {SUGGESTIONS.map((s) => (
                  <button key={s} className="chip" onClick={() => send(s)}>
                    {s}
                  </button>
                ))}
              </span>
            )}
          </Empty>
        )}
        {chat.map((m, i) => (
          <div key={i} className={`msg ${m.role} ${m.error ? "error" : ""} ${m.insufficient ? "insufficient" : ""}`}>
            {m.role === "assistant" ? (
              <>
                {m.insufficient && <div className="tag">Informação insuficiente nos materiais</div>}
                {m.error ? <p>⚠️ {m.content}</p> : <Markdown>{m.content}</Markdown>}
                {m.citations?.length > 0 && (
                  <details className="citations">
                    <summary>📚 Fontes ({m.citations.length})</summary>
                    {m.citations.map((c) => (
                      <div key={c.ref} className="cite">
                        <strong>[{c.ref}]</strong> {c.material_name}
                        {c.location && <span className="muted"> · {c.location}</span>}
                        <blockquote>{c.excerpt.length > 400 ? c.excerpt.slice(0, 400) + "…" : c.excerpt}</blockquote>
                      </div>
                    ))}
                  </details>
                )}
              </>
            ) : (
              <p>{m.content}</p>
            )}
          </div>
        ))}
        {busy && (
          <div className="msg assistant">
            <span className="typing"><i /><i /><i /></span>
          </div>
        )}
        <div ref={end} />
      </div>
      <form
        className="composer"
        onSubmit={(e) => {
          e.preventDefault();
          send(text);
        }}
      >
        <textarea
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder="Digite sua pergunta sobre o conteúdo..."
          rows={2}
          maxLength={4000}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              send(text);
            }
          }}
        />
        <div className="composer-side">
          <small className="muted">Consultando: {scope}</small>
          <div className="row">
            {chat.length > 0 && (
              <button type="button" className="ghost" onClick={() => setChat([])} disabled={busy}>
                Limpar
              </button>
            )}
            <button className="primary" disabled={busy || !text.trim()}>
              Enviar
            </button>
          </div>
        </div>
      </form>
    </div>
  );
}
