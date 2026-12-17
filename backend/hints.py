"""Progressive hints keep the explanation consistent with the actual puzzle."""
import re
from .props import CURRENT_VERSION, assigned_scientist


def is_hint_request(message):
    text=message.lower().strip(' .!?')
    text=re.sub(r'^(?:hey\s+)?nexus[, :]*','',text).strip()
    return bool(re.match(r'^(?:(?:please|can you|could you)\s+)*(?:hint|next hint|another hint|give me .*hint|i need .*hint|help me with .*hint)',text))


def hint_for(session):
    session.refresh()
    hints=[
      ['The clue points to the brain and nervous system. Look through the professor-name sheets for the matching specialty, then explore the room for that professor’s ID card.', 'Do not submit the professor’s name. Search the room for their hidden card. Look at the digits printed just above its barcode.', 'The barcode answer is four digits. Read the number above the barcode on the neuroscience professor’s card, including the zero at the beginning.'],
      ['Stay with the same professor whose card you found. Explore the room’s posters to discover which robot that person created.', 'Find the poster connecting that professor with a robot. Read the robot’s full model designation, including letters and numbers.', 'You need the robot’s complete model name. It begins with RK and ends in three digits. Look for it on the professor’s robot poster.'],
      ['Explore the system-failure posters. Find the five-digit integer marked Baud Rate. That is the input for the pseudocode.', 'Split the number into separate digits. Arrange them from smallest to largest. Keep every digit, including repeated zeroes.', 'For example, sorting the digits of 53010 produces 00135. Apply the same rule to the number on your poster. Say your five-digit result, keeping its starting zeroes.']]
    if session.room_version==CURRENT_VERSION:
        person=assigned_scientist(session)
        hints=[
          [f"Your target is {person['name']}, the {person['specialization']}. Explore the room and find that scientist’s hidden ID card.",
           f"Match the name {person['name']} or the specialization {person['specialization']} on the card. Look just above the barcode at the lower right.",
           'Read only the four digits after LAB above the barcode. Keep the first zero. The scientist’s name and the shared Level 8 label are not the answer.'],
          ['All ten scientist routes use the same humanoid poster. Search for the large robot face in the room.',
           'Look on the humanoid’s face beside the small barcode. Read the letters and number printed there.',
           'The full designation has two letters followed by three digits. Say both parts together, not the scientist’s name.'],
          ['Find the poster saying I SEE HUMANS BUT NO HUMANITY. Read the five-digit number after Baud Rate; use it as N.',
           'DIGITS_OF makes separate digits. MergeSort splits the list in halves, sorts each half, then repeatedly takes the smaller first digit. The final order is smallest to largest.',
           'JOIN keeps every digit as text. Keep both zeroes at the beginning, then the remaining digits from smallest to largest. You must say five digits.']]
    if session.locked:text='Authenticate with the three outside-room clues first.'
    elif session.solved:text='NEXUS is terminated. Human control restored.'
    elif session.expired or session.ended:text='The experiment has ended. This team’s activity remains saved.'
    else:
        session.chapter_hint_level=min(3,session.chapter_hint_level+1);session.hint_level+=1
        text=hints[session.chapter][session.chapter_hint_level-1]
    return dict(answer=text,sources=[],actions=[],hint={'level':session.chapter_hint_level,'total':3,'text':text},state=session.view())
