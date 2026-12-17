import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
from backend.app import app, sessions
from backend.game import Session
from backend.props import SCIENTISTS, PROPS, CURRENT_VERSION, merge_sort_output
from backend.retrieval import retrieve, guard_answer
from backend.storage import Archive


class PhysicalPropTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.store=Archive(Path(self.temp.name)/'props.sqlite3')
        self.patcher=patch('backend.app.archive',self.store);self.patcher.start()
        sessions.clear()
        self.client=httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://testserver')

    async def asyncTearDown(self):
        await self.client.aclose();self.patcher.stop();self.temp.cleanup()

    async def team(self,person,style):
        with patch('backend.app.choose_assignment',return_value=(person['id'],style)) as chooser:
            state=(await self.client.post('/api/sessions',json={'team_name':person['name']})).json()
            chooser.assert_called_once()
        self.assertEqual(state['room_version'],CURRENT_VERSION)
        self.assertNotIn('scientist_id',state)
        key=state['id']
        await self.client.post(f'/api/sessions/{key}/unlock',json={'password_one':'23:49','password_two':'409','card_code':'REWIND'})
        return key

    async def chat(self,key,text,chapter):
        return (await self.client.post('/api/chat',json={'session_id':key,'message':text,'source':'voice','expected_chapter':chapter})).json()

    async def test_all_ten_cards_and_both_clue_styles_persist_and_validate_independently(self):
        self.assertEqual(len(SCIENTISTS),10)
        self.assertEqual(len({p['barcode_digits'] for p in SCIENTISTS.values()}),10)
        for person in SCIENTISTS.values():
            for style in ['name','specialization']:
                with self.subTest(scientist=person['id'],style=style):
                    key=await self.team(person,style)
                    initial=(await self.client.get(f'/api/sessions/{key}/stage')).json()
                    target=person['name'] if style=='name' else person['specialization']
                    self.assertIn(target,initial['current']['prompt'])
                    self.assertIn(target,initial['current']['question'])
                    self.assertNotIn(person['barcode_digits'],str(initial))
                    self.assertNotIn('RK800',str(initial));self.assertNotIn('MergeSort',str(initial))
                    self.assertNotIn('pseudocode',initial['current'])
                    for message in ['repeat the question','What is my objective?','Give me a hint']:
                        reply=await self.chat(key,message,0)
                        self.assertIn(target,reply['answer']);self.assertEqual(reply['state']['chapter'],0)
                    other=next(p for p in SCIENTISTS.values() if p['id']!=person['id'])
                    rejected=await self.chat(key,other['printed_code'],0)
                    self.assertEqual(rejected['answer_result'],'reject')
                    self.assertEqual(rejected['state']['chapter'],0)
                    sessions.clear()
                    resumed=(await self.client.get(f'/api/sessions/{key}/stage')).json()
                    self.assertEqual(resumed['current'],initial['current'])
                    self.assertEqual(sessions[key].scientist_id,person['id'])
                    accepted=await self.chat(key,person['printed_code'],0)
                    self.assertEqual(accepted['answer_result'],'advance')
                    stage=(await self.client.get(f'/api/sessions/{key}/stage')).json()
                    self.assertIn('same for every scientist',stage['current']['prompt'])
                    self.assertNotIn('RK800',str(stage['current']))
                    self.assertNotIn('pseudocode',stage['current'])
                    self.assertEqual((await self.chat(key,'RK',1))['answer_result'],'reject')
                    self.assertEqual((await self.chat(key,'R K eight hundred',1))['state']['chapter'],2)
                    final=(await self.client.get(f'/api/sessions/{key}/stage')).json()
                    self.assertIn('FUNCTION MergeSort(A):',final['current']['pseudocode'])
                    self.assertIn('OUTPUT JOIN(A)',final['current']['pseudocode'])
                    self.assertNotIn('19200',str(final['current']))
                    self.assertEqual((await self.chat(key,'129',2))['answer_result'],'reject')
                    self.assertTrue((await self.chat(key,'zero zero one two nine',2))['state']['solved'])
                    event=next(e for e in self.store.events(key) if e['type']=='scientist_assigned')
                    self.assertEqual(event['data']['scientist']['printed_code'],person['printed_code'])

    async def test_spoken_digits_full_lab_code_and_roster_reference(self):
        key=await self.team(SCIENTISTS['ishaan-verma'],'specialization')
        rejected=await self.chat(key,'zero nine zero one.',0)
        self.assertEqual(rejected['answer_result'],'reject')
        for transcript in ['0-9-0-1','0, 9, 0, 1','0.9.0.1']:
            self.assertEqual((await self.chat(key,transcript,0))['answer_result'],'reject')
        accepted=await self.chat(key,'lab zero nine zero two.',0)
        self.assertEqual(accepted['answer_result'],'advance')
        props=(await self.client.get('/api/operator/props')).json()
        self.assertEqual(len(props['scientists']),10)
        self.assertEqual(props['android']['designation'],'RK800')
        self.assertEqual(props['system_failure']['baud_rate'],'19200')
        self.assertEqual(merge_sort_output('19200'),props['shutdown_answer'])

    async def test_archived_v3_records_are_preserved_without_reassigning(self):
        old=Session(room_version='experiment-v3');old.start();self.store.record(old)
        reply=(await self.client.post(f'/api/sessions/{old.id}/answer',json={'answer':'0875'})).json()
        self.assertEqual(reply['result'],'archived')
        self.assertEqual(self.store.load(old.id).chapter,0)
        self.assertEqual((await self.client.get(f'/api/sessions/{old.id}/stage')).status_code,409)

    async def test_rag_uses_target_without_leaking_solutions(self):
        key=await self.team(SCIENTISTS['tara-iyer'],'specialization')
        session=sessions[key]
        context=json.dumps(retrieve('Who is the target scientist and what does the barcode mean?',session))
        self.assertIn('Tara Iyer',context)
        for secret in [p['barcode_digits'] for p in SCIENTISTS.values()]+['19200','00129','RK800']:
            self.assertNotIn(secret,context)
        text='Find Dr. Tara Iyer, the Microbiologist, and search for their hidden ID card.'
        self.assertEqual(guard_answer(text,session),text)


class MergeSortTests(unittest.TestCase):
    def test_supplied_pseudocode_keeps_every_digit(self):
        for number,expected in [('19200','00129'),('53010','00135'),('00000','00000'),('98765','56789'),('7','7')]:
            self.assertEqual(merge_sort_output(number),expected)
