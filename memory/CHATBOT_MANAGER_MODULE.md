# Chatbot Manager — Module Documentation

> **Audience**: engineering + product leadership
> **Last updated**: May 2, 2026
> **Source of truth**: `/app/backend/modules/chatbot_manager` + `/app/frontend/src/chatbot-manager`
> **Purpose**: describe what is **actually implemented today**. No planned or aspirational features.

---

## 1. Executive Summary

Chatbot Manager lets a tenant admin create AI-powered chatbots that can answer customer questions using the tenant's own knowledge (websites, FAQs, files, CRM records). Each bot runs on Google **Gemini 2.5 Flash** with a retrieval-augmented generation (RAG) pipeline that pulls relevant context from the bot's knowledge sources before each reply.

End-to-end status:
- **Creation, configuration, knowledge upload, live chat, analytics, CSAT** — all working.
- **Public (unauthenticated) chat endpoint** — working, ready for web-embed widgets.
- **External channels** (WhatsApp / SMS / Facebook) — **model fields only**, not wired.
- **Automatic CRM write-back from conversations** — **model fields only**, not wired.
- **Human handoff** — request flag exists in DB, no routing UI yet.

---

## 2. Feature Inventory

| # | Feature | Status | Notes |
|---|---|---|---|
| 1 | Create / edit / delete / duplicate chatbot | ✅ Working | Full CRUD backend + UI |
| 2 | 4-step setup wizard (Details → Knowledge → Intents → Model) | ✅ Working | `BotWizardNew.js` |
| 3 | Activate / pause (status toggle) | ✅ Working | `PATCH /toggle-status` |
| 4 | Tone presets (professional / conversational / concise / friendly) | ✅ Working | Applied to Gemini system prompt |
| 5 | Welcome + fallback messages | ✅ Working | Sent on session start / low-confidence reply |
| 6 | Knowledge source: **Website URL** | ✅ Working | `httpx` fetch + BeautifulSoup HTML parse |
| 7 | Knowledge source: **FAQ list** | ✅ Working | Keyword match + Gemini rerank |
| 8 | Knowledge source: **File upload (PDF / DOCX / TXT)** | ✅ Working | `PyPDF2` + `python-docx` text extraction |
| 9 | Knowledge source: **CRM record query** | ⚠️ Partial | Backend service implemented, reads objects by query; UI wiring minimal |
| 10 | Intent builder (name + training phrases + response strategy) | ✅ Working | Used for routing and training-phrase match |
| 11 | Model settings (model id, temperature, max tokens) | ✅ Working | Defaults: `gemini-2.5-flash`, 0.7, 500 tokens |
| 12 | Live chat with RAG retrieval | ✅ Working | `POST /bots/{id}/chat` |
| 13 | Conversation history (per bot) | ✅ Working | `GET /bots/{id}/conversations` |
| 14 | Public chat endpoint (no auth) | ✅ Working | For embed widgets; returns only safe fields |
| 15 | CSAT rating (1–5) | ✅ Working | `POST /conversations/{id}/csat` |
| 16 | Analytics dashboard (per bot) | ✅ Working | Totals, resolved %, handoff %, avg CSAT, top intents |
| 17 | Multi-channel config (`web`, `whatsapp`, `sms`, `facebook`) | ❌ Model-only | Enum + config dict exist; no channel integrations |
| 18 | Conversational forms → CRM write-back | ❌ Model-only | `collected_data` field stored but never persisted to `contacts` / `leads` |
| 19 | Human handoff routing | ⚠️ Flag-only | `handoff_requested` / `escalation_enabled` stored; no agent routing |
| 20 | Front-end embeddable chat widget (JS snippet) | ❌ Not shipped | Backend supports it; no published `<script>` widget |

---

## 3. How the Core Flows Work

### 3.1 Bot creation (wizard)
1. Admin opens `/setup/chatbot-manager` → clicks **+ Create Bot** → lands on `/setup/chatbot-manager/create`.
2. **Step 1 — Basic Details**: name, description, avatar URL, tone, welcome / fallback messages. Saving Step 1 creates the bot (`POST /api/chatbot-manager/bots`) so knowledge sources can be attached.
3. **Step 2 — Knowledge Sources**: pick a type (Website / FAQ / File / CRM), configure, save. Each source is stored inside the bot's `knowledge_sources` array and indexed.
4. **Step 3 — Intent Builder**: define intents, example phrases, response strategy.
5. **Step 4 — Model Settings**: Gemini model id, temperature, max tokens. Save.

