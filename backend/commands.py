"""Explicit player commands mapped to a small set of UI actions.

Only the player's message is parsed. Model-generated prose never becomes executable UI.
"""
import re

UNITS = {word: n for n, word in enumerate('zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen'.split())}
UNITS.update({'oh': 0, 'o': 0})
TENS = {'twenty':20, 'thirty':30, 'forty':40, 'fifty':50}


def number(parts):
    if len(parts) == 1:
        if parts[0].isdigit(): return int(parts[0])
        return UNITS.get(parts[0], TENS.get(parts[0]))
    if len(parts) == 2:
        a, b = parts
        if a in TENS and b in UNITS and UNITS[b] < 10: return TENS[a] + UNITS[b]
        if a in UNITS and b in UNITS and UNITS[a] < 10 and UNITS[b] < 10: return UNITS[a]*10 + UNITS[b]
    return None


def parse_time(text):
    raw = text.lower().replace('-', ' ')
    match = re.search(r'\b(\d{1,2})\s*[:.]\s*(\d{2})\b', raw)
    if match:
        hours, minutes = map(int, match.groups())
    else:
        match = re.search(r'\b(\d{4})\b', raw)
        if match:
            hours, minutes = int(match[1][:2]), int(match[1][2:])
        else:
            words = [w for w in re.findall(r'[a-z]+|\d+', raw) if w in UNITS or w in TENS or w.isdigit()]
            candidates = set()
            for split in range(1, len(words)):
                h, m = number(words[:split]), number(words[split:])
                if h is not None and m is not None and h < 24 and m < 60: candidates.add((h,m))
            if len(candidates) != 1: return None
            hours, minutes = candidates.pop()
    if re.search(r'\bp\.?\s*m\.?\b', raw):
        if not 1 <= hours <= 12: return None
        hours = hours % 12 + 12
    elif re.search(r'\ba\.?\s*m\.?\b', raw):
        if not 1 <= hours <= 12: return None
        hours %= 12
    if not 0 <= hours < 24 or not 0 <= minutes < 60: return None
    return f'{hours:02}:{minutes:02}'


def interpret(message, session, draft=''):
    original = message.strip()
    text = re.sub(r'\s+', ' ', original.lower()).strip(' .!')
    text = re.sub(r'^(?:(?:hey\s+)?nexus[, :]*)', '', text).strip()
    text = re.sub(r'^(?:(?:please|could you|can you|would you)\s+)+', '', text).strip()
    if re.search(r"\b(?:do not|don't|never|not yet)\b", text): return None
    if text.endswith('?') and not re.match(r'^(?:open|show|read|inspect|enter|put|fill|set|submit|verify|add|write|save|note)\b', text): return None

    note = re.match(r'^(?:add (?:a )?note(?: that)?|note(?: that)?|write (?:a )?note(?: that)?|save (?:a )?note(?: that)?)\s*[:,-]?\s+(.+)$', text)
    if note:
        # Preserve the player's capitalization when extracting dictated text.
        value = original.rstrip(' .!')[-len(note[1]):][:600]
        return dict(answer='I have added that to your notebook.', actions=[dict(type='append_note',value=value)])

    if re.match(r'^(?:close (?:the )?(?:record|file|report|evidence|medical report|security log|statement)|return to (?:nexus|case desk)|go back)$',text):
        return dict(answer='Back to the investigation.',actions=[dict(type='close_record')])

    if re.match(r'^(?:open|show|read|inspect|bring up)\b',text):
        aliases=[r'scientist|architect|personnel|first|one|1',r'android|witness|second|two|2',r'kernel|python|system failure|third|three|3']
        hits=[i for i,p in enumerate(aliases) if re.search(p,text)]
        index=hits[0] if len(hits)==1 else min(session.chapter,2) if re.search(r'current|clue|chapter',text) else None
        if index is not None:
            if index>session.chapter:return dict(answer='Complete this chapter before opening the next experiment.',actions=[])
            return dict(answer='Opening the chapter clue.',actions=[dict(type='open_record',record=index)])
        return None
    submit=bool(re.match(r'^(?:submit|execute|run|verify|check my answer|confirm my answer)\b',text))
    fill=bool(re.match(r'^(?:enter|put|fill|set|my answer is)\b',text))
    if not(submit or fill):return None
    if session.expired or session.solved or session.ended:return dict(answer='This experiment is closed.',actions=[])
    value=re.sub(r'^(?:submit|execute|run|verify|enter|put|fill|set|my answer is)\s*','',text).strip(' .')
    if submit and value in {'','my answer','my code','answer','code'}:value=draft.strip()
    if re.fullmatch(r'[a-z0-9 -]{1,100}',value or ''):
        words={'zero':'0','oh':'0','one':'1','two':'2','three':'3','four':'4','five':'5','six':'6','seven':'7','eight':'8','nine':'9'}
        value=''.join(words.get(w,w) for w in value.split()).upper()
        return dict(answer='Checking your answer.' if submit else 'Answer entered; it is not submitted yet.',actions=[dict(type='submit_answer' if submit else 'fill_answer',value=value)])
    return dict(answer='Enter the answer exactly as it appears, keeping any leading zeroes.',actions=[])
