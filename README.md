# PUCIA — Assistente Acadêmico Inteligente

Assistente acadêmico baseado em IA para estudantes da PUC Minas — Tópicos em Computação I, **Time 19**
(André Teiichi, Felipe Tadeu, Juliana Parreiras, Luís Felipe Brescia, Paulo Victor Fernandes).

O PUCIA tem exatamente quatro funcionalidades:

| Funcionalidade | Responsável | Onde está no código |
|---|---|---|
| Fazer perguntas sobre o conteúdo das disciplinas (RAG com citações) | Felipe | `backend/app/services/assistant.py::ask`, `frontend/src/components/ChatTab.jsx` |
| Enviar PDFs, slides (PPTX), DOCX e TXT | Paulo Victor e Luís Brescia | `backend/app/services/{extraction,materials}.py`, `frontend/src/components/Materials.jsx` |
| Gerar resumos dos materiais | André Hyodo | `backend/app/services/assistant.py::summarize`, `frontend/src/components/SummaryTab.jsx` |
| Gerar questões de estudo | Juliana Parreiras | `backend/app/services/assistant.py::generate_questions`, `frontend/src/components/QuestionsTab.jsx` |

Fora do escopo: notas, calendário, plano de estudos, recomendações, integração com sistemas institucionais e funções administrativas.

## Arquitetura

```
Estudante (navegador)
   │
   ▼
Frontend React + Vite  (Vercel)
   │  HTTPS (Cloudflare Tunnel)
   ▼
Backend FastAPI / Python  (computador do grupo)
   ├── Modelo de IA ........ Claude Opus 5.5 (effort medium)  — ou Ollama + Qwen2.5:7b
   ├── Busca vetorial ...... ChromaDB (RAG)
   ├── Dados ............... SQLite (usuários e metadados)
   └── Arquivos ............ disco local (data/uploads/<usuário>/<uuid>.<ext>)
```

**Fluxo principal**

1. **Autenticação** — cadastro e login (senha com PBKDF2, token JWT).
2. **Upload** — o backend valida formato, assinatura e tamanho (20 MB; TXT 5 MB), grava com nome interno (UUID) e confere o hash SHA-256.
3. **Ingestão** — o texto é extraído (por página/slide), dividido em trechos com sobreposição e convertido em embeddings no ChromaDB, sempre marcado com o dono.
4. **Pergunta (RAG)** — busca os trechos mais relevantes *somente nos materiais do estudante* e envia ao modelo um prompt restritivo. A resposta volta com citações `[n]`. Se faltar informação, a IA informa isso (`insufficient: true`) em vez de inventar.
5. **Resumo** — usa o texto completo do material (ou map-reduce quando ele não cabe no contexto do modelo).
6. **Questões** — o modelo gera as questões (saída JSON estruturada) usando os exemplos do ENEM como referência de estilo e dificuldade. Depois, uma segunda chamada **avalia** cada questão (se pode ser respondida com o material, se o gabarito está correto e se há apenas uma alternativa correta) e descarta as reprovadas.

O histórico de conversa fica só na sessão do navegador e não é gravado no servidor.

### Modelo de IA

O padrão é **Claude Opus 5.5** (`claude-opus-5-5`) com `effort: medium`. Se o modelo recusar uma solicitação por política, a API tenta de novo em um modelo alternativo (fallback do lado do servidor, `ANTHROPIC_FALLBACKS=true`).
Todo o acesso ao modelo passa pela interface `LLMProvider` (`backend/app/services/llm/`). Para trocar de modelo basta mudar o `.env` (RNF08/RNF09):

| `LLM_PROVIDER` | Modelo | Observação |
|---|---|---|
| `anthropic` (padrão) | `ANTHROPIC_MODEL=claude-opus-5-5`, `ANTHROPIC_EFFORT=medium` | precisa de credencial da Anthropic |
| `ollama` | `OLLAMA_MODEL=qwen2.5:7b` | 100% local, conforme a arquitetura original |
| `fake` | — | respostas simuladas, usado nos testes automatizados |

## Como executar localmente

Pré-requisitos: Python 3.11+ e Node 20+.

### Backend

```bash
cd backend
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                   # preencha SECRET_KEY
ant auth login                                         # ou defina ANTHROPIC_API_KEY no .env
uvicorn app.main:app --reload --port 8000
```

Na primeira ingestão, o ChromaDB baixa o modelo de embeddings local (~80 MB). Documentação interativa da API: http://localhost:8000/docs

Para usar o modelo local em vez do Claude: `ollama pull qwen2.5:7b` e `LLM_PROVIDER=ollama` no `.env`.

### Frontend

```bash
cd frontend
npm install
cp .env.example .env          # VITE_API_URL=http://localhost:8000
npm run dev                   # http://localhost:5173
```

