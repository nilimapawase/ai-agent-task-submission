# AI Coding Agent — Assignment Submission

This submission contains:

- **`ai_agent/`** — a small, generic, autonomous coding agent written in Python 3.11+, built
  on top of the Anthropic Claude API's tool-use (function calling) capability.
- **`node-easy-notes-app/`** — the target repository
  ([callicoder/node-easy-notes-app](https://github.com/callicoder/node-easy-notes-app)),
  with the agent's changes already applied and committed (see `git log`), implementing:
  *"Improve the application so users can better organise and search their notes."*
- **`requirements.txt`** — Python dependencies.
---

## 1. Architecture

```
ai_agent/
├── __init__.py
├── prompts.py               # System prompt + task-framing prompt (provider-agnostic)
├── tools.py                  # Sandboxed tool implementations (list_dir, read_file,
│                              # write_file, search_code, run_shell) + their JSON schemas
├── agent.py                   # CodingAgent: picks a provider and delegates to it
├── main.py                    # CLI entrypoint (--provider gemini|anthropic)
└── providers/
    ├── base.py                # Shared AgentRun result type + small helpers
    ├── gemini_provider.py      # Tool-use loop against Google Gemini (has a free tier)
    └── anthropic_provider.py   # Tool-use loop against Anthropic Claude
```

**Two LLM backends are supported, selected with `--provider`:**

- **`gemini`** (default) — uses `gemini-2.5-flash` via the `google-genai` SDK. Gemini
  2.5 Flash has a genuine, ongoing free tier (unlike Anthropic's API, which requires
  purchased credits even on "evaluation access" accounts) — see
  [ai.google.dev/gemini-api/docs/pricing](https://ai.google.dev/gemini-api/docs/pricing).
  This is the backend actually used for the recorded demo.
- **`anthropic`** — uses `claude-sonnet-4-6` via the `anthropic` SDK, if you have API
  credits available.

Both providers share the exact same `Workspace` sandbox, the same five tools, and the
same system/task prompts in `prompts.py` — only the API request/response plumbing
differs (Anthropic's `tool_use`/`tool_result` content blocks vs. Gemini's
`function_call`/`function_response` parts). This is what "any LLM" in the assignment
brief refers to in practice: the agent's *behavior* (explore → plan → implement →
verify → summarize) is a property of the prompts and tools, not of any one vendor's API.

The design is a **ReAct-style tool-use loop**, not a hand-scripted pipeline:

1. The agent is given only two things: a system prompt describing its role/rules
   (`prompts.SYSTEM_PROMPT`), and a single user message containing the raw product
   request (`prompts.PLAN_INSTRUCTION`).
2. On every turn, Claude decides for itself which tool to call next (or to stop and
   respond with plain text). The agent process just executes whatever tool call comes
   back and returns the result — it has no hardcoded notion of "explore, then plan,
   then implement." That sequencing is something the model chooses to do because the
   system prompt asks for it and because it's the only way to gather the context it
   needs before it can safely call `write_file`.
3. The loop ends naturally when a model turn contains no `tool_use` blocks — at that
   point the assistant's text is treated as the final summary. There's also a hard cap
   (`MAX_ITERATIONS = 40`) as a safety net against runaway loops.

### Tools exposed to the model

| Tool | Purpose |
|---|---|
| `list_dir` | Recursively list files under a directory (skips `.git`, `node_modules`, build output) |
| `read_file` | Read a file's full contents, with line numbers, for grounded edits |
| `write_file` | Create or overwrite a file with complete new content |
| `search_code` | Case-insensitive grep-style search across the repo, to find related code (e.g. all files referencing "note" or "route") |
| `run_shell` | Runs a **whitelisted** subset of read-only/verification commands (`node --check`, `npm install`, `git status/diff/log`, `ls`, `cat`) — used for sanity-checking syntax, never for destructive operations |

All file/shell operations are sandboxed to a single `Workspace` root (`tools.Workspace`),
which resolves every path and rejects anything that escapes the repo directory — so the
agent cannot read or write outside the target project.

There is deliberately **no diff/patch tool**. The agent always writes complete file
contents via `write_file`. For a repo this size, that's simpler and more reliable than
asking the model to produce correct unified diffs, and it forces the model to `read_file`
before editing anything that already exists (enforced by the system prompt), which keeps
edits grounded in the real current file rather than a hallucinated one.

## 2. Agent Workflow (what happens end-to-end)

```
User request
   │
   ▼
[Claude, turn 1] "I need to explore first" → list_dir('.'), read_file(...) × N
   │
   ▼
[Claude, turn N] Emits a short EXECUTION PLAN as text (which files, why)
   │
   ▼
[Claude] Implements the plan via a sequence of write_file calls
   (updating model → controller → routes, in this case)
   │
   ▼
[Claude] Optionally verifies via run_shell('node --check <file>')
   │
   ▼
[Claude] Emits a final SUMMARY OF CHANGES (no more tool calls) → loop exits
   │
   ▼
main.py prints the summary and writes AGENT_RUN_LOG.md with the full transcript
```

Nothing about the *feature design* is hardcoded by the harness — the choice to
implement tags + category + a search endpoint (as opposed to, say, folders, pinning, or
full-text indexing) was made by the model itself while exploring the repo, because the
system prompt explicitly instructs it to make a reasonable product decision when the
request is ambiguous, and to justify that decision in its plan/summary.

## 3. How the repository is explored

The agent has no prior knowledge of this specific repo baked into the prompt. It builds
its understanding purely through tool calls, typically:

1. `list_dir('.')` → sees `app/controllers`, `app/models`, `app/routes`, `config`,
   `server.js`, `package.json`, `Readme.md` — immediately recognizable as an
   Express + Mongoose MVC-ish layout.
2. `read_file('server.js')` and `read_file('package.json')` → confirms stack
   (Express, body-parser, Mongoose/MongoDB), entry point, and how routes are wired in.
3. `read_file('app/models/note.model.js')` → sees the current schema (`title`,
   `content`, `timestamps`) — the natural place to add `tags`/`category`.
4. `read_file('app/routes/note.routes.js')` and
   `read_file('app/controllers/note.controller.js')` → sees the CRUD surface and the
   existing code style (CommonJS, `.then()/.catch()`, consistent error-response shape)
   that any new code needs to match.
5. `search_code('notes')` (or similar) can be used to double check there's no
   frontend/other consumer in the repo assuming a specific response shape.

Only after this does it write a plan and start calling `write_file`.

## 4. What was implemented in `node-easy-notes-app`

The target repo is a **backend-only REST API** (Express + MongoDB/Mongoose) — there is
no frontend in this repo, so "better organise and search notes" was implemented as new
API surface that any client (a future frontend, `curl`, Postman, etc.) can use:

- **`tags: string[]`** and **`category: string`** added to the `Note` model
  (both optional, `category` defaults to `"Uncategorized"`, `tags` defaults to `[]` —
  fully backward compatible with existing notes/clients).
- **`POST /notes`** and **`PUT /notes/:noteId`** now also accept `tags`/`category`.
- **`GET /notes/search?q=&tags=&category=`** — combinable free-text + tag + category
  filtering, case-insensitive, sorted by most recently updated.
- **`GET /notes/tags`** / **`GET /notes/categories`** — distinct-value endpoints so a
  future UI can build tag/category filter chips or dropdowns without guessing.
- Route registration order was fixed so the new literal routes (`/notes/search`,
  `/notes/tags`, `/notes/categories`) are matched **before** the generic
  `/notes/:noteId` route — otherwise Express would treat `"search"` as a `noteId`.

All existing routes/behavior (`create`, `findAll`, `findOne`, `update`, `delete`) are
unchanged in shape and still work with the original request bodies. See the repo's own
`Readme.md` for the new field/endpoint documentation and `curl` examples, and
`git log` inside `node-easy-notes-app/` for the actual commit the agent produced.

## 5. Assumptions & Trade-offs

- **No frontend in scope.** This repo is API-only; there's no UI to wire up. If a
  frontend existed, `search_code` would be used to find where it calls the notes API
  and the agent's plan would extend to updating that consumer too.
- **Tags use OR semantics**, not AND (`tags=work,urgent` returns notes with *either*
  tag). This favors discoverability (broader recall) for a small personal notes app;
  AND-semantics would be a one-line change (`$all` instead of `$in`) if strict filtering
  is preferred.
- **Single `category` per note, multiple free-form `tags`.** This mirrors common
  note-taking UX (Evernote/Notion-style): category = one primary bucket, tags = flexible
  cross-cutting labels — rather than inventing a heavier taxonomy/folder system, which
  felt disproportionate to the size of this app.
- **No full-text/index-backed search engine** (e.g. MongoDB text indexes or
  Elasticsearch) — a case-insensitive regex `$or` search on `title`/`content` is used
  instead. This is intentionally simple for the data size implied by a personal
  notes app; it doesn't scale to millions of notes, but a `$text` index could be
  swapped in later without changing the API shape.
- **Tags are normalized to lowercase/trimmed** server-side (both on write and on
  search) so `"Work"` and `"work"` are treated as the same tag — a reasonable default
  for a search/filter feature, at the cost of losing tag casing as typed by the user.
- **No new npm dependency was added** for search — everything uses Mongoose already in
  `package.json`, keeping the diff minimal and avoiding new install/runtime risk.
- **`run_shell` is intentionally read-only/whitelisted** (no destructive commands like
  `rm`, `git commit`, or arbitrary shell) — a deliberate scoping trade-off so the agent
  can verify its own work (`node --check`, `npm install`) without being able to damage
  the repo or the host.
- **API key availability during grading**: `ai_agent/` is fully generic and will run
  this same explore → plan → implement → verify → summarize loop against *any* repo and
  *any* request, given `ANTHROPIC_API_KEY` (see "How to run" below) — that's exactly what
  will be exercised live in the follow-up interview with a new request.

## 6. How to run

### Setup

```bash
cd <this-folder>
python3 -m venv venv
source venv/bin/activate        # on Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### Option A — Gemini (free, recommended)

Get a free API key at **https://aistudio.google.com/apikey** (no credit card required),
then:

```bash
export GEMINI_API_KEY=...                     # Windows PowerShell: $env:GEMINI_API_KEY="..."
python -m ai_agent.main \
  --repo ./node-easy-notes-app \
  --request "Improve the application so users can better organise and search their notes."
```

(`--provider gemini` is the default, so it can be omitted.)

### Option B — Anthropic Claude (requires API credits)

```bash
export ANTHROPIC_API_KEY=sk-ant-...
python -m ai_agent.main \
  --repo ./node-easy-notes-app \
  --request "Improve the application so users can better organise and search their notes." \
  --provider anthropic
```

Either way, the agent prints its exploration, plan, tool calls, and final summary live to
the terminal, and saves a full transcript to `node-easy-notes-app/AGENT_RUN_LOG.md`.

Because the repo already contains the agent's committed changes (see `git log`), running
it again will simply have the model discover the feature already exists and either report
that, or make incremental improvements — which is itself a good demonstration of the agent
adapting to the current state of the code rather than blindly re-applying a fixed patch.

### Try it on a fresh copy / a new request (e.g. for the follow-up interview)

```bash
git clone https://github.com/callicoder/node-easy-notes-app.git /tmp/fresh-repo
python -m ai_agent.main --repo /tmp/fresh-repo --request "<any new product request>"
```

### Running the modified Node app itself (optional, requires MongoDB)

```bash
cd node-easy-notes-app
npm install
# requires a local MongoDB at mongodb://localhost:27017 (see config/database.config.js)
node server.js
# then, e.g.:
curl -X POST http://localhost:3000/notes -H "Content-Type: application/json" \
  -d '{"title":"Sprint planning","content":"Q3 roadmap","tags":["work","meeting"],"category":"Work"}'
curl "http://localhost:3000/notes/search?q=roadmap"
```
