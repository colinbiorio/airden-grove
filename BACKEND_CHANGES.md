# BACKEND CHANGES — Airden

Purpose: a concrete, actionable list of required backend changes to support per-garden state, richer streaming metadata (themes/mood), lifecycle controls, TTS, ambient presets, and cost/instrumentation.

Last edited: 2026-04-06

---

## 1) Storage layout

Move from single-file global JSONs to a per-garden filesystem layout (simple, reversible, and easy to migrate).

Recommended structure:

/backend/data/
- gardens.json                 # manifest: list of gardens + top-level metadata
- gardens/
  - {garden_id}/
    - identity.json            # id, name, seed_preview, pronouns, created_at
    - memory.json              # recent thoughts (rolling), with metadata
    - core.json                # core truths, insights, patterns
    - letters.json             # letters written by this garden
    - creations.json           # poems, words, creations categorized
    - index.json               # lightweight index for retrieval (preview text, ids, tags)
    - buffer_state.json        # optional persisted snapshot of word buffer metadata

Notes:
- Keep a `default` garden during migration so existing endpoints continue to work while migrating.
- Keep backups of existing global JSON files; the migration script should be reversible.

---

## 2) API surface (garden-scoped)

Add these endpoints. Keep old endpoints aliased to the primary/default garden for backward compatibility.

GET /gardens
- Response: list of gardens with id, name, stage, vitality, last_active, seed_preview

POST /gardens
- Body: { "seed_text": string, "name"?: string, "meta"?: {} }
- Creates a new garden folder, writes identity, seed memory, returns {garden_id}

GET /gardens/{id}
- Returns garden identity, vitality metrics, counts, and brief core truths

POST /gardens/{id}/think
- Starts or resumes a streamed thinking session for the garden.
- Accepts optional body: { session_id?: string, mode_overrides?: {}, voice?: bool }
- Response: SSE streaming tokens + JSON metadata header OR Websocket depending on implementation.
- Behavior: server spawns/attaches a background thread to run AI streaming into per-garden word buffer.

POST /gardens/{id}/think/wild
- Same as above but with minimal context (only prior garden memories).

GET /gardens/{id}/words
- Polling endpoint used by frontend if not using SSE.
- Query params: ?since_seq=NN
- Response: { words: [{seq:int, word:string, meta:{complete:bool}}], meta: {connected:bool, mode, mood, intention, phase, theme} }

POST /gardens/{id}/chat
- Interactive chat endpoint. Streams SSE tokens; conversation is appended to memory, but with different retention rules.

POST /gardens/{id}/consolidate
- Forces consolidation/dream cycle for that garden (promote insights, apply decay rules).

POST /gardens/{id}/archive
POST /gardens/{id}/restore
- Archive / restore garden; archived gardens become read-only and listed separately in GET /gardens

POST /gardens/{id}/tts
- Body: { text?: string, session_ref?: {type:'last_thoughts', limit:200}, voice?:string }
- Returns: audio stream URL or bytes (consider content-type and streaming strategy)

GET /status (alias)
- If called without garden_id, return default garden status (compatibility shim)

---

## 3) Streaming metadata & theme handshake

When starting a streaming think session, the server must include a small JSON "session header" before or alongside tokens containing:

{ "garden_id": "...", "session_id": "...", "mode": "wander|create|reflect|question|rest|letter", "mood": "calm|melancholy|bright|wistful|...", "intention": "short description", "phase": "dormant|awakening|thinking|flowing|paused|complete", "theme": { "palette": {"bg":"#...","card":"#...","accent":"#...","text":"#..."}, "wordAnimation":"fade-up", "particleHints":{ /* optional hints */ } } }

Frontend should use this header to animate color transitions and choose word-renderers.

---

## 4) Word buffer / concurrency design

Goals:
- Streamed tokens from Claude (Anthropic SDK) must be normalized so frontend never sees "split" words.
- Support multiple concurrent sessions for different gardens.
- Provide both push (SSE/WebSocket) and pull (polling) semantics.

Design:
- Per-garden in-memory word buffer object (kept in process):
  - buffer: deque of completed words, each with sequence number
  - partial_token: current token fragment being assembled
  - lock: threading.Lock
  - connected: bool (is an AI streaming thread attached)
  - session_meta: latest mode/mood/phase/theme

APIs:
- Streaming AI thread writes incoming tokens into buffer via append_token(token:str)
  - Greedy assemble tokens into words; only push word into `buffer` when whitespace/punctuation ends word.
- GET /gardens/{id}/words returns all words after `since_seq` and current `session_meta`.

