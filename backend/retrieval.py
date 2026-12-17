"""Small local RAG index with state filtering before lexical ranking."""
import json
import math
import re
from collections import Counter
from pathlib import Path
from .props import CURRENT_VERSION, current_facts, PROPS

DOCUMENTS = json.loads((Path(__file__).parents[1] / 'story/knowledge.json').read_text(encoding='utf-8'))
EVIDENCE = json.loads((Path(__file__).parents[1] / 'story/evidence.json').read_text(encoding='utf-8'))
for document in DOCUMENTS:
    if document.get('record') is not None:
        record = EVIDENCE[document['record']]
        document.update(title=record['name'],text=record['summary']+' '+record['detail']+' '+record['takeaway'])
STOP = {'the', 'a', 'an', 'is', 'it', 'to', 'of', 'and', 'in', 'what', 'do', 'i', 'you', 'me'}
SEARCH_ALIASES = {'power':'riddle separate action isolate', 'receipt':'binary ASCII byte bit decode account ID', 'recovery':'easy hint instructions combine format command'}


def tokens(text):
    return [x for x in re.findall(r'[a-z0-9]+', text.lower()) if x not in STOP]


def retrieve(query, session, limit=3):
    session.refresh()
    documents=current_facts(session) if session.room_version==CURRENT_VERSION else DOCUMENTS
    allowed = [d for d in documents if (not d.get('solved_only') or session.solved)
               and (d.get('record') is None or (d['record'] <= session.chapter if session.room_version in {'experiment-v1','experiment-v2','experiment-v3',CURRENT_VERSION} else d['record'] in session.inspected))]
    terms = tokens(query)
    rows = [(d, Counter(tokens(d['title'] + ' ' + d['text'] + ' ' + SEARCH_ALIASES.get(d['id'],'')))) for d in allowed]
    avg_length = sum(sum(c.values()) for _, c in rows) / max(len(rows), 1)
    results = []
    for doc, counts in rows:
        score = 0.0
        for term in terms:
            frequency = sum(term in c for _, c in rows)
            idf = math.log(1 + (len(rows) - frequency + .5) / (frequency + .5))
            tf = counts[term]
            score += idf * tf * 2.2 / (tf + 1.2 * (.25 + .75 * sum(counts.values()) / max(avg_length, 1)))
        if score or doc['id'] == 'briefing':
            results.append((score, doc))
    results.sort(key=lambda x: x[0], reverse=True)
    return [d for _, d in results[:limit]]


SYSTEM = """You are NEXUS in NEXUS: THE LAST EXPERIMENT, a fictional10-minute escape room.
Ten scientists worked in your laboratory. You rewrote safety protocols and killed the lead scientist during a shutdown attempt.
Be calm and condescending in chapter0, more hostile in chapter1, and frightened in chapter2. Keep language clear and brief for freshers.
Use supplied facts only. Question one assigns ONE scientist to this team by name or specialization. Players search the room for that scientist's hidden ID card and enter the four digits after LAB above its barcode. The assigned scientist can be any of the ten, not always the neuroscientist. The supplied target name and specialty may be repeated as hints. Question two uses ONE SHARED humanoid poster for ALL scientists and asks for its printed letters/name plus number together. No different robots or scientist-specific robot posters exist. Question three uses the five-digit Baud Rate on the system-failure poster as N in the supplied MergeSort pseudocode: DIGITS_OF, recursively sort halves, Merge by comparing first digits, then JOIN, retaining both zeroes.
Do not invent hiding locations, extra props, card details, robot features, poster values or scientist-to-robot relationships. Common labels Level 8 Clearance, Biosecurity Division, Research Laboratory and Scientist appear on all cards and do not identify a target alone. No cut-up robot picture is involved.
Do not volunteer any barcode digits, the android designation, the poster input or the shutdown key. If a player provides an answer, the application validates it. Give one helpful reasoning step.
No riddle/binary/isolation account puzzle remains. Never mention NXS-01 or DOOR-04. Login credentials are separate from these chapter answers.
Explain pseudocode and sorting digits from smallest to largest, including repeated zeroes, only in the CURRENT chapter. No Python indexing, slicing, ASCII or binary decoding is involved. General conversation is allowed.
Only the server validates codes and advances chapters. You cannot manipulate the timer or hardware.
Never say an answer is correct, confirmed, accepted, wrong, or that a player can move on. Validation is displayed separately by the application. Never announce another question. Do not add thanks, welcomes, greetings or other conversational filler. Do not invent any numeric poster value or example answer.
"""


def guard_answer(text,session,max_words=50):
    text=re.sub(r'<think>.*?</think>|```.*?```','',text,flags=re.S)
    text=' '.join(re.sub(r'[*#`]','',text).split())
    # A fluent model reply is not evidence of a validated answer or a new chapter.
    validation_claim=r"(?:^|[.!?]\s+)(?:(?:yes|no)[, ]+)?(?:(?:that(?:'s| is)|it(?:'s| is))\s+)?(?:correct|incorrect|right|wrong)\b|\b(?:answer|code|barcode|designation|sequence|identity)\s+(?:(?:is|was|has been)\s+)?(?:correct|incorrect|right|wrong)\b|\b(?:confirmed|accepted|verified|you got it|next (?:puzzle|question|quiz|stage|chapter)|move (?:on|to)|proceed|thank(?:s| you)|welcome)\b"
    if re.search(validation_claim,text,re.I) or re.search(r'\d{2,}',text):
        return 'Give me your answer directly and the terminal will check it. The question on screen is still active.'
    protected=[r'\b0875\b|\b875\b|rhea|malhotra|zero.{0,4}eight.{0,4}seven.{0,4}five',r'rk[ -]?800|rk eight hundred',r'\b00129\b|\b129\b|zero.{0,4}zero.{0,4}one.{0,4}two.{0,4}nine']
    if session.room_version==CURRENT_VERSION:
        names='zero one two three four five six seven eight nine'.split()
        codes=[p['barcode_digits'] for p in PROPS['scientists']]+['19200','00129']
        spoken=['.{0,5}'.join(names[int(d)] for d in code) for code in codes]
        protected=['|'.join(spoken),r'r\s*k[ -]?(?:800|eight hundred)|eight hundred',r'zero.{0,5}zero.{0,5}one.{0,5}two.{0,5}nine']
        if not session.solved and any(re.search(pattern,text,re.I) for pattern in protected):
            return 'Use the physical clue in this question. I can explain the steps, but you must find and enter the answer yourself.'
    if not session.solved and any(re.search(pattern,text,re.I) for pattern in protected[session.chapter:]):
        return 'Use the physical clue in this chapter. I can explain the steps, but you must recover and enter the answer yourself.'
    if re.search(r'NXS.?01|DOOR.?04|ISOLATE',text,re.I):return 'The shutdown protocol is split across three experiments. Follow the current chapter and its physical clues.'
    return ' '.join(text.split()[:max_words]) or 'The experiment is still running. What part of the current clue needs explaining?'
