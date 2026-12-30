"""Records every sentence of sentences.json with the open voice model Kokoro-82M (Apache 2.0):

  python voice/record.py FOLDER          FOLDER holds model.onnx, hf_beta.bin and af_bella.bin from
                                         huggingface.co/onnx-community/Kokoro-82M-v1.0-ONNX
Needs: pip install kokoro-onnx soundfile. The clips are saved in web/audio, so the app itself does not need any of this.

I compared the voices with speech recognition (Vosk, Hindi and Indian English). hf_beta was the clearest in Hindi. In English
af_bella was the only one that said the company name clearly every time.
"""
import hashlib
import json
import re
import sys
from pathlib import Path

import numpy as np
import onnxruntime
import soundfile
from kokoro_onnx.tokenizer import Tokenizer
from phonemizer.backend import EspeakBackend

ROOT = Path(__file__).resolve().parent.parent
RATE, SPEED = 24_000, 0.95
VOICE = {"hi": "hf_beta", "en": "af_bella"}

# Kokoro writes some sounds as one letter. espeak marks such pairs with ^.
SOUNDS = {"hi": {"a^ɪ": "I", "a^ʊ": "W", "d^ʒ": "ʤ", "e^ɪ": "A", "o^ʊ": "O", "t^ʃ": "ʧ", "t^s": "ʦ", "d^z": "ʣ", "ɔ^ɪ": "Y"},
          "en": {"a^ɪ": "I", "a^ʊ": "W", "d^ʒ": "ʤ", "e^ɪ": "A", "o^ʊ": "O", "t^ʃ": "ʧ", "ɔ^ɪ": "Y", "ə^l": "ᵊl", "ɚ": "əɹ", "ɜː": "ɜɹ", "ɐ": "ə", "r": "ɹ", "ː": ""}}
# Words that espeak reads wrongly. Left: as in the text. Right: a spelling that it reads well, or the sounds themselves.
SPELLING = {"यह": "ये", "वह": "वो", "फ्रिज": "फ़्रिज", "प्यूरीफायर": "प्यूरीफ़ायर", "एलिमेंट": "एलिमेन्ट", "सिंह": "सिंघ", "छह": "छे", "क़ुरैशी": "कुरैशी", "दबाएँ": "दबाएं"}
FIXES = {"hi": {"पहले": "pˈɛhleː", "रहती": "ɾˈɛhtiː", "बड़ा": "bˈʌɽaː", "हूँ": "hˈũː", "टी वी": "ʈiː ʋˈiː"}, "en": {
    "A M": "ˌA ˈɛm", "P M": "pˌi ˈɛm", "A C": "ˌA sˈi", "T V": "tˌi vˈi", "TVs": "tˌi vˈiz", "U P I": "jˌu pˌi ˈI", "Home Fix": "hˈOm fˈɪks", "rupees": "ɹupˈiz",
    "geyser": "ɡˈizəɹ", "Geyser": "ɡˈizəɹ", "geysers": "ɡˈizəɹz",
    "Farah Khan": "fˈɑɹə kˈɑn", "Deepa Nair": "dˈipə nˈIəɹ", "Kavita Rao": "kəvˈitə ɹˈW", "Lakshmi Iyer": "lˈʌkʃmi ˈIəɹ",
    "Neha Joshi": "nˈAhɑ ʤˈOʃi", "Priya Das": "pɹˈijə dˈɑs", "Joseph Mathew": "ʤˈOsəf mˈæθju"}}
# espeak glues small English words together, and doubles some letters.
UNGLUE = {"wɪððɪ": "wɪð ði", "fəɹðə": "fɔɹ ðə", "təbi": "tə bi", "dunˌɑt": "dˈu nˌɑt", "dʌznˌɑt": "dˈʌz nˌɑt", "nˌɑɾə ": "nˌɑt ə ", "ɹɹ": "ɹ"}

letters = Tokenizer()      # it also loads the espeak library, so it comes first
espeak = {"hi": EspeakBackend("hi", preserve_punctuation=True, with_stress=True, tie="^", language_switch="remove-flags"),
          "en": EspeakBackend("en-us", preserve_punctuation=True, with_stress=True, tie="^", language_switch="remove-flags")}


