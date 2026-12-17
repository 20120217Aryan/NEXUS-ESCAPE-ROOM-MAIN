"""Physical prop transcription and per-team scripts. Solutions stay on the server."""
import copy
import json
import secrets
from pathlib import Path

STORY = Path(__file__).resolve().parents[1] / 'story'
CURRENT_VERSION = 'experiment-v4'
PROPS = json.loads((STORY / 'props.json').read_text(encoding='utf-8'))
SCIENTISTS = {row['id']: row for row in PROPS['scientists']}
PSEUDOCODE = (STORY / 'merge-sort.txt').read_text(encoding='utf-8').strip()


def choose_assignment():
    return secrets.choice(tuple(SCIENTISTS)), secrets.choice(('name', 'specialization'))


def merge_sort_output(number):
    def merge_sort(values):
        if len(values)<=1: return values
        mid=len(values)//2
        left,right=merge_sort(values[:mid]),merge_sort(values[mid:])
        result=[];i=j=0
        while i<len(left) and j<len(right):
            if left[i]<=right[j]: result.append(left[i]);i+=1
            else: result.append(right[j]);j+=1
        return result+left[i:]+right[j:]
    return ''.join(merge_sort(list(str(number))))


def assigned_scientist(session):
    return SCIENTISTS[session.scientist_id]


def script_for(session):
    source=STORY/'experiment.json' if session.room_version==CURRENT_VERSION else STORY/'legacy-v3/experiment.json'
    script = json.loads(source.read_text(encoding='utf-8'))
    if session.room_version != CURRENT_VERSION:
        return script
    person = assigned_scientist(session)
    target = person['name'] if session.clue_style == 'name' else 'the scientist whose specialization is ' + person['specialization']
    chapter = script['chapters'][0]
    chapter['prompt'] = (f'Ten scientists worked in this laboratory. Your target is {target}. '
                         'Their ID card is hidden somewhere in this room. Explore the room and find that card. '
                         'Read the four digits printed above its barcode, after LAB. Tell me those four digits, including the first zero.')
    chapter['question'] = f'Find {target}. What four digits are printed above the barcode on their hidden ID card?'
    chapter['summary'] = chapter['detail'] = chapter['prompt']
    return script


def current_facts(session):
    """RAG facts deliberately omit barcode digits, robot answer and poster input."""
    script = script_for(session)
    rows = [{'id': 'briefing', 'title': script['title'], 'text':
             'NEXUS is a rogue AI in a ten-minute escape room. Three physical-room puzzles recover its shutdown failsafe. '
             'Players must find physical props. Entry credentials are separate. Ten scientist ID cards are hidden in the room.'}]
    for i, chapter in enumerate(script['chapters'][:min(session.chapter + 1, 3)]):
        rows.append({'id': ['scientist', 'android', 'kernel'][i], 'record': i,
                     'title': chapter['name'], 'text': chapter['prompt']})
    if session.chapter == 0:
        person = assigned_scientist(session)
        rows.append({'id': 'target', 'title': 'Assigned scientist', 'record': 0,
                     'text': f"This team's target is {person['name']}, specialization {person['specialization']}. "
                     'Their card says Biosecurity Division, Research Laboratory, Level 8 Clearance and Scientist. '
                     'Those labels are shared by all ten cards. Only the assigned scientist card is valid. '
                     'Look above the barcode at the lower right; say the four digits after LAB, preserving the initial zero. '
                     'Do not invent a hiding place or read the answer from a different card.'})
    return rows


def operator_props():
    result = copy.deepcopy(PROPS)
    result['pseudocode'] = PSEUDOCODE
    return result
