"""Non-blocking engine initialization, including a concurrently starting Ollama."""
import asyncio
import time

import httpx


def initial_status():
    return {name:{'state':'warming','error':None,'attempt':0} for name in ['model','voice','stt']}


async def warm_model(client, model, system, status, attempts=8, delay=2):
    for attempt in range(1, attempts+1):
        status.update(state='warming',attempt=attempt,error=None)
        try:
            # An empty prompt only loads weights. This exercises prompt evaluation,
            # GPU kernels and the real system prefix before the first player asks.
            response=await client.post('/api/chat',json={
                'model':model,'messages':[{'role':'system','content':system},
                                           {'role':'user','content':'Say ready.'}],
                'stream':False,'keep_alive':-1,
                'options':{'num_ctx':4096,'num_predict':1,'temperature':0}})
            response.raise_for_status()
            if response.json().get('error'): raise ValueError(str(response.json()['error']))
            status.update(state='ready',error=None,finished_at=time.time())
            return
        except (httpx.HTTPError,ValueError) as exc:
            status['error']=str(exc)[:220] or type(exc).__name__
            if attempt==attempts:
                status.update(state='error',finished_at=time.time())
                return
            await asyncio.sleep(delay)


async def warm_engine(service, status, available=True):
    if not available:
        status.update(state='error',error='Local model files are missing.',finished_at=time.time())
        return
    try:
        await asyncio.to_thread(service.warm)
        status.update(state='ready',error=None,attempt=1,finished_at=time.time())
    except Exception as exc:
        status.update(state='error',error=str(exc)[:220] or type(exc).__name__,attempt=1,finished_at=time.time())


async def warm_all(client, model, system, voice, transcription, statuses):
    await asyncio.gather(warm_model(client,model,system,statuses['model']),
                         warm_engine(voice,statuses['voice']),
                         warm_engine(transcription,statuses['stt'],transcription.available))
