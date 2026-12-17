# Local team session API contract

The service listens on this laptop only. The operator dashboard is a trusted local
control surface, not a remote multi-user administration service. Host and Origin
checks reject other web sites. There is no account password or cloud service.

## State and durability

Every `POST /api/sessions` creates an independent team, initially locked. Two
correct external room passwords unlock it and start a 600-second investigation.
Passwords are case-insensitive and ignore surrounding whitespace. The doorstep
card is used after unlocking. It restores an extra dossier; it is not an entrance
password. The existing medical evidence puzzle remains the playable demo content.

Session views retain the existing `id`, `started`, `deadline_ms`, `inspected`,
`solved`, `expired`, `hint_level`, and `duration` fields. New fields are
`team_name`, `player_count`, `locked`, `card_recovered`, `notes`, `notes_version`, `outcome`,
`created_ms`, and `ended_ms`. Outcome is `locked`, `active`, `success`, `timeout`,
or `ended`. Deadlines are wall-clock UTC milliseconds and continue across restarts.

SQLite commits each mutation and timestamped event on the local laptop. Full chat
turns are archived separately from the small recent model context. Browser reset
must create a new session; it never deletes history. Raw microphone recordings are
not stored. Typed/voice source and transcripts can be attached to a chat turn.

## Endpoints

| Method/path | Body | Result |
|---|---|---|
| POST `/api/sessions` | optional `{team_name,player_count}` | new locked view |
| GET `/api/sessions` | — | `{sessions:[view...]}`, newest first |
| GET `/api/sessions/{id}` | — | current view, refreshed deadline |
| POST `/api/sessions/{id}/unlock` | `{password_one,password_two}` | `{result,message,state}`; result `success` or `reject` |
| POST `/api/sessions/{id}/start` | — | existing view; 403 if locked, cannot bypass passwords |
| POST `/api/sessions/{id}/inspect` | `{record:0..2}` | view; only active sessions gain inspected records |
| POST `/api/sessions/{id}/answer` | `{answer}` | `{result,message,state}`; card and all records required before success |
| POST `/api/sessions/{id}/card` | `{code}` | `{result,message,state,dossier?}`; inactive/closed attempts do not recover card |
| GET `/api/sessions/{id}/card` | — | `{state,dossier}`; dossier is null until recovered, then survives restart |
| POST `/api/sessions/{id}/notes` | `{notes,version?}` | view, saves notebook up to 10,000 characters; lower versions are ignored and archived as rejected writes |
| POST `/api/sessions/{id}/end` | optional `{reason}` | closed view |
| GET `/api/sessions/{id}/events` | — | `{session,events:[{id,at,type,data}]}` chronological |
| GET `/api/sessions/{id}/export` | — | same payload as downloadable JSON |
| POST `/api/sessions/{id}/events` | `{type,data}` | `{ok:true}` for UI interactions/technical errors |
| GET `/api/operator/config` | — | operator-only local configuration, including entrance passwords |
| PUT `/api/operator/config` | `{password_one,password_two,card_code,duration_seconds,password_one_label?,password_two_label?}` | saved configuration; applies to future unlocks, duration copied into new sessions |
| GET `/api/game/config` | — | public labels and duration, no passwords |

`POST /api/chat` adds optional `source: "typed"|"voice"` and archives all routes,
including hints, commands, guide replies, failed requests and final guarded model
replies. `/api/tts` and `/api/stt` accept an optional `X-Session-ID` header to
record voice-engine failures and successful transcription timing. Existing callers
remain compatible. All locked chat requests return an activation instruction and
cannot execute investigation commands.

Unknown sessions return404, invalid body fields422, access before unlocking403,
and unavailable local voice/model engines503. Unlock rejection uses200 with
`result:"reject"` so the player can correct the clues. No deletion endpoint exists.

## Engine startup status

`GET /api/health` returns `model_installed` for presence in Ollama's model list,
and `model_ready` only once its background initialization has succeeded.
`warming` is true while any local engine is initializing. `engines` contains
`model`, `voice` and `stt` entries, each with `state` (`warming`, `ready`, `error`),
`attempt`, and nullable `error`. `stt_ready` retains its prior files-available
meaning; `stt_initialized` reports whether initialization has completed.

Startup initializes all engines concurrently without holding up the server.
Model startup retries a concurrently launching Ollama and evaluates a real system
prompt plus one output token, rather than merely loading an empty prompt. After
failed startup, checking health after Ollama becomes available retries the model
in the background. Cold initialization still takes time; status reflects that
instead of promising instant readiness.

## Configuration and backup

`story/access.json` ships editable placeholder passwords `ATHENA` and `409`, and
doorstep card code `REWIND`. Set actual room clues in the local operator panel
before a live game. Stored configuration lives beside archived sessions and takes
precedence over defaults. Data path defaults to `data/nexus.sqlite3`; the
`NEXUS_DATABASE` environment variable overrides it for backups and isolated tests.
Copy the database while the app is closed for a straightforward complete backup.

## Verification plan

Exercise rejected and successful unlocks, start bypass prevention, independent
team state, every conversation route, card prerequisite, inspection/answer events,
notes, operator ending, expired clocks, export and database reload with cleared
memory cache. Run existing game/command/RAG tests with endpoint unlock fixtures
updated for the intentional new access contract. Local fake-model tests establish
backend rules, not actual voice quality or local-model performance.