### 3.2 Knowledge indexing
- **Website** — `WebsiteScraperService.scrape_website(url)` fetches the page, strips scripts/styles via BeautifulSoup, and stores cleaned text in the source config. Re-indexing is a manual trigger (`POST …/reindex`).
- **FAQ** — The admin pastes Q&A pairs; these are stored verbatim in the source config.
- **File** — `POST /upload-file` accepts `multipart/form-data`; the file is saved to disk and parsed (`PDF → PyPDF2`, `DOCX → python-docx`, `TXT → utf-8 read`). Extracted text is stored in the source config.
- **CRM** — Source config holds an object name + query filter; at retrieval time the service queries that object live (no caching).

### 3.3 Chat flow (RAG)
When an end user sends a message to `POST /api/chatbot-manager/bots/{bot_id}/chat`:
1. Bot is loaded; if `status != active`, return 404.
2. Conversation is fetched (or created) in `chatbot_conversations`.
3. User message is appended.
4. `KnowledgeRetrievalService.retrieve_relevant_knowledge()` picks **up to 3** relevant snippets across the bot's sources:
   - Website → keyword overlap against scraped text
   - FAQ → keyword match first; on a tie, Gemini picks the best match
   - File → keyword overlap against parsed content
   - CRM → live Mongo query
5. A system prompt is assembled with: bot persona (tone + welcome), retrieved knowledge snippets, and the last N messages.
6. Gemini 2.5 Flash generates the reply.
7. Assistant message is appended to the conversation.
8. Response returned: `{ conversation_id, message, intent_detected, confidence_score, suggested_actions }`.

**Note**: retrieval is **keyword + prompt ranking**. There is **no embedding model** and **no vector database** in the current build. Good enough for short FAQs and short websites; not designed for very large document sets.

### 3.4 Analytics
`/setup/chatbot-manager/analytics/{botId}` calls `GET /bots/{id}/metrics?days=N` which aggregates `chatbot_conversations` into `ConversationMetrics`:
- `total_conversations`, `active_conversations`, `resolved_count/%`, `handoff_count/%`
- `avg_csat`, `avg_duration_seconds`
- `top_intents` (count by `intent_detected`)

---

## 4. Database Collections

| Collection | Purpose | Key fields |
|---|---|---|
| `chatbots` | One document per bot | `id`, `tenant_id`, `name`, `status`, `tone`, `welcome_message`, `fallback_message`, `model`, `temperature`, `max_tokens`, `knowledge_sources[]`, `intents[]`, `channels[]`, `persona`, `handoff_config`, `escalation_enabled`, timestamps |
| `chatbot_conversations` | One document per end-user session | `id`, `bot_id`, `tenant_id`, `channel`, `user_identifier`, `messages[]`, `status`, `intent_detected`, `confidence_score`, `handoff_requested`, `csat_score`, `user_context`, `collected_data`, `started_at`, `ended_at`, `duration_seconds` |

Both are tenant-scoped (`tenant_id` on every row). Messages are embedded inside the conversation document (array under `messages`), not a separate collection.

---

## 5. Frontend Pages & Components

| Path | File | Purpose |
|---|---|---|
| `/setup/chatbot-manager` | `pages/ChatbotDashboard.js` | Bot list; cards with activate/pause/edit/duplicate/delete/analytics |
| `/setup/chatbot-manager/create` | `pages/BotWizardNew.js` | 4-step creation wizard |
| `/setup/chatbot-manager/edit/:botId` | `pages/BotWizardNew.js` | Same wizard, populated for edit |
| `/setup/chatbot-manager/analytics/:botId` | `pages/AnalyticsDashboard.js` | Per-bot metrics + top intents + failed-queries |
| — (embedded) | `components/KnowledgeSourceManager.js` | Add / configure / remove knowledge sources |
| — (embedded) | `components/IntentBuilder.js` | Add intents + training phrases |
| — | `services/chatbotService.js` | Thin axios wrapper — 15 methods |
| (legacy) | `pages/BotWizard.js` | Older single-screen wizard; **not routed**, only `BotWizardNew` is live |

---

## 6. Backend API Inventory

All routes are prefixed `/api/chatbot-manager` and gated by `AppAccessGate("chatbot")`.

### Bots (`chatbots_api.py` — 11 endpoints)
| Method | Path | Purpose |
|---|---|---|
| `GET`    | `/bots` | List bots for current tenant |
| `POST`   | `/bots` | Create bot |
| `GET`    | `/bots/{id}` | Fetch bot |
| `PUT`    | `/bots/{id}` | Update bot |
| `DELETE` | `/bots/{id}` | Delete bot |
| `POST`   | `/bots/{id}/duplicate` | Clone bot |
| `PATCH`  | `/bots/{id}/toggle-status` | Activate ↔ pause |
| `GET`    | `/bots/{id}/metrics` | Aggregated analytics |
| `GET`    | `/bots/{id}/public` | Public-safe bot info (for embed widgets) |
| `POST`   | `/bots/{id}/chat` | **Unauthenticated** — send user message, get AI reply |

