"""Run the app's Sarvam wrapper against the real sarvamai SDK, with the network replaced by a fake server.
Checks that every request the app makes is well-formed for the SDK and that every response is parsed."""
import base64, io, json, sys, wave
from datetime import date
import httpx
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.dirname(__import__("os").path.abspath(__file__))))
from sarvamai import SarvamAI
from saathi.sarvam import Sarvam

seen = []
def wav_bytes(sec=0.5):
    b = io.BytesIO(); w = wave.open(b, "wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000)
    w.writeframes(b"\x00\x00" * int(16000 * sec)); w.close(); return b.getvalue()

def handler(req: httpx.Request):
    path = req.url.path
    body = req.content
    try:
        j = json.loads(body)
    except Exception:
        j = None
    seen.append((req.method, path, j if j is not None else body[:300]))
    if path.endswith("/chat/completions"):
        msgs = j["messages"]
        sysmsg = msgs[0]["content"]
        if "language-understanding" in sysmsg:
            content = json.dumps({"intent": "promise", "language": "hi-IN", "date_iso": "2026-12-26", "amount": None,
                                  "birth_year": None, "requested_language": None, "distress": False})
        elif "auditor" in sysmsg.lower() or "audit" in sysmsg.lower():
            content = json.dumps({"summary": "Polite call; promise read back.", "issues": [], "score": 9})
        else:
            content = json.dumps({"reply": "धन्यवाद Rahul जी।", "english_gloss": "Thank you Rahul."})
        return httpx.Response(200, json={"id": "c1", "object": "chat.completion", "created": 1, "model": j["model"],
            "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": content}}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 10, "total_tokens": 20}})
    if path.endswith("/speech-to-text"):
        return httpx.Response(200, json={"request_id": "r1", "transcript": "haan main Rahul bol raha hoon",
                                         "language_code": "hi-IN"})
    if path.endswith("/text-to-speech"):
        return httpx.Response(200, json={"request_id": "r2", "audios": [base64.b64encode(wav_bytes()).decode()]})
    return httpx.Response(404, json={"error": path})

sdk = SarvamAI(api_subscription_key="test-key", httpx_client=httpx.Client(transport=httpx.MockTransport(handler)))
s = Sarvam("test-key", client=sdk)
print("understand:", s.understand("28 ko de dunga", "resolve", date(2026, 12, 22), [{"role": "agent", "text": "kab?"}]), s.last_error)
print("phrase:", s.phrase("Thank you, Rahul.", "hi-IN", "haan", approved="धन्यवाद Rahul जी।"), s.last_error)
import inspect
print("transcribe sig:", inspect.signature(s.transcribe))
print("speak sig:", inspect.signature(s.speak))
print("audit sig:", inspect.signature(s.audit))
print("transcribe:", s.transcribe(wav_bytes(1.0), keyterms=["Union Bank", "EMI"]), s.last_error)
out = s.speak("नमस्ते Rahul जी", "hi-IN"); print("speak bytes:", None if out is None else len(out), s.last_error)
out = s.speak("Hello Neha", "en-IN"); print("speak en bytes:", None if out is None else len(out), s.last_error)
out = s.speak("నమస్తే", "te-IN"); print("speak te bytes:", None if out is None else len(out), s.last_error)
print("audit:", s.audit([{"role": "agent", "text": "Hello", "lang": "en-IN"}, {"role": "user", "text": "hi", "lang": "en-IN"}]), s.last_error)
print()
for m, p, b in seen:
    if isinstance(b, dict):
        keep = {k: (v if k != "messages" else f"[{len(v)} msgs]") for k, v in b.items()}
        print(m, p, keep)
    else:
        print(m, p, "multipart/form:", b[:200])
