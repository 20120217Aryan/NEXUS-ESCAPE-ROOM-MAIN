import tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import httpx
from backend.app import app,sessions
from backend.storage import Archive
from backend.player_answers import answer_candidate,normalize_answer
from backend.retrieval import guard_answer
from tests.test_experiment import FakeOllama

class VoiceFlowTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp=tempfile.TemporaryDirectory();self.store=Archive(Path(self.temp.name)/'voice.sqlite3')
        self.patcher=patch('backend.app.archive',self.store);self.patcher.start()
        assignment=patch('backend.app.choose_assignment',return_value=('rhea-malhotra','specialization'));assignment.start();self.addCleanup(assignment.stop)
        sessions.clear();self.model=FakeOllama();app.state.client=self.model
        self.client=httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://testserver')
        self.key=(await self.client.post('/api/sessions',json={'team_name':'Voice team'})).json()['id']
    async def asyncTearDown(self):
        await self.client.aclose();self.patcher.stop();self.temp.cleanup()
    async def unlock(self):
        await self.client.post(f'/api/sessions/{self.key}/unlock',json={'password_one':'23:49','password_two':'409','card_code':'REWIND'})
    async def chat(self,message,chapter):
        return (await self.client.post('/api/chat',json={'session_id':self.key,'message':message,'source':'voice','expected_chapter':chapter})).json()
    async def test_stage_discloses_current_question_only(self):
        self.assertIsNone((await self.client.get(f'/api/sessions/{self.key}/stage')).json()['current'])
        await self.unlock()
        stage=(await self.client.get(f'/api/sessions/{self.key}/stage')).json()
        self.assertEqual(stage['current']['name'],'The Hidden Identity')
        self.assertNotIn('RK800',str(stage));self.assertNotIn('Python',str(stage));self.assertNotIn('0875',str(stage))
        self.assertNotIn('00129',str(stage));meta=(await self.client.get('/api/experiment')).json();self.assertEqual(meta['chapters'],3);self.assertNotIn('opening',meta)
    async def test_spoken_answers_advance_without_submit_command(self):
        await self.unlock()
        first=await self.chat('zero eight seven five',0)
        self.assertEqual(first['answer_result'],'advance');self.assertEqual(first['state']['chapter'],1)
        stale=await self.chat('zero eight seven five',0);self.assertEqual(stale['route'],'stale')
        self.assertEqual(stale['state']['chapter'],1)
        question=await self.chat('Is RK800 correct?',1);self.assertNotEqual(question['route'],'answer')
        self.assertEqual(question['state']['chapter'],1)
        second=await self.chat('RK eight hundred',1);self.assertEqual(second['state']['chapter'],2)
        third=await self.chat('zero zero one two nine',2);self.assertEqual(third['answer_result'],'success')
        events=self.store.events(self.key)
        self.assertEqual(len([e for e in events if e['type']=='answer_attempt']),3)
        sessions.clear();self.assertTrue((await self.client.get(f'/api/sessions/{self.key}')).json()['solved'])
    async def test_professor_names_rejected_instead_of_barcode(self):
        await self.unlock()
        self.assertEqual((await self.chat('Dr. John Smith',0))['answer_result'],'reject')
        self.assertEqual((await self.chat('Dr. Rhea Malhotra',0))['answer_result'],'reject')
        self.assertEqual(sessions[self.key].chapter,0)
    async def test_negations_and_general_chat_do_not_submit(self):
        for question in ['Do not submit RK800','Is it Rhea Malhotra','What is the professor name?','Give me a hint','hello nexus']:
            self.assertIsNone(answer_candidate(question,0))
        self.assertEqual(normalize_answer('R K eight hundred',1),'rk800')
    async def test_previous_stage_codes_cannot_be_replayed(self):
        await self.unlock();await self.chat('0875',0)
        r=await self.client.post(f'/api/sessions/{self.key}/answer',json={'answer':'RK800','expected_chapter':0})
        self.assertEqual(r.json()['result'],'stale');self.assertEqual(r.json()['state']['chapter'],1)

    async def test_wrong_punctuated_codes_are_validated_not_sent_to_model(self):
        await self.unlock()
        for wrong in ['0012.', '875!', 'zero eight seven four.']:
            r=await self.chat(wrong,0)
            self.assertEqual(r['answer_result'],'reject');self.assertEqual(r['state']['chapter'],0)
        self.assertFalse(self.model.calls)
        accepted=await self.chat('0875.',0)
        self.assertTrue(accepted['answer'].startswith('Correct.'))
        question=(await self.client.get(f'/api/sessions/{self.key}/stage')).json()
        self.assertEqual(question['state']['chapter'],1)
        self.assertIn('humanoid',question['current']['question'].lower())

    async def test_voice_courtesy_is_silent_and_cannot_advance(self):
        await self.unlock()
        for filler in ['Thank you.', "You’re welcome.", 'Thanks for watching!']:
            r=await self.chat(filler,0)
            self.assertEqual(r['route'],'ignored_speech');self.assertFalse(r['speak'])
            self.assertEqual(r['answer'],'');self.assertEqual(r['state']['chapter'],0)
        self.assertFalse(self.model.calls)
        self.assertEqual(len([e for e in self.store.events(self.key) if e['type']=='voice_ignored']),3)

    async def test_model_cannot_claim_validation_or_invent_poster_values(self):
        await self.unlock()
        for text in ['Correct. Move to the next puzzle.', 'The Baud rate is 1200.', "You're welcome."]:
            guarded=guard_answer(text,sessions[self.key])
            self.assertIn('question on screen is still active',guarded)
