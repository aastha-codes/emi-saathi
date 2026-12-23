"""Thin wrappers around the Sarvam SDK (sarvamai). Every call fails soft: the agent falls back to rules."""
import base64
import io
import json
import re
import time
import wave
from datetime import date

from . import config as C
from .lang import LANG_NAMES
from .nlu import INTENTS


def _json_from(text: str) -> dict:
    text = (text or "").strip()
    text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.M).strip()
    m = re.search(r"\{.*\}", text, re.S)
    return json.loads(m.group(0) if m else text)


def _content(resp) -> str:
    msg = resp.choices[0].message
    return msg.content if hasattr(msg, "content") else msg["content"]


class Sarvam:
    def __init__(self, api_key: str, client=None):
        if client is None:
            from sarvamai import SarvamAI
            client = SarvamAI(api_subscription_key=api_key)
        self.client = client
        self.used = {"llm": 0, "stt": 0, "tts": 0}
        self.last_error = None
        self.key_rejected = False
        self.latency = []          # (step, seconds)

    def _why(self, e: Exception) -> str:
        """A short, readable reason for a failed call. 401/403 also marks the key as rejected."""
        code, body = getattr(e, "status_code", None), getattr(e, "body", None)
        if code in (401, 403):
            self.key_rejected = True
        err = body.get("error", body) if isinstance(body, dict) else body
        msg = (err.get("message") or err.get("code")) if isinstance(err, dict) else err
        if code:
            return f"Sarvam answered {code}: {str(msg or type(e).__name__)[:140]}"
        return f"{type(e).__name__}: {str(e)[:140]}"

    def _can(self, kind: str) -> bool:
        return self.used[kind] < C.SESSION_LIMITS[kind]

    def _chat(self, messages, max_tokens=400, model=None, temperature=0.2, **extra):
        self.used["llm"] += 1
        t0 = time.time()
        resp = self.client.chat.completions(
            model=model or C.LLM_MODEL,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            response_format={"type": "json_object"},
            **extra,
        )
        self.latency.append(("Sarvam 105B", time.time() - t0))
        self.key_rejected = False
        return _json_from(_content(resp))

    # ---------- understanding ----------
    def understand(self, text: str, stage: str, today: date, history: list[dict]) -> dict | None:
        if not self._can("llm"):
            self.last_error = "Session limit for live LLM calls reached"
            return None
        sys = (
            "You are the language-understanding module of a bank's EMI collections voice agent. You never speak "
            "to the customer. Read the customer's latest utterance (any Indian language, any script, code-mixed) "
            f"and return ONLY a JSON object. Today is {today:%A, %d %B %Y} (IST). Current call stage: {stage}.\n"
            "Fields:\n"
            f'- "intent": one of {INTENTS}\n'
            '- "language": BCP-47 code of the utterance (hi-IN for Hindi or romanised Hinglish, en-IN, te-IN, '
            "ta-IN, kn-IN, ml-IN, mr-IN, bn-IN, gu-IN, pa-IN, od-IN)\n"
            '- "requested_language": BCP-47 code if the customer asks to switch language, else null\n'
            '- "date_iso": the date the customer promises to pay, as YYYY-MM-DD resolved against today, else null\n'
            '- "date_vague": true if they promise to pay without a clear date (e.g. "when salary comes")\n'
            '- "amount": rupees they offer to pay now if less than the full due, else null\n'
            '- "birth_year": a 4-digit year if they state one, else null\n'
            '- "distress": true if they mention suicide, self-harm, wanting to die or not wanting to live, or sound '
            'hopeless ("no way out", "can\'t go on", "want to leave everything and go away"), else false\n'
            "Intent guide: affirm = confirms they are the named person or says yes; third_party = someone else "
            "answered (spouse, relative); wrong_number; identity_answer = gives birth year; verify_refusal = refuses "
            "to verify; pay_now = will pay now / asks for the link; paid = says the payment is done after a link was "
            "sent; promise = will pay on a date; partial = can pay only part now; hardship = job loss, illness, "
            "hospital, death, disaster, business shut, or any distress; dispute = says they already paid earlier; "
            "payment_issue = after a link was sent, says it has NOT gone through, failed or the link doesn't work; "
            "fear = worried about police, court, jail, people visiting or family being told; "
            "human_request = wants a human officer; ai_question = asks if this is a robot or a scam; callback_later "
            "= busy, call later; refuse = will not pay; abuse; language_request; unclear."
        )
        msgs = [{"role": "system", "content": sys}]
        convo = "\n".join(f"{'Agent' if h['role'] == 'agent' else 'Customer'}: {h['text']}" for h in history[-6:])
        msgs.append({"role": "user", "content": f"Conversation so far:\n{convo}\n\nCustomer's latest utterance: {text}"})
        try:
            out = self._chat(msgs, max_tokens=250, temperature=0.0)
        except Exception as e:      # network, auth, quota, bad JSON
            self.last_error = f"understand: {self._why(e)}"
            return None
        if out.get("intent") not in INTENTS:
            self.last_error = f"understand: unknown intent {out.get('intent')!r}"
            return None
        d = None
        if out.get("date_iso"):
            try:
                d = date.fromisoformat(str(out["date_iso"])[:10])
            except ValueError:
                d = None
        lang = out.get("language") if out.get("language") in LANG_NAMES else None
        req = out.get("requested_language") if out.get("requested_language") in LANG_NAMES else None
        amount = out.get("amount")
        try:
            amount = int(float(amount)) if amount not in (None, "", "null") else None
        except (TypeError, ValueError):
            amount = None
        by = out.get("birth_year")
        try:
            by = int(by) if by not in (None, "", "null") else None
        except (TypeError, ValueError):
            by = None
        return {"intent": out["intent"], "date": d, "date_vague": bool(out.get("date_vague")), "amount": amount,
                "birth_year": by, "requested_language": req, "language": lang, "distress": out.get("distress") is True,
                "source": "Sarvam 105B"}

    # ---------- phrasing ----------
    def phrase(self, message_en: str, lang: str, customer_said: str, approved: str | None = None) -> dict | None:
        if not self._can("llm"):
            self.last_error = "Session limit for live LLM calls reached"
            return None
        script = {
            "hi-IN": "Write Hindi in Devanagari script; keep common English banking words (EMI, UPI, SMS, link, "
                     "late charge) in Latin script, the way people speak in Hinglish.",
            "te-IN": "Write Telugu in Telugu script; keep EMI, UPI, SMS in Latin script.",
            "en-IN": "Use simple Indian English.",
        }.get(lang, f"Write {LANG_NAMES.get(lang, 'the language')} in its native script; keep EMI, UPI, SMS in Latin script.")
        sys = (
            "You are the voice of Saathi, an AI assistant calling on behalf of Union Bank of India about an overdue "
            f"EMI. APPROVED is the line Compliance signed off, in {LANG_NAMES.get(lang, 'English')}. Make at most a "
            "light touch so it sounds natural after what the customer just said: change two words at most, keep every "
            f"sentence, number and question. {script}\nHard rules: say only what MESSAGE says; add no new facts, amounts, dates, offers, "
            "questions, threats or requests; never ask for OTP, PIN or passwords; keep every amount (₹ with digits), "
            "date and phone number exactly as written, using Latin digits. Keep it short. "
            'Return ONLY JSON: {"reply": "...", "english_gloss": "<faithful English translation of reply>"}'
        )
        msgs = [{"role": "system", "content": sys},
                {"role": "user", "content": f"Customer just said: {customer_said or '(call start)'}\nMESSAGE: {message_en}\n"
                                            f"APPROVED: {approved or message_en}"}]
        try:
            out = self._chat(msgs, max_tokens=500, temperature=0.3)
        except Exception as e:
            self.last_error = f"phrase: {self._why(e)}"
            return None
        if not isinstance(out.get("reply"), str) or not out["reply"].strip():
            self.last_error = "phrase: empty reply"
            return None
        return {"reply": out["reply"].strip(), "gloss": str(out.get("english_gloss", "")).strip()}

    # ---------- after-call audit ----------
    def audit(self, transcript: list[dict]) -> dict | None:
        if not self._can("llm"):
            self.last_error = "Session limit for live LLM calls reached"
            return None
        convo = "\n".join(f"{'Agent' if h['role'] == 'agent' else 'Customer'}: {h['text']}" for h in transcript)
        sys = (
            "You are a compliance reviewer at an Indian bank. Review this collections call against RBI fair-practice "
            "rules: AI and recording disclosed; identity verified before account details; no details shared with "
            "third parties; no threats, shaming or harassment; no request for OTP/PIN/password; hardship handled "
            "with empathy and a human handoff; complaint channel offered; the customer's language respected. "
            'Return ONLY JSON: {"verdict": "pass" or "review", "issues": [short strings], "summary": "<2 sentences>"}'
        )
        try:
            return self._chat([{"role": "system", "content": sys}, {"role": "user", "content": convo}],
                              max_tokens=2000, model=C.AUDIT_MODEL, temperature=0.0, reasoning_effort="low")
        except Exception as e:
            self.last_error = f"audit: {self._why(e)}"
            return None

    # ---------- speech ----------
    def transcribe(self, audio: bytes, keyterms: list[str] | None = None) -> dict | None:
        if not self._can("stt"):
            self.last_error = "Session limit for speech-to-text reached"
            return None
        self.used["stt"] += 1
        t0 = time.time()
        kwargs = dict(file=("speech.wav", audio, "audio/wav"), model=C.STT_MODEL, mode="codemix",
                      language_code="unknown")
        try:
            try:
                r = self.client.speech_to_text.transcribe(**kwargs, **({"keyterms": keyterms} if keyterms else {}))
            except Exception:       # retry once without the optional key terms
                r = self.client.speech_to_text.transcribe(**kwargs)
        except Exception as e:
            self.last_error = f"transcribe: {self._why(e)}"
            return None
        self.latency.append(("Saaras v4", time.time() - t0))
        return {"text": (r.transcript or "").strip(), "language": r.language_code}

    def speak(self, text: str, lang: str) -> bytes | None:
        if not self._can("tts"):
            self.last_error = "Session limit for text-to-speech reached"
            return None
        self.used["tts"] += 1
        t0 = time.time()
        tts_lang = lang if lang in ("bn-IN", "en-IN", "gu-IN", "hi-IN", "kn-IN", "ml-IN", "mr-IN", "od-IN",
                                    "pa-IN", "ta-IN", "te-IN") else "en-IN"
        attempts = []
        if tts_lang in C.TTS_VOICES:
            attempts.append((C.TTS_MODEL, C.TTS_VOICES[tts_lang]))
        attempts.append((C.TTS_FALLBACK_MODEL, C.TTS_FALLBACK_SPEAKER))
        for model, speaker in attempts:
            try:
                r = self.client.text_to_speech.convert(text=text[:2500], language_code=tts_lang, speaker=speaker,
                                                       model=model, enable_preprocessing=True)
                audio = join_wavs([base64.b64decode(a) for a in r.audios])
                self.latency.append(("Bulbul", time.time() - t0))
                self.key_rejected = False
                return audio
            except Exception as e:
                self.last_error = f"speak ({model}/{speaker}): {self._why(e)}"
        return None


def join_wavs(chunks: list[bytes]) -> bytes:
    if len(chunks) == 1:
        return chunks[0]
    out = io.BytesIO()
    params, frames = None, []
    for c in chunks:
        with wave.open(io.BytesIO(c)) as w:
            params = params or w.getparams()
            frames.append(w.readframes(w.getnframes()))
    with wave.open(out, "wb") as w:
        w.setparams(params)
        for f in frames:
            w.writeframes(f)
    return out.getvalue()


def wav_seconds(audio: bytes | None) -> float:
    if not audio:
        return 0.0
    try:
        with wave.open(io.BytesIO(audio)) as w:
            return w.getnframes() / float(w.getframerate())
    except Exception:
        return 0.0