### Conversations (`conversations_api.py` — 7 endpoints)
| Method | Path | Purpose |
|---|---|---|
| `POST`  | `/conversations` | Create conversation (authed) |
| `GET`   | `/conversations/{id}` | Fetch one |
| `GET`   | `/bots/{id}/conversations` | List for a bot |
| `POST`  | `/conversations/{id}/messages` | Append message (authed path) |
| `PATCH` | `/conversations/{id}/status` | Mark resolved / handoff |
| `POST`  | `/conversations/{id}/csat` | Submit 1–5 rating |
| `GET`   | `/conversations/search` | Full-text search across messages |

### Knowledge (`knowledge_api.py` + `knowledge_api_enhanced.py` — 5 endpoints)
| Method | Path | Purpose |
|---|---|---|
| `POST`   | `/bots/{id}/knowledge-sources` | Attach website / FAQ / CRM source |
| `POST`   | `/bots/{id}/knowledge-sources/upload` | Upload file (legacy) |
| `POST`   | `/bots/{id}/knowledge-sources/upload-file` | Upload file (enhanced — multipart) |
| `POST`   | `/bots/{id}/knowledge-sources/{srcId}/reindex` | Re-fetch + re-parse source |
| `DELETE` | `/bots/{id}/knowledge-sources/{srcId}` | Remove source |

### Backend services
| Service | File | Responsibility |
|---|---|---|
| `KnowledgeRetrievalService` | `services/knowledge_retrieval_service.py` | Chooses and extracts relevant snippets per source type at chat time |
| `WebsiteScraperService` | `services/website_scraper_service.py` | `httpx` + BeautifulSoup HTML → cleaned text |
| `FileParserService` | `services/file_parser_service.py` | PDF / DOCX / TXT → text |

---

## 7. What's Fully Working, Partial, or Pending

### ✅ Fully working
- Bot CRUD, duplication, status toggle.
- 4-step creation wizard.
- Knowledge ingestion for **website**, **FAQ**, **file** (PDF / DOCX / TXT).
- Live chat via Gemini 2.5 Flash with keyword-based RAG.
- Public (unauthenticated) chat endpoint — ready for widget embed.
- Conversation persistence, CSAT capture, analytics.
- Per-bot metrics (totals, resolved %, handoff %, CSAT, top intents).

### ⚠️ Partial
- **CRM knowledge source**: backend retrieval service is implemented but the wizard UI only exposes a minimal configuration; end-to-end CRM-query-driven answers have not been QA'd at scale.
- **Human handoff**: a conversation can be **flagged** `handoff_requested=true`, but there is **no agent inbox / routing** to pick it up. The flag is inert today.
- **Intent confidence**: confidence is a hard-coded `0.8` on most replies. No classifier model is wired.

### ❌ Pending / model-only
- **External channels** (WhatsApp / SMS / Facebook Messenger): the `Channel` model + enum exist, but there is no integration layer for any external messaging provider.
- **Conversational forms → CRM write-back**: `collected_data` is persisted on the conversation doc; it is **never** written into `contacts`, `leads`, or any CRM object.
- **Embeddable widget**: no published `<script src=…>` or React widget component. An integrator can call `/bots/{id}/public` + `/chat` themselves, but there is no drop-in asset.
- **Vector search / embeddings**: retrieval is keyword + Gemini rerank. No embedding model, no vector store. Quality degrades on large knowledge bases.

---

## 8. Known Issues & Limitations

1. **Retrieval does not scale**. Keyword overlap across long documents will miss semantically-paraphrased questions. Needs embeddings + vector store before recommending to customers with >20 pages of content.
2. **File storage is local-disk**. Uploaded PDFs / DOCX land on the backend pod's local disk; not durable across pod restarts in Kubernetes. Should move to object storage.
3. **Re-indexing is manual**. A website that changes after indexing will not update until the admin hits the **Reindex** button.
4. **`/bots/{id}/chat` is unauthenticated by design** (embed use case). It is rate-limit-free today. At scale, add rate limiting keyed on `bot_id + IP`.
5. **Conversation messages are embedded in the parent document**. Conversations with hundreds of messages will grow the document size; Mongo's 16MB doc limit is a hard ceiling.
6. **`intent_detected` is mostly null**. The wizard lets you define intents, but the chat pipeline does not classify incoming messages against them — it only uses the bot's overall knowledge. Analytics "top intents" will therefore mostly show `None` until the classifier is wired.
7. **Legacy `BotWizard.js`** is still in the repo next to `BotWizardNew.js`; only the "New" variant is routed. The old file should be deleted.

