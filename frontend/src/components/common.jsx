import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

export function Markdown({ children }) {
  return (
    <div className="md">
      <ReactMarkdown remarkPlugins={[remarkGfm]}>{children}</ReactMarkdown>
    </div>
  );
}

export function ErrorBox({ error, onClose }) {
  if (!error) return null;
  return (
    <div className="alert error" role="alert">
      <span>⚠️ {error}</span>
      {onClose && <button className="link" onClick={onClose} aria-label="Fechar">✕</button>}
    </div>
  );
}

export function Notice({ children }) {
  return <div className="alert info">ℹ️ {children}</div>;
}

export function Loading({ text }) {
  return (
    <div className="loading">
      <span className="spinner" /> {text}
    </div>
  );
}

export function Empty({ icon, title, children }) {
  return (
    <div className="empty">
      <div className="empty-icon">{icon}</div>
      <h3>{title}</h3>
      <p>{children}</p>
    </div>
  );
}
