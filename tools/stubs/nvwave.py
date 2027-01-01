# Minimal stand-ins for the NVDA modules the driver imports, so the real
# synthDrivers/macintalkvoices.py can be imported and driven outside NVDA.
import time
import threading

CHUNKS = []          # every buffer handed to the "sound card"
CHUNK_LOCK = threading.Lock()


class AudioPurpose:
    SPEECH = 0


class WavePlayer(object):
    def __init__(self, *args, **kwargs):
        self.kwargs = kwargs
        self.channels = kwargs.get("channels", args[0] if args else 1)
        self.samplesPerSec = kwargs.get("samplesPerSec", args[1] if len(args) > 1 else 0)
        self.bitsPerSample = kwargs.get("bitsPerSample", args[2] if len(args) > 2 else 0)
        self.fed = 0
        self.stopped = 0

    def feed(self, data):
        with CHUNK_LOCK:
            CHUNKS.append(bytes(data))
        self.fed += len(data)

    def stop(self):
        self.stopped += 1

    def pause(self, switch):
        pass

    def close(self):
        pass


def take():
    with CHUNK_LOCK:
        out = b"".join(CHUNKS)
        del CHUNKS[:]
    return out