---

## 9. Environment & Dependencies

| Dependency | Purpose | Config |
|---|---|---|
| Google Gemini | LLM for chat + FAQ rerank | `GEMINI_API_KEY` in backend `.env` |
| `httpx` | Website fetch | — |
| `beautifulsoup4` | HTML → text | — |
| `PyPDF2` | PDF parse | — |
| `python-docx` | DOCX parse | — |
| Mongo | Persistence | `MONGO_URL` / `DB_NAME` in backend `.env` |

---

## 10. How to Test the Current Implementation

Prerequisite: log in as a user whose tenant has the **chatbot** app entitled (e.g. `testuser@emergent.com` / `Test123!`).

### A. Create and test a bot end-to-end
1. Navigate to `/setup/chatbot-manager` → **+ Create Bot**.
2. Step 1 — name "Support Bot", tone "Conversational", welcome "Hi, how can I help?". **Save & Continue**.
3. Step 2 — add a **Website** source with any public URL (e.g. your docs site). Wait for `indexed` status.
4. Step 2 — add a **FAQ** source with 3–5 Q&A pairs.
5. Step 3 — add one intent "pricing" with example phrases ("how much does it cost?", "pricing"). Save.
6. Step 4 — keep defaults, **Finish**.
7. Back on the dashboard, click **Activate** (play icon) on the bot.

### B. Live chat
Run against the public endpoint (no token needed):
```bash
curl -X POST "$BACKEND/api/chatbot-manager/bots/$BOT_ID/chat" \
  -H 'Content-Type: application/json' \
  -d '{"content":"what are your pricing plans?"}'
```
Expected: JSON with a natural-language reply and a `conversation_id`. Reuse the `conversation_id` on the next call to continue the session.

### C. Analytics
After a few test conversations, open `/setup/chatbot-manager/analytics/{botId}`. You should see counts update, CSAT (once submitted), and top intents.

### D. Knowledge source CRUD
- **Upload file**: `POST /api/chatbot-manager/bots/{id}/knowledge-sources/upload-file` with a small PDF. Verify `index_status == "indexed"` after the call completes.
- **Reindex**: `POST /api/chatbot-manager/bots/{id}/knowledge-sources/{srcId}/reindex` → re-fetches / re-parses.
- **Delete**: `DELETE /api/chatbot-manager/bots/{id}/knowledge-sources/{srcId}` → source vanishes; future chats stop using it.

### E. CSAT
After any conversation:
```bash
curl -X POST "$BACKEND/api/chatbot-manager/conversations/$CONV_ID/csat" \
  -H 'Content-Type: application/json' \
  -d '{"score":5}'
```

---

## 11. Files Map (for engineers)

```
backend/modules/chatbot_manager/
├── __init__.py
├── api/
│   ├── chatbots_api.py               # Bot CRUD, chat, metrics, public info
│   ├── conversations_api.py          # Conversation CRUD, CSAT, search
│   ├── knowledge_api.py              # Knowledge source CRUD + reindex
│   └── knowledge_api_enhanced.py     # Multipart file upload
├── models/
│   ├── chatbot.py                    # Chatbot + KnowledgeSource + Intent + Channel
│   └── conversation.py               # Conversation + Message + ConversationMetrics
└── services/
    ├── knowledge_retrieval_service.py   # RAG retrieval (website / FAQ / file / CRM)
    ├── website_scraper_service.py       # BeautifulSoup HTML → text
    └── file_parser_service.py           # PDF / DOCX / TXT parsers

frontend/src/chatbot-manager/
├── pages/
│   ├── ChatbotDashboard.js           # Bot list
│   ├── BotWizardNew.js               # Live 4-step wizard
│   ├── BotWizard.js                  # [UNUSED — to be deleted]
│   └── AnalyticsDashboard.js         # Per-bot analytics
├── components/
│   ├── IntentBuilder.js              # Intent + training-phrase editor
│   └── KnowledgeSourceManager.js     # Add / remove knowledge sources
└── services/
    └── chatbotService.js             # axios wrapper — 15 methods
```

---

_End of document. If something is missing here, it probably isn't implemented — tell us and we will add it to the roadmap rather than the docs._
