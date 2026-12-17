import unittest,time,httpx
from backend.game import Session
from backend.commands import interpret
from backend.hints import hint_for
from backend.retrieval import retrieve,guard_answer

class FakeOllama:
    def __init__(self):self.calls=[]
    async def post(self,url,json):
        self.calls.append(json)
        return httpx.Response(200,json={'message':{'content':'Use the physical clue for this chapter.'}},request=httpx.Request('POST','http://localhost'+url))

class ExperimentTests(unittest.TestCase):
    def active(self):
        s=Session(room_version='experiment-v3');s.start();return s
    def test_order_and_leading_zeroes(self):
        s=self.active()
        for wrong in ['00129','RK800','875','Dr. Rhea Malhotra','ISOLATE NXS-01']:self.assertEqual(s.answer(wrong)[0],'reject')
        deadline=s.deadline
        self.assertEqual(s.answer('0875')[0],'advance');self.assertEqual(s.chapter,1)
        self.assertEqual(s.answer('rk800')[0],'advance');self.assertEqual(s.chapter,2)
        self.assertEqual(s.answer('129')[0],'reject')
        self.assertEqual(s.answer('00129')[0],'success');self.assertEqual(s.deadline,deadline)
    def test_hints_reset_per_chapter(self):
        s=self.active();hint_for(s);hint_for(s)
        self.assertEqual(s.chapter_hint_level,2)
        s.answer('0875');self.assertEqual(s.chapter_hint_level,0);self.assertEqual(s.hint_level,2)
        self.assertIn('poster',hint_for(s)['answer'])
    def test_future_inspection_and_retrieval_locked(self):
        s=self.active()
        with self.assertRaises(ValueError):s.inspect(1)
        self.assertNotIn('kernel',[d['id'] for d in retrieve('python baud rate',s)])
        s.answer('0875');s.answer('RK800')
        self.assertIn('kernel',[d['id'] for d in retrieve('python baud rate',s)])
    def test_output_protection(self):
        s=self.active()
        for text in ['0875','Rhea Malhotra','RK800','00129']:self.assertNotEqual(guard_answer(text,s),text)
    def test_voice_digits_preserve_zeroes(self):
        s=self.active()
        self.assertEqual(interpret('enter zero eight seven five',s)['actions'][0]['value'],'0875')
        self.assertEqual(interpret('submit my answer',s,'00129')['actions'][0]['value'],'00129')
    def test_pseudocode_sorts_digits_and_preserves_zeroes(self):
        signal='19200';key=''.join(sorted(signal))
        self.assertEqual(key,'00129')
    def test_timeout_and_ending(self):
        s=self.active();s.deadline=time.time()-1
        self.assertEqual(s.answer('0875')[0],'expired');self.assertEqual(s.chapter,0)