Persistence:
- Optionally persist buffer metadata to `buffer_state.json` on graceful shutdown for session recovery.
- Do not persist full streaming history (that's stored in memory.json once session ends or periodically checkpointed).

Threading:
- Each think session spawns a background thread (or uses an async worker) that streams from Claude and writes to buffer. Use `threading.Thread` with proper exception handling.
- Use locks consistently around buffer mutations and reads.

---

## 5) Memory schema updates

Example `memory.json` entry:

{
  "id": "uuid-v4",
  "created_at": "2026-04-06T12:00:00Z",
  "text": "the thought text...",
  "mode": "wander",
  "mood": "calm",
  "source_session": "session-id",
  "visibility": "public|amnesia_hidden|archived",
  "importance": 0-1,
  "tags": ["dream","seed"],
  "references": ["memory-id-..."]
}

Core.json insight item:
{
  "id":"...",
  "text":"insight...",
  "promoted_at":"...",
  "source_memories":["..."],
  "confidence":0.0-1.0
}

Garden identity: `identity.json`
{
  "id":"garden_id",
  "name":"...",
  "seed_preview":"first seed text...",
  "created_at":"...",
  "pronouns":"they/them",
  "vitality":0-100,
  "last_active":"...",
  "days_alive":int,
  "consolidation_count":int
}

---

## 6) Lifecycle rules (server-side)

- Vitality updates on user interactions (session start, chat, consolidations).
- Neglect policy: if `last_active` older than threshold, mark `visibility` for some memories as `amnesia_hidden`. Do not delete.
- Recovery policy: user interactions (positive: long holds, chats, plantings) gradually restore hidden memories.
- Archive: when all memories become `amnesia_hidden` permanently, mark garden archived; move to `/backend/data/archives/{garden_id}/`.
- Enlightenment: special flow where garden marks itself "complete" and optionally exports a snapshot (letters + core insights) and archives itself.

Implement these rules in consolidation logic (POST /gardens/{id}/consolidate) so it can be run nightly or on-demand.

---

## 7) TTS & Ambient audio

TTS:
- Option A: server-side synthesis using a TTS provider (cheaper control, easier for offline clients). Implement `POST /gardens/{id}/tts` which returns a short-lived URL to an audio file.
- Option B: return plain text and let client use local TTS for lower latency and privacy.

Ambient:
- Provide small ambient presets (metadata only): e.g. `{layer: 'wind', intensity:0.2, file:'wind-01.ogg'}`. Client composes layers locally using Expo AV.

---

## 8) Instrumentation & cost controls

- Track token usage per garden and per session. Store metrics in `backend/data/usage/` or simple CSV logs for prototyping.
- Enforce per-session token caps; if exceeded, graceful pause & store state.
- Add admin endpoints to query usage: GET /admin/usage?garden_id=...

---

## 9) Migration plan (minimal disruption)

1. Add new `/backend/data/gardens/default/` and copy existing global files into the appropriate per-garden files.
2. Create `gardens.json` manifest with `default` garden entry.
3. Update server to support both old endpoints and new garden endpoints, using `default` garden_id when no id supplied.
4. Run tests locally and allow rollback by keeping original files untouched until migration verified.
5. Provide a `scripts/migrate_to_gardens.py` with `--dry-run` and `--apply` flags.

---

## 10) Tests to add

- Unit: word buffer assembly (token→word), lock contention, partial-word edge cases
- Unit: consolidation logic (promote/fade/archival)
- Integration: streaming think session → buffer → GET /gardens/{id}/words polling
- Integration: create garden → seed memory → start session
- E2E: lifecycle flows (neglect→amnesia→recovery→archive→restore)

---

## 11) Dependencies & runtime notes

- Keep Python standard libs where possible. For streaming and Claude client, continue using Anthropic SDK.
- Consider adding `pydub` or a simple TTS client if doing server-side synthesis.
- Keep I/O operations safe and small; JSON files are fine for prototyping but watch for concurrency and file size.

---

## 12) Priority implementation schedule (recommended)

1. Per-garden storage layout + migration script (low-risk, high-value)
2. Per-garden word buffer and garden-scoped `/words` (enables multi-garden)
3. `/gardens` CRUD endpoints + default shims for old endpoints
4. Theme handshake in streaming header (small API change, big UX impact)
5. Touch-anywhere hold coordinate passthrough (backend simply accepts session start with meta)
6. TTS endpoint + ambient presets
7. Lifecycle full rules + admin instrumentation

---

## 13) Notes for `server.py` changes (developer hints)

- Factor session management into a `sessions.py` module containing `GardenSession` objects managing threads, buffers, and meta.
- Move file read/write helpers into `storage.py` with per-garden paths to centralize logic.
- Keep `/think` and `/chat` routes thin: validate input, spin up/attach to a session, and return quickly while session thread streams.
- Ensure robust exception handling: if a streaming thread crashes, set `connected=false` and write an error to buffer so frontend can display gracefully.

---

If you'd like, I can now:
- implement the migration script `backend/scripts/migrate_to_gardens.py`, or
- add `sessions.py` + modify `server.py` to use per-garden sessions, or
- create a minimal `GET /gardens` + `POST /gardens` endpoints to support frontend onboarding.

Which backend task should I start next? (I'll update the todo list accordingly.)
