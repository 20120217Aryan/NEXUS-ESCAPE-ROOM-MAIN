import unittest
from unittest.mock import AsyncMock, patch

import httpx

from backend.app import app, MODEL
from backend.warmup import initial_status, warm_model, warm_engine


class WarmupTests(unittest.IsolatedAsyncioTestCase):
    async def test_ollama_startup_failure_retries_and_exercises_real_prompt(self):
        response=httpx.Response(200,json={'message':{'content':'Ready'}},request=httpx.Request('POST','http://localhost/api/chat'))
        client=AsyncMock()
        client.post.side_effect=[httpx.ConnectError('starting'),response]
        status=initial_status()['model']
        with patch('backend.warmup.asyncio.sleep',new=AsyncMock()) as delay:
            await warm_model(client,'test-model','The real system prompt',status,attempts=3,delay=2)
        self.assertEqual(status['state'],'ready');self.assertEqual(status['attempt'],2)
        delay.assert_awaited_once_with(2)
        body=client.post.call_args.kwargs['json']
        self.assertEqual(body['messages'][0]['content'],'The real system prompt')
        self.assertTrue(body['messages'][1]['content'])
        self.assertEqual(body['options']['num_predict'],1);self.assertEqual(body['keep_alive'],-1)

    async def test_failed_warm_records_error_instead_of_claiming_ready(self):
        client=AsyncMock();client.post.side_effect=httpx.ConnectError('not running')
        status=initial_status()['model']
        with patch('backend.warmup.asyncio.sleep',new=AsyncMock()):
            await warm_model(client,'test','System',status,attempts=2)
        self.assertEqual(status['state'],'error');self.assertEqual(status['attempt'],2)
        self.assertIn('not running',status['error'])
        self.assertIn('finished_at',status)

    async def test_missing_stt_files_report_unavailable(self):
        service=AsyncMock();status=initial_status()['stt']
        await warm_engine(service,status,available=False)
        self.assertEqual(status['state'],'error');service.warm.assert_not_called()

    async def test_health_distinguishes_installed_and_initialized_model(self):
        response=httpx.Response(200,json={'models':[{'name':MODEL}]},request=httpx.Request('GET','http://localhost/api/tags'))
        client=AsyncMock();client.get.return_value=response
        statuses=initial_status()
        # Restore state values rather than leave the shared app marked warming
        # for the independent API tests that deliberately bypass lifespan.
        with patch.object(app.state,'client',client,create=True),patch.object(app.state,'engine_status',statuses,create=True):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://testserver') as api:
                cold=(await api.get('/api/health')).json()
                self.assertTrue(cold['model_installed']);self.assertFalse(cold['model_ready']);self.assertTrue(cold['warming'])
                for item in statuses.values():item['state']='ready'
                warm=(await api.get('/api/health')).json()
                self.assertTrue(warm['model_ready']);self.assertFalse(warm['warming']);self.assertTrue(warm['stt_initialized'])


if __name__=='__main__':unittest.main()
