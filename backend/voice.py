import hashlib
import io
import json
import os
import subprocess
import threading
import time
from pathlib import Path

import numpy as np
import soundfile as sf
from .player_answers import is_voice_filler

PROJECT = Path(__file__).resolve().parents[1]
MODEL_DIR = Path(os.environ.get('NEXUS_MODEL_DIR', PROJECT / '.runtime/models'))
RUNTIME = Path(os.environ.get('NEXUS_RUNTIME_DIR', PROJECT / '.runtime/cache'))
RUNTIME.mkdir(parents=True, exist_ok=True)


class VoiceService:
    def __init__(self):
        self.kokoro = None
        self.lock = threading.Lock()
        self.worker = None
        self.bench_file = PROJECT / 'voice-comparison.json'

    def engines(self):
        engines = [{'id': 'kokoro', 'name': 'Kokoro', 'available': any((MODEL_DIR / name).exists() for name in ['kokoro-v1.0.int8.onnx', 'kokoro-v1.0.onnx'])}]
        ws = {'id': 'whisperspeech', 'name': 'WhisperSpeech (experimental)', 'available': False}
        if self.bench_file.exists():
            result = json.loads(self.bench_file.read_text(encoding='utf-8'))
            ws.update(available=result.get('whisperspeech', {}).get('success', False),
                      benchmark=result.get('whisperspeech'))
        engines.append(ws)
        return engines

    def _load_kokoro(self):
        if self.kokoro is None:
            import onnxruntime as ort
            from kokoro_onnx import Kokoro
            options = ort.SessionOptions(); options.intra_op_num_threads = 4; options.inter_op_num_threads = 1
            model = MODEL_DIR / 'kokoro-v1.0.int8.onnx'
            if not model.exists(): model = MODEL_DIR / 'kokoro-v1.0.onnx'
            session = ort.InferenceSession(str(model), sess_options=options, providers=['CPUExecutionProvider'])
            self.kokoro = Kokoro.from_session(session, str(MODEL_DIR / 'voices-v1.0.bin'))

    def warm(self):
        # A cached WAV does not initialize ONNX or the text/phoneme pipeline.
        with self.lock:
            self._load_kokoro()
            self.kokoro.create('Ready.', voice='am_michael', speed=.98, lang='en-us', sentence_pause=0, clause_pause=0)

    def synthesize(self, text, engine='kokoro'):
        if engine not in {'kokoro', 'whisperspeech'}:
            raise ValueError('Unknown voice engine.')
        key = hashlib.sha256((engine + '|am_michael|0.98|int8-male-v3|' + text).encode()).hexdigest()
        target = RUNTIME / (key + '.wav')
        start = time.perf_counter()
        if target.exists():
            return target, time.perf_counter() - start, True
        with self.lock:
            if target.exists():
                return target, time.perf_counter() - start, True
            if engine == 'kokoro':
                # On a 16 GB laptop, release the experimental model when switching
                # back to the default engine rather than keeping both voice stacks resident.
                if self.worker is not None and self.worker.poll() is None:
                    self.worker.terminate()
                    self.worker.wait(timeout=5)
                    self.worker = None
                self._load_kokoro()
                samples, rate = self.kokoro.create(text, voice='am_michael', speed=.98, lang='en-us', sentence_pause=0, clause_pause=.12)
                samples = np.asarray(samples, dtype=np.float32)
                peak = float(np.max(np.abs(samples))) if len(samples) else 0
                if peak: samples *= .9 / peak
                fade = min(int(rate * .008), len(samples) // 2)
                if fade:
                    samples[:fade] *= np.linspace(0, 1, fade); samples[-fade:] *= np.linspace(1, 0, fade)
                # Publish only a completed file; cache hits may bypass the lock.
                temporary=target.with_suffix('.partial.wav')
                sf.write(temporary, samples, rate, subtype='PCM_16')
                temporary.replace(target)
            else:
                if not any(e['id'] == engine and e['available'] for e in self.engines()):
                    raise RuntimeError('WhisperSpeech has not passed the local generation test. Use Kokoro for now.')
                temporary=target.with_suffix('.partial.wav')
                self._whisperspeech(text, temporary)
                temporary.replace(target)
        return target, time.perf_counter() - start, False

    def _whisperspeech(self, text, target):
        interpreter = Path(os.environ.get('NEXUS_WHISPERSPEECH_PYTHON', 'python'))
        if self.worker is None or self.worker.poll() is not None:
            env = dict(os.environ, HF_HUB_OFFLINE='1', HF_HOME=str(MODEL_DIR / 'whisperspeech-cache'))
            self.worker = subprocess.Popen([str(interpreter), '-u', str(PROJECT / 'backend/whisperspeech_worker.py')],
                                           stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=open(RUNTIME / 'whisperspeech.log', 'a'),
                                           text=True, encoding='utf-8', env=env,
                                           creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        self.worker.stdin.write(json.dumps({'text': text, 'path': str(target)}) + '\n'); self.worker.stdin.flush()
        # The worker has a watchdog so a failed trial cannot wait indefinitely.
        line = self.worker.stdout.readline()
        if not line: raise RuntimeError('WhisperSpeech stopped. See the local voice log or select Kokoro.')
        response = json.loads(line)
        if not response.get('ok'): raise RuntimeError(response.get('error', 'WhisperSpeech failed.'))


class TranscriptionService:
    def __init__(self):
        self.model = None
        self.lock = threading.Lock()

    @property
    def available(self):
        return (MODEL_DIR / 'faster-whisper-base.en/model.bin').exists()

    def _load(self):
        if self.model is None:
            from faster_whisper import WhisperModel
            self.model = WhisperModel(str(MODEL_DIR / 'faster-whisper-base.en'), device='cpu', compute_type='int8', cpu_threads=4, local_files_only=True)

    def warm(self):
        if self.available:
            with self.lock:self._load()

    def transcribe(self, data):
        if not self.available: raise RuntimeError('Local speech-recognition files are missing.')
        with self.lock:
            self._load()
            # Decode through the installed PyAV API directly. Newer PyAV versions removed
            # metadata_errors, which the upstream faster-whisper file helper still passes.
            import av
            samples, count = [], 0
            with av.open(io.BytesIO(data)) as container:
                resampler = av.AudioResampler(format='s16', layout='mono', rate=16000)
                for frame in container.decode(audio=0):
                    for converted in resampler.resample(frame):
                        part = converted.to_ndarray().reshape(-1)
                        count += len(part)
                        if count > 16000 * 25:
                            raise ValueError('Keep each question under twenty seconds.')
                        samples.append(part)
                for converted in resampler.resample(None): samples.append(converted.to_ndarray().reshape(-1))
            if not samples: return ''
            waveform = np.concatenate(samples).astype(np.float32) / 32768.0
            # Proper names and letter-number designations need a vocabulary hint;
            # these are decoder spellings, not game-answer validation rules.
            vocabulary = 'English conversation. Short answers may contain letters and individual digits. Preserve leading zeroes.'
            segments, _ = self.model.transcribe(waveform, language='en', beam_size=3, vad_filter=True,
                                                initial_prompt=vocabulary,
                                                condition_on_previous_text=False, no_speech_threshold=.65)
            text = ' '.join(s.text.strip() for s in segments
                            if not (s.no_speech_prob > .6 and s.avg_logprob < -.7)).strip()
            return '' if is_voice_filler(text) else text