def whole(word: str) -> str:
    """Matches a word and not a part of a longer one. The usual word border does not work in Hindi."""
    return rf"(?<![\w\u0900-\u0963]){re.escape(word)}(?![\w\u0900-\u0963])"


def sounds(text: str, lang: str) -> str:
    """The sentence in phonetic letters."""
    for word, better in SPELLING.items():
        text = re.sub(whole(word), better, text)
    text, out = text.replace("।", "."), []
    for part in re.split("(" + "|".join(map(whole, FIXES[lang])) + ")", text):
        if part in FIXES[lang]:
            out.append(FIXES[lang][part])
        elif part.strip():
            ipa = espeak[lang].phonemize([part])[0].strip()
            for old, new in SOUNDS[lang].items():
                ipa = ipa.replace(old, new)
            out.append(ipa.replace("^", "").replace("-", ""))
    ipa = re.sub(r" ([,.!?:])", r"\1", " ".join(out))
    for glued, apart in UNGLUE.items() if lang == "en" else ():
        ipa = ipa.replace(glued, apart)
    return re.sub(r"(?<=\S)ðə(?=\s)", " ðə", ipa)


def tidy(wav: np.ndarray) -> np.ndarray:
    """Cuts the silence at both ends and gives every clip the same loudness."""
    loud = np.where(np.abs(wav) > 0.01 * np.abs(wav).max())[0]
    wav = wav[max(loud[0] - RATE // 25, 0): loud[-1] + RATE // 6]
    wav = wav * (0.09 / np.sqrt(np.mean(wav ** 2)))
    return wav / max(1.0, np.abs(wav).max() / 0.97)


class Voice:
    def __init__(self, folder: Path):
        options = onnxruntime.SessionOptions()
        options.intra_op_num_threads, options.log_severity_level = 8, 3
        self.model = onnxruntime.InferenceSession(str(folder / "model.onnx"), options, providers=["CPUExecutionProvider"])
        self.styles = {lang: np.fromfile(folder / f"{name}.bin", dtype=np.float32).reshape(-1, 1, 256) for lang, name in VOICE.items()}

    def read(self, ipa: str, lang: str) -> np.ndarray:
        ids = letters.tokenize(ipa)
        sentence = {"input_ids": np.array([[0, *ids, 0]], dtype=np.int64), "style": self.styles[lang][len(ids)],
                    "speed": np.array([SPEED], dtype=np.float32)}
        for _ in range(4):          # once in a while the model returns no sound, and the same sentence works the next time
            wav = np.asarray(self.model.run(None, sentence)[0], dtype=np.float32).reshape(-1)
            if np.isfinite(wav).all() and np.abs(wav).max() > 0.1:
                return tidy(wav)
        raise RuntimeError(f"No sound for: {ipa}")


def main(folder: Path) -> None:
    voice, audio, clips = Voice(folder), ROOT / "web" / "audio", {}
    audio.mkdir(exist_ok=True)
    for shown, said in json.loads((ROOT / "voice" / "sentences.json").read_text(encoding="utf-8")).items():
        lang = "hi" if re.search(r"[\u0900-\u097F]", said) else "en"
        ipa = sounds(said, lang)
        clips[shown] = hashlib.sha1(f"{VOICE[lang]} {SPEED} {ipa}".encode()).hexdigest()[:10] + ".mp3"      # a new sound gets a new name
        if not (audio / clips[shown]).exists():
            soundfile.write(audio / clips[shown], voice.read(ipa, lang), RATE, format="MP3")
            print(len(clips), shown[:60], flush=True)
    (audio / "clips.json").write_text(json.dumps(clips, ensure_ascii=False, indent=0) + "\n", encoding="utf-8")
    for old in audio.glob("*.mp3"):
        if old.name not in clips.values():
            old.unlink()
    print(f"Done: {len(clips)} clips, {sum(f.stat().st_size for f in audio.glob('*.mp3')) / 1e6:.1f} MB")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
