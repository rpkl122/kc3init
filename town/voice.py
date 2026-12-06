import importlib.metadata
import os
import urllib.request
from pathlib import Path

import numpy as np
import onnx
import onnxruntime as ort
import soundfile as sf
from filelock import FileLock
from kokoro_onnx import Kokoro

from .common import CACHE, RATE, ROOT, digest, key, read, save

LOCK = ROOT / "assets/voice.lock.json"
MODELS = CACHE / "models"
DURATION = "/encoder/Gather_output_0"


def models(download=False, lock=LOCK):
    config = read(lock)
    MODELS.mkdir(parents=True, exist_ok=True)
    with FileLock(str(MODELS / "setup.lock")):
        for name, expected in config["files"].items():
            dest = MODELS / name
            if dest.exists() and digest(dest) == expected:
                continue
            if not download:
                raise ValueError(
                    f"Missing or altered {name}. Run python -m town setup-models"
                )
            tmp = dest.with_suffix(".download")
            urllib.request.urlretrieve(config["release"] + name, tmp)
            if digest(tmp) != expected:
                raise ValueError(f"Downloaded {name} failed its pinned checksum")
            os.replace(tmp, dest)
        derived = MODELS / "duration-v1.onnx"
        stamp = MODELS / "duration-v1.json"
        source_sha = config["files"]["kokoro-v1.0.onnx"]
        if not (
            derived.exists()
            and stamp.exists()
            and read(stamp) == [source_sha, digest(derived)]
        ):
            graph = onnx.load(MODELS / "kokoro-v1.0.onnx")
            graph.graph.output.append(
                onnx.helper.make_tensor_value_info(
                    DURATION, onnx.TensorProto.INT64, [None]
                )
            )
            onnx.save(graph, str(derived) + ".tmp")
            os.replace(str(derived) + ".tmp", derived)
            save(stamp, [source_sha, digest(derived)])
    return config, derived


class Narrator:
    def __init__(self, lock=LOCK):
        self.config, model = models(lock=lock)
        if self.config["engine"] != "kokoro-onnx==" + importlib.metadata.version(
            "kokoro-onnx"
        ):
            raise ValueError("Narrator engine differs from voice.lock.json")
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 3
        opts.inter_op_num_threads = 1
        sess = ort.InferenceSession(
            str(model), opts, providers=["CPUExecutionProvider"]
        )
        self.engine = Kokoro.from_session(sess, str(MODELS / "voices-v1.0.bin"))

    def take(self, text, voice=None):
        config = self.config
        voice = voice or config["voice"]
        dest = CACHE / "takes" / key(text, voice, config, digest(Path(__file__)))
        dest.mkdir(parents=True, exist_ok=True)
        audio, timing = dest / "voice.wav", dest / "words.json"
        with FileLock(str(dest / "take.lock")):
            if (
                audio.exists()
                and timing.exists()
                and sf.info(audio).frames == read(timing)["samples"]
            ):
                return audio, read(timing)["words"]
            words = text.split()
            spoken = [config["pronunciation"].get(w, w) for w in words]
            tok = self.engine.tokenizer
            phones = tok.phonemize(" ".join(spoken), config["lang"]).split()
            if len(phones) != len(words) or any(w != s for w, s in zip(words, spoken)):
                phones = [tok.phonemize(w, config["lang"]) for w in spoken]
            ids, spans = [0], []
            for word, phone in zip(words, phones):
                if spans:
                    ids.extend(tok.tokenize(" "))
                start = len(ids)
                ids.extend(tok.tokenize(phone))
                if start == len(ids):
                    raise ValueError(f"No phonemes for {word!r} in {text!r}")
                spans.append((word, start, len(ids)))
            if not spans or len(ids) > 509:
                raise ValueError(f"Split the narration into shorter lines: {text!r}")
            style = self.engine.get_voice_style(voice)[len(ids) - 1]
            wave, lengths = self.engine.sess.run(
                ["audio", DURATION],
                {
                    "tokens": np.asarray([ids + [0]], dtype=np.int64),
                    "style": style,
                    "speed": np.array([config["speed"]], np.float32),
                },
            )
            wave = wave.reshape(-1)
            lengths = lengths.reshape(-1)
            if len(lengths) != len(ids) + 1 or min(lengths) < 1:
                raise ValueError("Unexpected model timing output")
            edges = np.rint(
                np.r_[0, lengths.cumsum()] * len(wave) / lengths.sum()
            ).astype(int)
            start = max(0, edges[1] - RATE // 20)
            end = min(len(wave), edges[-2] + RATE // 10)
            marks = [
                {
                    "word": w,
                    "start": int(edges[i] - start),
                    "end": int(edges[j] - start),
                }
                for w, i, j in spans
            ]
            sf.write(dest / "tmp.wav", wave[start:end], RATE)
            os.replace(dest / "tmp.wav", audio)
            save(timing, {"samples": int(end - start), "words": marks})
        return audio, marks
