"""Bounded background target synthesis and cached real MP3 spectrum envelopes."""
from pathlib import Path
import multiprocessing as mp
import queue
import subprocess
import hashlib
import numpy as np

class AudioFeatures:
    def __init__(self, path):
        self.data = np.zeros((1, 3), dtype=np.float32)
        self.rate = 100
        if path is None:
            return
        path = Path(path)
        signature = hashlib.sha256(path.read_bytes()).hexdigest()[:16]
        cache = path.parent / f'.audio_features_{signature}.npz'
        if cache.exists():
            with np.load(cache) as f:
                self.data = f['features']
            return
        import imageio_ffmpeg
        result = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), '-v', 'error',
            '-i', str(path), '-f', 'f32le', '-ac', '1', '-ar', '16000', '-'],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True,
            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        audio = np.frombuffer(result.stdout, dtype='<f4')
        hop, size = 160, 1024
        padded = np.pad(audio, (size//2, size))
        windows = np.lib.stride_tricks.sliding_window_view(padded, size)[::hop]
        output = np.empty((len(windows), 3), dtype=np.float32)
        previous = np.zeros(size//2+1)
        band = np.fft.rfftfreq(size, 1/16000) < 180
        for begin in range(0, len(windows), 256):
            block = windows[begin:begin+256]
            spec = np.abs(np.fft.rfft(block*np.hanning(size), axis=1))
            rms = np.sqrt(np.mean(block*block, axis=1))
            bass = np.sqrt(np.mean(spec[:, band]**2, axis=1))
            flux = np.maximum(spec-np.vstack([previous, spec[:-1]]), 0).mean(axis=1)
            output[begin:begin+len(block)] = np.column_stack([rms, bass, flux])
            previous = spec[-1]
        output /= np.maximum(np.percentile(output, 98, axis=0), 1e-6)
        self.data = np.clip(output, 0, 1.5)
        np.savez_compressed(cache, features=self.data)
    def at(self, t):
        index = np.clip(t*self.rate, 0, len(self.data)-1)
        lo = int(index); hi = min(lo+1, len(self.data)-1)
        return self.data[lo]*(1-index+lo)+self.data[hi]*(index-lo)


def _worker(requests, results, count):
    from world_execute_me_gpu import Targets
    source = Targets(count)
    while True:
        item = requests.get()
        if item is None:
            return
        generation, t = item
        try:
            target, idx = source.frame(t)
            results.put((generation, t, target, idx, None))
        except Exception as exc:
            results.put((generation, t, None, 0, repr(exc)))

class TargetWorker:
    def __init__(self, count):
        context = mp.get_context('spawn')
        self.requests = context.Queue(maxsize=1)
        self.results = context.Queue(maxsize=1)
        self.process = context.Process(target=_worker, args=(self.requests,self.results,count), daemon=True)
        self.process.start()
        self.busy = False
        self.generation = 0
    def submit(self,t):
        if not self.busy:
            self.requests.put_nowait((self.generation,t));self.busy=True
    def poll(self):
        try: result=self.results.get_nowait()
        except queue.Empty:
            if not self.process.is_alive(): raise RuntimeError('Target synthesis process exited')
            return None
        self.busy=False
        generation,t,target,idx,error=result
        if error:raise RuntimeError(error)
        return (t,target,idx) if generation==self.generation else None
    def invalidate(self):
        self.generation+=1
    def close(self):
        self.process.terminate();self.process.join(timeout=3)
        self.requests.close();self.results.close()
