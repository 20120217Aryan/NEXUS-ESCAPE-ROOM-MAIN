# Physical prop puzzle contract (experiment-v4)

POST /api/sessions assigns one of ten transcribed scientist cards and a name/specialization clue style, once. Both persist in the local session snapshot; answers and the entire roster are not added to the public session view. A scientist_assigned event preserves the original assignment and expected code for operator review. Old room versions remain archived/read-only in player APIs.

GET /api/sessions/{id}/stage returns only the active question and its spoken script. Q1 names the selected scientist or their unique specialization and asks for the four digits above the hidden card barcode. No name-only answer is accepted. LAB-xxxx, four digits and spoken individual digits are accepted only when they match that team's assigned card, retaining the initial zero. Another scientist's valid code is rejected.

Q2 always asks for the shared humanoid poster designation, letters/name and number together (RK800). Q3 asks for the five-digit output of the supplied MergeSort pseudocode using the poster's Baud Rate integer 19200; leading zeroes remain required. The stage payload includes pseudocode only for Q3, never future questions or answers.

Chat, repeat-question, objective and hint routes use the same per-session script. The RAG context uses only stage-available descriptions and redacts prop solutions; model prose cannot validate answers or move stages. Existing explicit feedback, stale-chapter checks, male voice and opening pauses remain.

GET /api/operator/props returns the organizer's full extracted roster, source metadata, fixed android, poster and pseudocode. It is a local operator resource, not linked in player screens. Existing operator/session export routes retain team history. The player keeps the full-screen green face, subtitles, one hint button and optional typing; a pseudocode control appears only in Q3.
