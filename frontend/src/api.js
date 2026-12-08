const BASE = (import.meta.env.VITE_API_URL || "http://localhost:8000").replace(/\/$/, "");
const TOKEN_KEY = "pucia_token";

export const getToken = () => localStorage.getItem(TOKEN_KEY);
export const setToken = (t) => (t ? localStorage.setItem(TOKEN_KEY, t) : localStorage.removeItem(TOKEN_KEY));

export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
  }
}

let onUnauthorized = () => {};
export const setUnauthorizedHandler = (fn) => (onUnauthorized = fn);

async function request(path, { method = "GET", body, form } = {}) {
  const headers = {};
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  if (body !== undefined) headers["Content-Type"] = "application/json";
  let res;
  try {
    res = await fetch(`${BASE}${path}`, {
      method,
      headers,
      body: form ?? (body !== undefined ? JSON.stringify(body) : undefined),
    });
  } catch {
    throw new ApiError("Não foi possível conectar ao servidor do PUCIA. Verifique sua conexão ou tente mais tarde.", 0);
  }
  if (res.status === 204) return null;
  let data = null;
  try {
    data = await res.json();
  } catch {
    /* resposta sem corpo JSON */
  }
  if (!res.ok) {
    if (res.status === 401 && token) onUnauthorized();
    throw new ApiError(data?.detail || `Erro inesperado (${res.status}). Tente novamente.`, res.status);
  }
  return data;
}

export const api = {
  register: (name, email, password) => request("/api/auth/register", { method: "POST", body: { name, email, password } }),
  login: (email, password) => request("/api/auth/login", { method: "POST", body: { email, password } }),
  me: () => request("/api/auth/me"),
  formats: () => request("/api/materials/formats"),
  materials: () => request("/api/materials"),
  upload: (file) => {
    const form = new FormData();
    form.append("file", file);
    return request("/api/materials", { method: "POST", form });
  },
  deleteMaterial: (id) => request(`/api/materials/${id}`, { method: "DELETE" }),
  ask: (question, material_ids, history) => request("/api/ask", { method: "POST", body: { question, material_ids, history } }),
  summary: (material_id, detail) => request("/api/summaries", { method: "POST", body: { material_id, detail } }),
  questions: (params) => request("/api/questions", { method: "POST", body: params }),
};
