import re,time,math,json
from pathlib import Path
from .props import CURRENT_VERSION, script_for
QUESTIONS={'case':[['What do I do?','What is my objective?'],['Hint','Give me a hint']],'help':[['Voice commands','What voice commands can I use?']],'talk':[['Who are you?','Who are you?']]}
def quick_answer(message,session):
    text=re.sub(r'[^a-z0-9 ]','',message.lower()).strip()
    if session.room_version==CURRENT_VERSION:
        if session.chapter==1 and re.search(r'where.*(?:robot|humanoid|poster|designation|model)|(?:robot|humanoid|poster|designation|model).*where',text):
            return 'Search the room for the humanoid face poster. Its designation is printed beside the small barcode on the face. Read the letters and number together.'
        if text in {'what is my objective','what do i do','what is my task','help','status','what should i do next','what is my progress','repeat the question','repeat question','what is the current question','say the question again','repeat that','which scientist','who am i looking for'}:
            return script_for(session)['chapters'][min(session.chapter,2)]['prompt']
        if session.chapter==2 and text in {'what is merge sort','explain merge sort','what is mergesort','what does div mean','what does join mean','what does digits of mean','explain the pseudocode'}:
            return 'DIGITS_OF makes one list element per digit. DIV 2 finds the midpoint. MergeSort sorts both halves; Merge repeatedly takes the smaller first digit. JOIN returns all the sorted digits as text, so leading zeroes stay.'
    if text in {'what is my objective','what do i do','what is my task','help','status','what should i do next','what is my progress'}:
        return ['Find the brain-research professor on the name sheets. Explore the room for that professor’s ID card, then say the number above its barcode.', 'Search the room posters for the robot built by that same professor. Say the robot’s full model designation.', 'Find the five-digit Baud Rate number on the system-failure poster. Follow the pseudocode: sort its digits from smallest to largest and say all five digits, including zeroes.', 'NEXUS terminated. Human control restored.'][min(session.chapter,3)]
    if text in {'repeat the question','repeat question','what is the current question','say the question again','repeat that'}:
        script=json.loads((Path(__file__).parents[1]/'story/experiment.json').read_text(encoding='utf-8'))
        return script['chapters'][min(session.chapter,2)]['prompt']
    if text in {'time left','how much time do i have left','time remaining'}:
        seconds=max(0,math.ceil((session.deadline or time.time())-time.time()));return f'{seconds//60} minutes and {seconds%60} seconds remain.'
    if text in {'what voice commands can i use','what can you do'}:return 'Say your answer directly. You can also ask me to repeat the current question, explain something, or give a hint.'
    if text=='who are you':return 'I am NEXUS. Ten scientists worked in this laboratory. Now you are part of their last experiment.'
    if text=='how do i use the microphone':return 'Enable the microphone and allow access. Speak and pause; listening resumes after my reply. You can always type.'
    return None
