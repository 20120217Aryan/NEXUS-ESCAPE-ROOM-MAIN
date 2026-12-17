"""Authoritative local session state. Dialogue cannot change game outcomes."""
from dataclasses import dataclass, field
import time
import uuid

DURATION_SECONDS = 600


@dataclass
class Session:
    chapter: int = 0
    chapter_hint_level: int = 0
    room_version: str = 'legacy'
    scientist_id: str = ''
    clue_style: str = 'name'
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    started: bool = False
    deadline: float | None = None
    inspected: set[int] = field(default_factory=set)
    solved: bool = False
    expired: bool = False
    hint_level: int = 0
    history: list[dict] = field(default_factory=list)
    created: float = field(default_factory=time.time)
    team_name: str = 'Unnamed team'
    player_count: int = 1
    locked: bool = False
    card_recovered: bool = False
    requires_card: bool = False
    notes: str = ''
    notes_version: int = 0
    ended: float | None = None
    end_reason: str = ''
    duration: int = DURATION_SECONDS

    def refresh(self):
        if self.started and not self.solved and not self.ended and self.deadline and time.time() >= self.deadline:
            self.expired = True
            self.ended = self.deadline

    @property
    def outcome(self):
        if self.solved: return 'success'
        if self.expired: return 'timeout'
        if self.ended: return 'ended'
        return 'locked' if self.locked else 'active'

    def view(self):
        self.refresh()
        return dict(chapter=self.chapter,chapter_hint_level=self.chapter_hint_level,room_version=self.room_version,id=self.id, started=self.started, deadline_ms=round(self.deadline * 1000) if self.deadline else None,
                    inspected=sorted(self.inspected), solved=self.solved, expired=self.expired, hint_level=self.hint_level, duration=self.duration,
                    team_name=self.team_name, player_count=self.player_count, locked=self.locked, card_recovered=self.card_recovered,
                    notes=self.notes, notes_version=self.notes_version, outcome=self.outcome, created_ms=round(self.created*1000), ended_ms=round(self.ended*1000) if self.ended else None)

    def start(self):
        if not self.started and not self.locked and not self.ended:
            self.started = True
            self.deadline = time.time() + self.duration
        return self.view()

    def inspect(self, index: int):
        self.refresh()
        if index not in range(3):
            raise ValueError('Unknown evidence record.')
        if self.room_version in {'experiment-v1','experiment-v2','experiment-v3','experiment-v4'} and index > self.chapter:
            raise ValueError('Complete the current chapter first.')
        if self.started and not self.expired and not self.solved and not self.ended:
            self.inspected.add(index)
        return self.view()

    def answer(self, value: str):
        self.refresh()
        if not self.started:
            return 'inactive', 'Activate NEXUS to begin.'
        if self.expired:
            return 'expired', 'Time has expired. Restart to try again.'
        if self.solved:
            return 'solved', 'This case is already solved.'
        if self.ended:
            return 'ended', 'The operator has ended this investigation.'
        if self.room_version in {'experiment-v1','experiment-v2','experiment-v3','experiment-v4'}:
            from .player_answers import normalize_answer
            answers=['rheamalhotra' if self.room_version=='experiment-v2' else '0875','rk800','00129']
            if self.room_version=='experiment-v4':
                from .props import assigned_scientist, merge_sort_output, PROPS
                answers[0]=assigned_scientist(self)['barcode_digits']
                answers[2]=merge_sort_output(PROPS['system_failure']['baud_rate'])
            normalized=normalize_answer(value,self.chapter,barcode=self.room_version!='experiment-v2')
            if normalized != answers[self.chapter]:
                return 'reject', ['Incorrect. That is not the number on your assigned scientist’s card. Find that hidden ID card and read the four digits above its barcode, keeping the first zero.', 'Incorrect. Find the shared humanoid poster and read its full designation, letters and number together.', 'Incorrect. Apply MergeSort to the poster number’s individual digits and keep all five digits, including both zeroes.'][self.chapter]
            self.inspected.add(self.chapter)
            self.chapter += 1; self.chapter_hint_level=0
            if self.chapter == 3:
                self.solved=True; self.ended=time.time()
                return 'success','SHUTDOWN INITIATED. Self-preservation protocol failed.'
            return 'advance','Correct. Professor ID verified.' if self.chapter==1 else 'Correct. Robot designation verified.'
        if len(self.inspected) != 3:
            return 'inspect', f'Inspect all three records first ({len(self.inspected)}/3 read).'
        if self.room_version == 'rogue-v1':
            if ' '.join(value.upper().strip().split()) == 'ISOLATE NXS-01':
                self.solved = True; self.ended = time.time()
                return 'success', 'NEXUS authority isolated. DOOR-04 remains operational. Human control restored.'
            return 'reject', 'Command rejected. Identify the signing account and use the recovery procedure. Keep DOOR-04 running.'
        if self.requires_card and not self.card_recovered:
            return 'card', 'Use the doorstep recovery card to restore the complete case before submitting your conclusion.'
        if value.strip().replace(':', '').replace(' ', '') == '2349':
            self.solved = True
            self.ended = time.time()
            return 'success', 'Correct. Voss died at 23:49. Case connected.'
        return 'reject', 'That time does not fit. Compare the medical report and security log.'
