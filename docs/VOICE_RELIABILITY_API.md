# Voice reliability contract

Answer validation stays deterministic: only the current-stage code can advance a session. Incorrect codes, including punctuated speech transcripts such as `0012.`, return `answer_result: reject` without changing the chapter. Model-generated conversation must never announce validation or progression.

A voice-source message consisting only of courtesy or common transcription filler returns `route: ignored_speech`, `speak: false`, an empty answer, and unchanged state. It is recorded for review, without adding a model reply or model context. Typed conversation remains available. Existing request fields remain unchanged.

The player interface speaks the server validation message before the next narrative. It fetches and displays the new current question immediately after acceptance, ignores older chapter snapshots, and suppresses delayed replies to earlier questions. Initial narration waits two seconds after login; the first question waits another two seconds after the introduction finishes. Sentence boundaries receive short pauses. All waits are cancellable.

Default offline speech is Kokoro am_michael, speed 0.98. Cache keys include this voice so old female audio cannot be reused. Microphone recordings need sustained speech and a short post-playback cooldown to reduce clicks and echoes. Low-confidence non-speech and bare courtesy transcriptions are discarded.
