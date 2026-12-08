import { useState } from "react";
import { api } from "../api.js";
import { Empty, ErrorBox, Loading, Notice } from "./common.jsx";

const KINDS = [
  { id: "multipla_escolha", label: "Múltipla escolha" },
  { id: "discursiva", label: "Discursivas" },
  { id: "mista", label: "Mista" },
];
const LEVELS = [
  { id: "facil", label: "Fácil" },
  { id: "media", label: "Média" },
  { id: "dificil", label: "Difícil" },
];

function letterOf(option) {
  const m = option.trim().match(/^([A-Ea-e])[).:-]/);
  return m ? m[1].toUpperCase() : null;
}

function QuestionCard({ q, n }) {
  const [picked, setPicked] = useState(null);
  const [show, setShow] = useState(false);
  const correct = q.answer.trim().charAt(0).toUpperCase();
  const revealed = show || picked !== null;

  return (
    <article className="card question">
      <div className="q-head">
        <span className="q-num">Questão {n}</span>
        <span className="badge">{q.kind === "discursiva" ? "Discursiva" : "Múltipla escolha"}</span>
      </div>
      <p className="statement">{q.statement}</p>
      {q.kind === "multipla_escolha" && (
        <ol className="options">
          {q.options.map((o, i) => {
            const letter = letterOf(o) || String.fromCharCode(65 + i);
            let cls = "option";
            if (revealed && letter === correct) cls += " right";
            else if (picked === letter) cls += " wrong";
            return (
              <li key={i}>
                <button className={cls} disabled={picked !== null} onClick={() => setPicked(letter)}>
                  {o}
                </button>
              </li>
            );
          })}
        </ol>
      )}
      {picked !== null && (
        <p className={picked === correct ? "feedback ok" : "feedback bad"}>
          {picked === correct ? "✅ Resposta correta!" : `❌ Resposta incorreta. A correta é ${correct}.`}
        </p>
      )}
      {!revealed && (
        <button className="ghost" onClick={() => setShow(true)}>
          {q.kind === "discursiva" ? "Ver resposta esperada" : "Mostrar gabarito"}
        </button>
      )}
      {revealed && (
        <div className="answer">
          {q.kind === "discursiva" && (
            <p>
              <strong>Resposta esperada:</strong> {q.answer}
            </p>
          )}
          {q.explanation && (
            <p>
              <strong>Explicação:</strong> {q.explanation}
            </p>
          )}
          {q.source_excerpt && <blockquote>📚 {q.source_excerpt}</blockquote>}
        </div>
      )}
    </article>
  );
}

export default function QuestionsTab({ ready, selected }) {
  const [quantity, setQuantity] = useState(5);
  const [kind, setKind] = useState("multipla_escolha");
  const [difficulty, setDifficulty] = useState("media");
  const [topic, setTopic] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState(null);
  const [round, setRound] = useState(0);

  if (ready.length === 0)
    return (
      <Empty icon="🎯" title="Nenhum material disponível">
        Envie um material na barra lateral para gerar questões de estudo.
      </Empty>
    );

  const ids = selected.length ? selected : ready.map((m) => m.id);

  async function run() {
    setBusy(true);
    setError("");
    setResult(null);
    try {
      const res = await api.questions({ material_ids: ids, quantity, kind, difficulty, topic: topic.trim() || null });
      setResult(res);
      setRound((r) => r + 1);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="tool">
      <div className="toolbar wrap">
        <label className="narrow">
          Quantidade
          <input type="number" min={1} max={15} value={quantity} onChange={(e) => setQuantity(Math.min(15, Math.max(1, +e.target.value || 1)))} />
        </label>
        <div className="field">
          <span>Tipo</span>
          <div className="segmented">
            {KINDS.map((k) => (
              <button key={k.id} type="button" className={kind === k.id ? "on" : ""} onClick={() => setKind(k.id)}>
                {k.label}
              </button>
            ))}
          </div>
        </div>
        <div className="field">
          <span>Dificuldade</span>
          <div className="segmented">
            {LEVELS.map((l) => (
              <button key={l.id} type="button" className={difficulty === l.id ? "on" : ""} onClick={() => setDifficulty(l.id)}>
                {l.label}
              </button>
            ))}
          </div>
        </div>
        <label className="grow">
          Tema (opcional)
          <input value={topic} onChange={(e) => setTopic(e.target.value)} placeholder="Ex.: ciclo de Calvin" maxLength={300} />
        </label>
        <button className="primary" onClick={run} disabled={busy}>
          {busy ? "Gerando..." : "Gerar questões"}
        </button>
      </div>
      <small className="muted">
        Baseado em: {selected.length ? `${selected.length} material(is) selecionado(s)` : "todos os seus materiais"}
      </small>

      <ErrorBox error={error} />
      {busy && <Loading text="Elaborando e revisando as questões..." />}
      {result?.insufficient && <Notice>{result.message}</Notice>}
      {result && !result.insufficient && (
        <>
          {result.discarded > 0 && (
            <Notice>{result.discarded} questão(ões) foram descartadas na revisão automática de qualidade.</Notice>
          )}
          <div className="questions">
            {result.questions.map((q, i) => (
              <QuestionCard key={`${round}-${i}`} q={q} n={i + 1} />
            ))}
          </div>
        </>
      )}
    </div>
  );
}
