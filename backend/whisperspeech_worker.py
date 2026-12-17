"""Isolated CPU worker for the optional WhisperSpeech engine; one JSON line per request."""
import contextlib
import json
import os
import sys
import threading
import time
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
CACHE = Path(os.environ.get('NEXUS_MODEL_DIR', PROJECT / '.runtime/models')) / 'whisperspeech-cache'
os.environ.setdefault('HF_HOME', str(CACHE))
os.environ.setdefault('TORCH_HOME', str(CACHE / 'torch'))
os.environ.setdefault('HF_HUB_DISABLE_SYMLINKS_WARNING', '1')
pipeline = None


def synthesize(text, path):
    global pipeline
    import torch
    import numpy as np
    import soundfile as sf
    torch.set_num_threads(4)
    load_start = time.perf_counter()
    if pipeline is None:
        from whisperspeech.pipeline import Pipeline
        pipeline = Pipeline(t2s_ref='collabora/whisperspeech:t2s-tiny-en+pl.model',
                            s2a_ref='collabora/whisperspeech:s2a-q4-tiny-en+pl.model',
                            device='cpu', optimize=False)
        if not hasattr(pipeline, 't2s') or not hasattr(pipeline, 's2a'):
            pipeline = None
            raise RuntimeError('WhisperSpeech did not load both voice models; see its local log.')
        # The generation path expects dtype and KV caches established by optimize.
        # Float32 and no torch.compile keep this CPU trial portable on Windows.
        pipeline.t2s.optimize(dtype=torch.float32, torch_compile=False)
        pipeline.s2a.optimize(dtype=torch.float32, torch_compile=False)
    load_seconds = time.perf_counter() - load_start
    start = time.perf_counter()
    with torch.inference_mode():
        samples = pipeline.generate(text, lang='en').detach().cpu().numpy().reshape(-1).astype(np.float32)
    seconds = time.perf_counter() - start
    if len(samples) == 0 or not np.isfinite(samples).all(): raise RuntimeError('Voice model returned invalid audio.')
    peak = float(np.max(np.abs(samples)))
    if peak: samples *= .9 / peak
    sf.write(path, samples, 24000, subtype='PCM_16')
    return dict(ok=True, load_seconds=round(load_seconds, 2), generation_seconds=round(seconds, 2), audio_seconds=round(len(samples)/24000, 2))


if __name__ == '__main__':
    for line in sys.stdin:
        watchdog = threading.Timer(150, lambda: os._exit(2)); watchdog.daemon = True; watchdog.start()
        try:
            request = json.loads(line)
            with contextlib.redirect_stdout(sys.stderr):
                result = synthesize(request['text'], request['path'])
        except Exception as exc:
            import traceback
            traceback.print_exc(file=sys.stderr)
            result = dict(ok=False, error=str(exc)[:240])
        finally:
            watchdog.cancel()
        print(json.dumps(result), flush=True)
