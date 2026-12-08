import { useState } from "react";
import { api } from "../api.js";
import { ErrorBox } from "./common.jsx";

export default function AuthPage({ onAuth }) {
  const [mode, setMode] = useState("login");
  const [form, setForm] = useState({ name: "", email: "", password: "" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  async function submit(e) {
    e.preventDefault();
    setError("");
    if (mode === "register" && form.password.length < 8) return setError("A senha deve ter pelo menos 8 caracteres.");
    setBusy(true);
    try {
      const res =
        mode === "login"
          ? await api.login(form.email, form.password)
          : await api.register(form.name, form.email, form.password);
      onAuth(res);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="auth">
      <div className="auth-hero">
        <span className="logo big">🎓</span>
        <h1>PUCIA</h1>
        <p>Assistente Acadêmico Inteligente</p>
        <ul>
          <li>💬 Tire dúvidas sobre o conteúdo das disciplinas</li>
          <li>📎 Envie PDFs, slides, DOCX e TXT</li>
          <li>📝 Gere resumos dos seus materiais</li>
          <li>🎯 Crie questões para revisar</li>
        </ul>
      </div>
      <form className="card auth-card" onSubmit={submit}>
        <h2>{mode === "login" ? "Entrar" : "Criar conta"}</h2>
        {mode === "register" && (
          <label>
            Nome
            <input value={form.name} onChange={set("name")} required minLength={2} autoComplete="name" />
          </label>
        )}
        <label>
          E-mail
          <input type="email" value={form.email} onChange={set("email")} required autoComplete="email" />
        </label>
        <label>
          Senha
          <input
            type="password"
            value={form.password}
            onChange={set("password")}
            required
            autoComplete={mode === "login" ? "current-password" : "new-password"}
          />
          {mode === "register" && <small>Mínimo de 8 caracteres.</small>}
        </label>
        <ErrorBox error={error} />
        <button className="primary" disabled={busy}>
          {busy ? "Aguarde..." : mode === "login" ? "Entrar" : "Cadastrar"}
        </button>
        <p className="muted center">
          {mode === "login" ? "Ainda não tem conta?" : "Já tem conta?"}{" "}
          <button
            type="button"
            className="link"
            onClick={() => {
              setMode(mode === "login" ? "register" : "login");
              setError("");
            }}
          >
            {mode === "login" ? "Cadastre-se" : "Entrar"}
          </button>
        </p>
      </form>
    </div>
  );
}
