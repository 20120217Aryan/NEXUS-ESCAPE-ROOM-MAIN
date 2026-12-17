"""Only player utterances enter deterministic answer validation, never model prose."""
import re
import unicodedata

DIGITS=dict(zip('zero one two three four five six seven eight nine'.split(),'0123456789'))
DIGITS.update(oh='0',o='0')


def is_voice_filler(message):
    # Whisper can decode room noise or a playback tail as these standalone phrases.
    text=re.sub(r'[^a-z ]','',message.lower())
    return ' '.join(text.split()) in {'thank you','thanks','thank you very much',
        'youre welcome','you are welcome','welcome','thanks for watching','thank you for watching',
        'bye','bye bye','please subscribe'}

def normalize_answer(value,chapter,barcode=False):
    text=unicodedata.normalize('NFKD',value).encode('ascii','ignore').decode().lower().strip(' .!,')
    text=re.sub(r'\b(?:doctor|dr|professor|prof)\.?\s*','',text) if chapter==0 else text
    if chapter==0 and not barcode:
        text=re.sub(r'[^a-z0-9]','',text)
        return 'rheamalhotra' if text in {'rheamalhotra','riamalhotra','rheamalhothra'} else text
    text=text.replace('eight hundred','800')
    if chapter==0 and barcode:
        text=re.sub(r'^lab[\s-]*','',text)
    return re.sub(r'[^a-z0-9]','',''.join(DIGITS.get(w,w) for w in text.split()))

def answer_candidate(message,chapter,barcode=False,expected_code=None):
    text=message.strip().strip('.!,;:').strip()
    # Asking about a possible answer or negating an answer must not submit it.
    if '?' in text or re.search(r"\b(?:not|don't|dont|do not|never|is it|could it|would it|what|why|how|can you|tell me|give me)\b",text,re.I):return None
    prefix=r'^(?:(?:i think|i believe)\s+)?(?:(?:my|the)\s+answer\s+is|it is|its|it\'s|the (?:professor|scientist)(?:\x27s)?(?: name)? is|the (?:name|code|designation|output|key|barcode|number|barcode number) is|my answer|answer|enter|submit|verify|check|say)\s*[:,-]?\s*'
    stripped=re.sub(prefix,'',text,flags=re.I)
    explicit=stripped!=text
    normalized=normalize_answer(stripped,chapter,barcode=barcode)
    known=[expected_code or ('0875' if barcode else 'rheamalhotra'),'rk800','00129'][min(chapter,2)]
    if normalized==known:return stripped
    if explicit and stripped.strip():return stripped[:80]
    if chapter==0 and barcode and re.fullmatch(r'lab[\s-]*\d{4}',text,re.I):return stripped
    if chapter==0 and barcode and text.lower().startswith('lab') and normalized.isdigit():return stripped
    if chapter==0 and barcode:
        from .props import SCIENTISTS
        if normalized in {normalize_answer(p['name'],0,barcode=True) for p in SCIENTISTS.values()}:return stripped
    if chapter==1 and re.fullmatch(r'r\s*k',text,re.I):return stripped
    if re.fullmatch(r'(?:[0-9\s,.\-]+|(?:zero|one|two|three|four|five|six|seven|eight|nine|oh)(?:[\s-]+(?:zero|one|two|three|four|five|six|seven|eight|nine|oh))*)',text,re.I):return stripped
    if chapter==0 and re.match(r'^(?:dr\.?|doctor|professor|prof\.?)\s+',text,re.I):return stripped
    if chapter==1 and re.fullmatch(r'[a-z]{1,4}[ -]*\d{2,6}',text,re.I):return stripped
    return None
