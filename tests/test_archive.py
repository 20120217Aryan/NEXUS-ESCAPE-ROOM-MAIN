import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
from backend.app import app, sessions
from backend.storage import Archive
from tests.test_experiment import FakeOllama


class ArchiveApiTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.store=Archive(Path(self.temp.name)/'teams.sqlite3')
        self.patch=patch('backend.app.archive',self.store);self.patch.start()
        assignment=patch('backend.app.choose_assignment',return_value=('rhea-malhotra','specialization'));assignment.start();self.addCleanup(assignment.stop)
        sessions.clear();app.state.client=FakeOllama()
        self.client=httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://testserver')

    async def asyncTearDown(self):
        await self.client.aclose();self.patch.stop();self.temp.cleanup()

    async def team(self,name='Team Rowan'):
        return (await self.client.post('/api/sessions',json={'team_name':name,'player_count':4})).json()['id']

    async def unlock(self,key):
        return await self.client.post(f'/api/sessions/{key}/unlock',json={'password_one':'23:49','password_two':'409','card_code':'REWIND'})

    async def test_password_gate_cannot_be_bypassed_and_survives_restart(self):
        key=await self.team()
        self.assertEqual((await self.client.post(f'/api/sessions/{key}/start')).status_code,403)
        rejected=await self.client.post(f'/api/sessions/{key}/unlock',json={'password_one':'wrong','password_two':'409'})
        self.assertEqual(rejected.json()['result'],'reject')
        self.assertIsNone(rejected.json()['state']['deadline_ms'])
        locked=(await self.client.post('/api/chat',json={'session_id':key,'message':'Open the current clue'})).json()
        self.assertEqual(locked['route'],'locked');self.assertEqual(locked['actions'],[])
        active=(await self.unlock(key)).json()['state'];deadline=active['deadline_ms']
        self.assertFalse(active['locked'])
        await self.client.post(f'/api/sessions/{key}/inspect',json={'record':0})
        await self.client.post(f'/api/sessions/{key}/notes',json={'notes':'Monitor event matters'})
        sessions.clear()
        reloaded=(await self.client.get(f'/api/sessions/{key}')).json()
        self.assertEqual(reloaded['team_name'],'Team Rowan');self.assertEqual(reloaded['player_count'],4)
        self.assertEqual(reloaded['deadline_ms'],deadline);self.assertEqual(reloaded['inspected'],[0])
        self.assertEqual(reloaded['notes'],'Monitor event matters')
        second=await self.team('Team Birch')
        self.assertNotEqual(key,second)
        rows=(await self.client.get('/api/sessions')).json()['sessions']
        self.assertEqual(len(rows),2)
        self.assertEqual(rows[0]['team_name'],'Team Birch')

    async def test_all_routes_archive_full_conversation_beyond_model_context(self):
        key=await self.team();await self.unlock(key)
        for message in ['What can you do?','Open the current clue','Give me a hint.']+['Explain a rainbow.']*8:
            await self.client.post('/api/chat',json={'session_id':key,'message':message,'source':'voice'})
        events=(await self.client.get(f'/api/sessions/{key}/events')).json()['events']
        users=[e for e in events if e['type']=='player_message']
        replies=[e for e in events if e['type']=='nexus_reply']
        self.assertEqual(len(users),11);self.assertEqual(len(replies),11)
        self.assertTrue(all(e['data']['source']=='voice' for e in users))
        self.assertEqual({e['data']['route'] for e in replies},{'guide','hint','model'})
        self.assertEqual(len(sessions[key].history),12)
        sessions.clear()
        export=await self.client.get(f'/api/sessions/{key}/export')
        self.assertIn('attachment',export.headers['content-disposition'])
        self.assertEqual(export.json()['events'],events)
        self.assertTrue(all(e['at'].endswith('+00:00') for e in events))

    async def test_three_stages_then_success_is_saved(self):
        key=await self.team()
        no_card=(await self.client.post(f'/api/sessions/{key}/unlock',json={'password_one':'23:49','password_two':'409'})).json()
        self.assertEqual(no_card['result'],'reject')
        await self.unlock(key)
        for code in ['00129','875']:
            self.assertEqual((await self.client.post(f'/api/sessions/{key}/answer',json={'answer':code})).json()['result'],'reject')
        for index,code in enumerate(['0875','RK800','00129']):
            result=(await self.client.post(f'/api/sessions/{key}/answer',json={'answer':code})).json()
            self.assertEqual(result['state']['chapter'],index+1)
            sessions.clear()
        self.assertEqual(result['result'],'success')
        self.assertEqual((await self.client.get(f'/api/sessions/{key}')).json()['outcome'],'success')

    async def test_timeout_and_operator_ending_persist_without_deleting_data(self):
        key=await self.team();await self.unlock(key)
        s=sessions[key];s.deadline=time.time()-1;self.store.record(s)
        sessions.clear()
        self.assertEqual((await self.client.get(f'/api/sessions/{key}')).json()['outcome'],'timeout')
        twice=(await self.client.get(f'/api/sessions/{key}/events')).json()['events']
        self.assertEqual(sum(e['type']=='timeout' for e in twice),1)
        second=await self.team('Next team');await self.unlock(second)
        ended=(await self.client.post(f'/api/sessions/{second}/end',json={'reason':'Demo finished'})).json()
        self.assertEqual(ended['outcome'],'ended')
        sessions.clear()
        self.assertEqual((await self.client.get(f'/api/sessions/{second}')).json()['outcome'],'ended')
        self.assertEqual(len((await self.client.get('/api/sessions')).json()['sessions']),2)

    async def test_operator_config_is_local_validated_and_applies_to_new_sessions(self):
        config=(await self.client.get('/api/operator/config')).json()
        config.update(password_one='OWL',password_two='742',card_code='RESTORE',duration_seconds=120)
        saved=await self.client.put('/api/operator/config',json=config)
        self.assertEqual(saved.status_code,200)
        self.assertEqual(Archive(self.store.path).config()['password_one'],'OWL')
        public=(await self.client.get('/api/game/config')).json()
        self.assertNotIn('password_one',public)
        key=await self.team()
        state=(await self.client.post(f'/api/sessions/{key}/unlock',json={'password_one':'owl','password_two':'742','card_code':'RESTORE'})).json()['state']
        self.assertEqual(state['duration'],120)
        self.assertEqual((await self.client.get('/api/operator/config',headers={'Origin':'https://evil.example'})).status_code,403)
        config['password_one']='   '
        self.assertEqual((await self.client.put('/api/operator/config',json=config)).status_code,422)

    async def test_ui_events_and_model_errors_are_archived(self):
        key=await self.team();await self.unlock(key)
        await self.client.post(f'/api/sessions/{key}/events',json={'type':'file_opened','data':{'record':1}})
        async def unavailable(*args,**kwargs): raise httpx.ConnectError('offline')
        app.state.client.post=unavailable
        failed=await self.client.post('/api/chat',json={'session_id':key,'message':'Explain a rainbow.'})
        self.assertEqual(failed.status_code,503)
        types=[e['type'] for e in self.store.events(key)]
        self.assertIn('technical_error',types);self.assertIn('client.file_opened',types)

    async def test_older_queued_notebook_save_cannot_overwrite_newer_text(self):
        key=await self.team()
        newest=(await self.client.post(f'/api/sessions/{key}/notes',json={'notes':'Newest working theory','version':2})).json()
        self.assertEqual(newest['notes_version'],2)
        stale=(await self.client.post(f'/api/sessions/{key}/notes',json={'notes':'Outdated text','version':1})).json()
        self.assertEqual(stale['notes'],'Newest working theory');self.assertEqual(stale['notes_version'],2)
        events=[event for event in self.store.events(key) if event['type']=='notes_saved']
        self.assertTrue(events[0]['data']['accepted']);self.assertFalse(events[1]['data']['accepted'])
        sessions.clear()
        restored=(await self.client.get(f'/api/sessions/{key}')).json()
        self.assertEqual(restored['notes'],'Newest working theory');self.assertEqual(restored['notes_version'],2)


if __name__=='__main__':unittest.main()
