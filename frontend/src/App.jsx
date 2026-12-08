import { useCallback, useEffect, useState } from "react";
import { api, getToken, setToken, setUnauthorizedHandler } from "./api.js";
import AuthPage from "./components/AuthPage.jsx";
import Materials from "./components/Materials.jsx";
import ChatTab from "./components/ChatTab.jsx";
import SummaryTab from "./components/SummaryTab.jsx";
import QuestionsTab from "./components/QuestionsTab.jsx";

const TABS = [
  { id: "chat", label: "Perguntar", icon: "💬" },
  { id: "summary", label: "Resumir", icon: "📝" },
  { id: "questions", label: "Gerar questões", icon: "🎯" },
];

export default function App() {
  const [user, setUser] = useState(null);
  const [booting, setBooting] = useState(!!getToken());
  const [tab, setTab] = useState("chat");
  const [materials, setMaterials] = useState([]);
  const [selected, setSelected] = useState([]);
  const [chat, setChat] = useState([]); // histórico apenas durante a sessão

  const logout = useCallback(() => {
    setToken(null);
    setUser(null);
    setMaterials([]);
    setSelected([]);
    setChat([]);
  }, []);

  useEffect(() => {
    setUnauthorizedHandler(logout);
    if (!getToken()) return;
    api.me().then(setUser).catch(logout).finally(() => setBooting(false));
  }, [logout]);

  const refresh = useCallback(async () => {
    const list = await api.materials();
    setMaterials(list);
    setSelected((sel) => sel.filter((id) => list.some((m) => m.id === id && m.status === "pronto")));
  }, []);

  useEffect(() => {
    if (user) refresh().catch(() => {});
  }, [user, refresh]);

  if (booting) return <div className="center-screen"><span className="spinner big" /></div>;
  if (!user)
    return (
      <AuthPage
        onAuth={({ access_token, user }) => {
          setToken(access_token);
          setUser(user);
        }}
      />
    );

  const ready = materials.filter((m) => m.status === "pronto");

  return (
    <div className="app">
      <header className="topbar">
        <div className="brand">
          <span className="logo">🎓</span>
          <div>
            <strong>PUCIA</strong>
            <small>Assistente Acadêmico Inteligente</small>
          </div>
        </div>
        <div className="user">
          <span>Olá, {user.name.split(" ")[0]}</span>
          <button className="ghost" onClick={logout}>Sair</button>
        </div>
      </header>

      <div className="layout">
        <Materials
          materials={materials}
          selected={selected}
          setSelected={setSelected}
          refresh={refresh}
        />

        <main className="main">
          <nav className="tabs" role="tablist">
            {TABS.map((t) => (
              <button
                key={t.id}
                role="tab"
                aria-selected={tab === t.id}
                className={tab === t.id ? "tab active" : "tab"}
                onClick={() => setTab(t.id)}
              >
                <span aria-hidden>{t.icon}</span> {t.label}
              </button>
            ))}
          </nav>
          <section className="panel">
            {/* as abas ficam montadas para não perder o estado ao alternar */}
            <div hidden={tab !== "chat"}>
              <ChatTab chat={chat} setChat={setChat} selected={selected} ready={ready} />
            </div>
            <div hidden={tab !== "summary"}>
              <SummaryTab ready={ready} selected={selected} />
            </div>
            <div hidden={tab !== "questions"}>
              <QuestionsTab ready={ready} selected={selected} />
            </div>
          </section>
        </main>
      </div>
    </div>
  );
}