### Base do ENEM (opcional, recomendada)

Baixe os cadernos de prova do ENEM no portal do INEP e indexe-os como referência de estilo para a geração de questões:

```bash
cd backend
python -m scripts.load_enem /caminho/para/provas_enem
```

Sem essa base, as questões continuam sendo geradas, mas sem os exemplos de estilo.

## Publicação (demonstração híbrida)

1. **Backend** no computador do grupo: `uvicorn app.main:app --host 127.0.0.1 --port 8000`.
2. **Cloudflare Tunnel** apontando só para a porta da API: `cloudflared tunnel --url http://127.0.0.1:8000` (ou um túnel nomeado). O Ollama, se usado, continua acessível apenas localmente.
3. **Frontend na Vercel**: importe o repositório com *Root Directory* `frontend` e defina `VITE_API_URL` com a URL do túnel.
4. No `.env` do backend, inclua a URL da Vercel em `CORS_ORIGINS`.

Limitações: se o computador do grupo desligar, o backend e a IA ficam indisponíveis, mesmo com o frontend publicado.

## Testes

```bash
cd backend && pip install -r requirements-dev.txt && pytest
```

Os testes automatizados usam o provedor `fake` e cobrem os testes de integração do plano:

| Plano de testes | Teste automatizado |
|---|---|
| INT01 Enviar uma pergunta | `test_int01_ask` |
| INT02 Enviar um PDF válido | `test_int02_upload_pdf`, `test_upload_docx_pptx_txt` |
| INT03 Arquivo não suportado | `test_int03_unsupported_file`, `test_fake_pdf_rejected`, `test_txt_size_limit` |
| INT04 Solicitar um resumo | `test_int04_summary` |
| INT05 Solicitar questões | `test_int05_questions` |
| INT06 Falha na IA | `test_int06_ai_failure` |
| Isolamento entre usuários (RNF03/04) | `test_user_isolation`, `test_requires_auth` |

Os testes de qualidade do modelo (TIA01–TIA07) exigem revisão humana. O script `backend/scripts/avaliar.py` executa um conjunto de perguntas com gabarito (com repetições para o TIA06) e gera um CSV para os avaliadores. Para o TIA07, rode o mesmo conjunto antes e depois de mudar o prompt ou o modelo e compare os resultados.

## Rastreabilidade dos requisitos

| Requisito | Implementação |
|---|---|
| RF01–RF03 Perguntas, envio à IA e exibição | `POST /api/ask` → `assistant.ask` → `LLMProvider`; `ChatTab` |
| RF04 Envio de materiais | `POST /api/materials` (PDF, PPTX, DOCX, TXT); `Materials` com arrastar e soltar |
| RF05 Validação de formato e tamanho | `extraction.validate_file` (extensão, assinatura do arquivo, limite por tipo) + pré-validação no frontend |
| RF06 Processamento do conteúdo | extração → `chunking` → embeddings → ChromaDB |
| RF07–RF08 Resumo do material selecionado | `POST /api/summaries` (curto/médio/detalhado); `SummaryTab` |
| RF09–RF11 Questões de estudo | `POST /api/questions` (quantidade, tipo, dificuldade, tema) + revisão automática; `QuestionsTab` com correção interativa |
| RF12 Informação insuficiente | marcador `[INSUFICIENTE]` no prompt → campo `insufficient`; destaque na interface |
| RF13 Falhas de processamento | `PuciaError` e manipuladores globais → mensagens em português |
| RNF01 Usabilidade | interface em três abas, sugestões de perguntas, layout responsivo |
| RNF02 Desempenho | rotas de IA rodam em threadpool; trechos limitados pelo `RAG_TOP_K`; `effort: medium` |
| RNF03 Segurança | JWT em todas as rotas; nomes internos UUID; filtro por dono no SQLite e no ChromaDB; CORS restrito |
| RNF04 Privacidade | materiais isolados por usuário; histórico apenas na sessão; segredos só no `.env` |
| RNF05 Confiabilidade | erros da IA viram 503 com mensagem e a aplicação continua funcionando (`test_int06_ai_failure`) |
| RNF06 Compatibilidade | somente os formatos definidos (`SUPPORTED`) |
| RNF07 Manutenibilidade | camadas `routers` / `services` / `llm`; prompts centralizados em `prompts.py` |
| RNF08–RNF09 Modularidade e flexibilidade | interfaces `LLMProvider` e `Embedder`, escolhidas no `.env` |
| RNF10 Qualidade | RAG + prompt restritivo + citações + revisão das questões |
| RNF11 Mensagens claras | todos os erros retornam `{"detail": "<mensagem em português>"}` sem detalhes internos |
| RNF12 Integridade | hash SHA-256 conferido após gravar o arquivo |
