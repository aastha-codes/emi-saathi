"""EMI Saathi: a compliant early-collections voice agent for Union Bank of India, built on Sarvam.

Prototype for a take-home task. Synthetic data only; not an official Union Bank service.
Run:  streamlit run app.py   (add SARVAM_API_KEY to .streamlit/secrets.toml for live Sarvam calls)
"""
import base64
import hashlib
import html
import json
import os
import re
from datetime import datetime, time as dtime, timedelta
from zoneinfo import ZoneInfo

import altair as alt
import pandas as pd
import streamlit as st

from saathi import config as C
from saathi.agent import DISPOSITIONS, STAGE_GROUP, STAGE_LABELS, Call
from saathi.audit import score, scorecard
from saathi.data import inr, load_borrowers
from saathi.history import campaign
from saathi.lang import LANG_NAMES
from saathi.roi import BASE, emi_value
from saathi.sarvam import Sarvam
from saathi.bench import GUARD_ATTACKS, run_random, run_scenarios, sample_approved
from saathi.policy import faithful, guard
from saathi.redteam import HELD_OUT, report as red_team_report
from saathi.rogue import RogueBrain
from saathi.scenarios import AFTER_LINK, EXTRAS, apply, label, script_for

st.set_page_config(page_title="EMI Saathi · Sarvam prototype", page_icon="📞", layout="wide", initial_sidebar_state="collapsed")

IST = ZoneInfo("Asia/Kolkata")
TONE = {"good": "#1E8E3E", "care": "#8944AB", "neutral": "#0068D9", "bad": "#D7301F", "blocked": "#A85B00"}

# ---------------------------------------------------------------- styles
st.markdown("""
<style>
/* Hindi and Telugu fonts are injected separately (see embedded_fonts below). */
:root {--blue:#007AFF; --green:#28A745; --red:#E5372B; --ink:#1D1D1F; --ink2:#6E6E73; --hair:rgba(0,0,0,.08);
       --fill:rgba(118,118,128,.10); --card:rgba(255,255,255,.82);}
.stApp *:not([data-testid="stIconMaterial"]):not(.ms):not(code):not(code *):not(pre):not(pre *):not(svg):not(svg *) {
  font-family: -apple-system, BlinkMacSystemFont, "Inter Local", "Indic Local", sans-serif !important;}
.ms {font-family:"Material Symbols Rounded" !important; font-weight:400; font-style:normal; font-size:1.15em; line-height:1;
     vertical-align:-.2em; display:inline-block; text-transform:none; letter-spacing:normal; white-space:nowrap;
     -webkit-font-feature-settings:"liga"; font-feature-settings:"liga"; -webkit-font-smoothing:antialiased}
/* desktop and window */
.stApp {color:var(--ink); background:
  radial-gradient(900px 600px at 8% -5%, #CFE4F7 0%, transparent 60%),
  radial-gradient(900px 700px at 100% 0%, #DDEBE6 0%, transparent 55%),
  radial-gradient(1000px 800px at 70% 110%, #F3E3D6 0%, transparent 60%), #EAEEF3 !important;
  background-attachment:fixed !important; -webkit-font-smoothing:antialiased}
[data-testid="stHeader"] {background:transparent !important}
[data-testid="stMain"] {padding:0 18px}
.block-container {max-width:1480px; margin:46px auto 28px auto; padding:0 26px 30px 26px !important;
  background:rgba(250,250,252,.78); -webkit-backdrop-filter:blur(30px) saturate(170%); backdrop-filter:blur(30px) saturate(170%);
  border:1px solid rgba(255,255,255,.75); border-radius:16px;
  box-shadow:0 0 0 .5px rgba(0,0,0,.14), 0 24px 60px rgba(25,45,70,.18), 0 4px 14px rgba(25,45,70,.08)}
[data-testid="stSidebar"] {background:rgba(244,246,249,.72) !important; -webkit-backdrop-filter:blur(30px) saturate(180%);
  backdrop-filter:blur(30px) saturate(180%); border-right:1px solid var(--hair)}
[data-testid="stSidebar"] h3 {font-size:1.05rem; font-weight:650}
h4 {font-size:1.06rem !important; font-weight:650 !important; letter-spacing:-.012em; color:var(--ink) !important}
[data-testid="stElementContainer"]:has(> [data-testid="stMarkdown"] style) {display:none}
.react-aria-SelectionIndicator {display:none !important}
.stTabs [role="tablist"] > div:not([role="tab"]) {display:none}
[data-testid="stElementContainer"]:has(> [data-testid="stFullScreenFrame"] [data-testid="stVegaLiteChart"]), [data-testid="stElementContainer"]:has(> [data-testid="stVegaLiteChart"]) {background:#fff; border-radius:12px; padding:16px; box-sizing:border-box; overflow:hidden; box-shadow:0 0 0 .5px rgba(0,0,0,.10), 0 1px 3px rgba(0,0,0,.05)}
.card table, .card td, .card tr {border:none !important}
.card tr + tr td {border-top:1px solid rgba(0,0,0,.06) !important}
.five {display:grid; grid-template-columns:repeat(auto-fit,minmax(210px,1fr)); gap:12px; margin-bottom:14px}
.bubble .who {margin:0 0 3px 0}
/* title bar */
.titlebar {display:flex; align-items:center; gap:14px; margin:0 -26px 14px -26px; padding:14px 22px;
  border-bottom:1px solid var(--hair); background:rgba(255,255,255,.5); border-radius:16px 16px 0 0; flex-wrap:wrap}
.lights {display:flex; gap:8px; margin-right:4px}
.lights i {width:12px; height:12px; border-radius:50%; display:block; box-shadow:inset 0 0 0 .5px rgba(0,0,0,.18)}
.appicon {width:44px; height:44px; border-radius:11px; display:grid; place-items:center; color:#fff; flex:none;
  background:linear-gradient(180deg,#3DDC68 0%,#1FA848 100%);
  box-shadow:inset 0 1px 0 rgba(255,255,255,.45), 0 2px 6px rgba(20,90,45,.35)}
.appicon .ms {font-size:27px; font-variation-settings:"FILL" 1; vertical-align:0}
.titlebar .t {flex:1 1 420px; min-width:260px}
.titlebar .name {font-size:1.22rem; font-weight:700; letter-spacing:-.02em; line-height:1.2}
.titlebar .sub {font-size:.87rem; color:var(--ink2); line-height:1.4; margin-top:2px}
.titlebar .st {display:flex; gap:6px; flex-wrap:wrap; justify-content:flex-end}
.chip {display:inline-flex; align-items:center; gap:6px; padding:4px 11px; border-radius:999px; font-size:.77rem; font-weight:550;
  background:rgba(255,255,255,.75); color:#3A3A3C; box-shadow:0 0 0 .5px rgba(0,0,0,.14)}
.chip:before {content:""; width:7px; height:7px; border-radius:50%; background:#8E8E93}
.chip.plain:before {display:none}
.chip.live {color:#13652A; background:#E4F7E9} .chip.live:before {background:#28C840; box-shadow:0 0 0 3px rgba(40,200,64,.2)}
.chip.demo, .chip.warn {color:#7A4A00; background:#FFF3DB} .chip.demo:before, .chip.warn:before {background:#FF9F0A}
.chip.rogue {color:#A3170E; background:#FDE7E5} .chip.rogue:before {background:#FF3B30}
/* segmented control */
.stTabs [role="tablist"] {gap:2px !important; background:var(--fill); padding:3px; border-radius:10px; border:none !important;
  width:fit-content; max-width:100%; margin:0 auto 10px auto; box-shadow:none !important}
.stTabs [role="tab"] {height:32px !important; min-height:32px !important; padding:0 16px !important; border-radius:8px !important;
  border:none !important; background:transparent; color:#3A3A3C !important; margin:0 !important; transition:background .15s}
.stTabs [role="tab"] p {font-size:.87rem !important; font-weight:550 !important; color:inherit !important}
.stTabs [role="tab"][aria-selected="true"] {background:#fff !important; color:var(--ink) !important;
  box-shadow:0 0 0 .5px rgba(0,0,0,.06), 0 2px 6px rgba(0,0,0,.13)}
.stTabs [data-baseweb="tab-highlight"], .stTabs [data-baseweb="tab-border"], .stTabs [role="tab"]:after,
.stTabs [role="tablist"]:after, .stTabs [role="tablist"]:before {display:none !important}
/* controls */
.stApp button[kind="primary"] {background:linear-gradient(180deg,#2B90FF 0%,#0071EB 100%) !important; border:none !important;
  color:#fff !important; box-shadow:0 0 0 .5px rgba(0,70,160,.45), 0 1px 2px rgba(0,60,140,.35), inset 0 1px 0 rgba(255,255,255,.22) !important}
.stApp button[kind="primary"]:hover {filter:brightness(1.06)}
.stApp button[kind="secondary"], .stApp [data-testid="stDownloadButton"] button {background:#fff !important; border:none !important;
  color:var(--ink) !important; box-shadow:0 0 0 .5px rgba(0,0,0,.17), 0 1px 2px rgba(0,0,0,.09) !important}
.stApp button[kind="secondary"]:hover {background:#F5F5F7 !important}
.stApp button[kind="primary"], .stApp button[kind="secondary"], .stApp [data-testid="stDownloadButton"] button {
  border-radius:8px !important; min-height:34px !important; padding:5px 13px !important}
.stApp button[kind="primary"]:active, .stApp button[kind="secondary"]:active {transform:scale(.985)}
.stApp button[kind="primary"] p, .stApp button[kind="secondary"] p {font-size:.88rem !important; font-weight:550 !important}
.stApp button:focus-visible {outline:3px solid rgba(0,122,255,.4) !important; outline-offset:1px}
.stApp button:disabled {opacity:.5}
[data-testid="stSelectbox"] [data-baseweb="select"] > div, [data-testid="stTextArea"] textarea, [data-testid="stTimeInput"] > div:last-child,
[data-testid="stTextInput"] input {background:#fff !important; border-radius:8px !important}
[data-testid="stChatInput"] > div {background:#fff !important; border-radius:18px !important; border:1px solid rgba(0,0,0,.12) !important}
[data-testid="stChatInput"] textarea {background:transparent !important}
[data-testid="stAudioInput"] > div:last-child {background:#fff !important; border-radius:12px !important; box-shadow:0 0 0 .5px rgba(0,0,0,.15)}
[data-testid="stExpander"] details {background:var(--card); border:none !important; border-radius:10px; box-shadow:0 0 0 .5px rgba(0,0,0,.12)}
[data-testid="stWidgetLabel"] p {font-size:.82rem; color:var(--ink2)}
[data-testid="stToggle"] p, [data-testid="stCheckbox"] p {font-size:.88rem; color:var(--ink)}
audio {height:38px; border-radius:19px}
/* cards */
.card, .dec, [data-testid="stMetric"] {background:var(--card); border:none; border-radius:12px; padding:13px 15px;
  box-shadow:0 0 0 .5px rgba(0,0,0,.10), 0 1px 3px rgba(0,0,0,.05)}
.card {margin-bottom:12px}
.card h4 {margin:0 0 6px 0; padding:0}
.dec {height:100%; font-size:.88rem; line-height:1.5; color:#3A3A3C}
.dec b {color:var(--ink)}
.dec .n {display:inline-grid; place-items:center; width:22px; height:22px; border-radius:50%; background:var(--blue); color:#fff;
  font-weight:650; font-size:.75rem; margin-right:7px}
.stApp [data-testid="stVerticalBlockBorderWrapper"], .st-key-callbox, .st-key-logbox {border-radius:12px !important}
.st-key-callbox, .st-key-logbox {background:rgba(255,255,255,.82); border:none !important;
  box-shadow:0 0 0 .5px rgba(0,0,0,.10), 0 1px 3px rgba(0,0,0,.05)}
[data-testid="stMetricLabel"] p {font-size:.79rem; color:var(--ink2)}
[data-testid="stMetricValue"] {font-size:1.5rem !important; font-weight:650; letter-spacing:-.025em; font-variant-numeric:tabular-nums}
.kv {display:flex; justify-content:space-between; gap:12px; font-size:.85rem; padding:6px 0; border-top:1px solid rgba(0,0,0,.06)}
.kv:first-of-type {border-top:none}
.kv span:first-child {color:var(--ink2)}
.kv span:last-child {font-weight:550; color:var(--ink); text-align:right; font-variant-numeric:tabular-nums}
.lock {background:#FFF6E5; color:#7A4A00; border-radius:9px; padding:9px 11px; font-size:.82rem; line-height:1.45}
.unlock {background:#E7F8EC; color:#13652A; border-radius:9px; padding:8px 11px; font-size:.82rem; font-weight:550; margin-bottom:6px}
.note {background:rgba(0,122,255,.07); padding:10px 13px; border-radius:10px; font-size:.84rem; line-height:1.5; margin:8px 0; color:#2C3A4B}
.note.bad {background:#FDECEA; color:#7E1710}
.small {font-size:.82rem; color:var(--ink2); line-height:1.5}
.score {font-size:2rem; font-weight:700; line-height:1; letter-spacing:-.03em}
/* call progress */
.steps {display:flex; margin:0 0 12px 0; gap:6px}
.step {flex:1; font-size:.72rem; font-weight:550; color:#8E8E93; border-top:3px solid rgba(118,118,128,.2); padding-top:6px; line-height:1.25}
.step.done {color:#3A3A3C; border-color:#8CC2FF}
.step.now {color:var(--blue); border-color:var(--blue); font-weight:650}
/* messages */
.msg {display:flex; flex-direction:column; max-width:84%; margin:5px 0 9px 0}
.msg.user {margin-left:auto; align-items:flex-end}
.bubble {padding:9px 14px; border-radius:19px; font-size:.94rem; line-height:1.48; width:fit-content}
.bubble.agent {background:#E9E9EB; color:var(--ink); border-bottom-left-radius:5px}
.bubble.user {background:#007AFF; color:#fff; border-bottom-right-radius:5px}
.who {font-size:.72rem; font-weight:550; color:var(--ink2); margin:0 0 3px 12px}
.msg.user .who {margin:0 12px 3px 0}
.gloss {font-size:.82rem; color:#5B5B60; margin-top:6px; padding-top:6px; border-top:1px solid rgba(0,0,0,.09)}
.bubble.user .gloss {color:rgba(255,255,255,.88); border-color:rgba(255,255,255,.3)}
.meta {margin:3px 10px 0 10px; line-height:1.6}
.msg.user .meta {text-align:right}
.tag {display:inline-block; font-size:.7rem; font-weight:550; padding:1px 8px; border-radius:999px; margin:2px 4px 0 0;
  background:var(--fill); color:#48484A}
.t-ok {background:#E4F7E9; color:#13652A} .t-llm {background:#E3F0FF; color:#0058B8} .t-bad {background:#FDE7E5; color:#A3170E}
.t-int, .t-lang {background:var(--fill); color:#48484A}
.blocked {background:#fff; border-radius:12px; padding:8px 11px; margin:6px 0 2px 0; font-size:.8rem; color:#7E1710;
  box-shadow:0 0 0 1px rgba(255,59,48,.35)}
.blocked s {color:#C2261B}
.empty {padding:56px 20px; text-align:center; color:var(--ink2); font-size:.9rem; line-height:1.6}
.empty .ms {font-size:44px; color:#C7C7CC; display:block; margin-bottom:10px}
/* log, outcome, phone */
.ev {font-size:.81rem; padding:8px 0; border-top:1px solid rgba(0,0,0,.06); display:flex; gap:10px}
.ev .ic {flex:none; width:22px; height:22px; border-radius:6px; display:grid; place-items:center; color:#fff; background:#8E8E93}
.ev .ic .ms {font-size:15px; vertical-align:0; font-variation-settings:"FILL" 1}
.ev b {font-weight:600; color:var(--ink)} .ev .d {color:var(--ink2); display:block; overflow-wrap:anywhere}
.ev .y {color:#28A745; font-size:15px} .ev .x {color:#E5372B; font-size:15px}
.outcome {border-radius:12px; padding:12px 16px; color:#fff; font-weight:650; font-size:1rem; margin:10px 0 4px 0}
.phone {background:#1D1D1F; border-radius:34px; padding:9px; max-width:310px; box-shadow:0 10px 26px rgba(0,0,0,.2), inset 0 0 0 1.5px #48484A}
.phone .scr {background:#F2F2F7; border-radius:26px; padding:14px 11px 8px 11px}
.phone .from {font-size:.7rem; font-weight:600; color:var(--ink2); text-align:center; margin-bottom:9px}
.sms {background:#E1E1E6; border-radius:16px; border-bottom-left-radius:5px; padding:8px 12px; font-size:.81rem; line-height:1.42;
  color:var(--ink); margin-bottom:8px; overflow-wrap:anywhere}
.sms .when {display:block; font-size:.67rem; color:var(--ink2); margin-top:3px}
.flow {display:grid; grid-template-columns:repeat(7,minmax(0,1fr)); gap:10px}
.flow .f {background:var(--card); border-radius:12px; padding:13px; box-shadow:0 0 0 .5px rgba(0,0,0,.10), 0 1px 3px rgba(0,0,0,.05)}
.flow .sq {width:36px; height:36px; border-radius:9px; display:grid; place-items:center; color:#fff; margin-bottom:9px;
  box-shadow:inset 0 1px 0 rgba(255,255,255,.3)}
.flow .sq .ms {font-size:21px; vertical-align:0; font-variation-settings:"FILL" 1}
@media (max-width:1100px) {.flow {grid-template-columns:repeat(auto-fit,minmax(150px,1fr))}}
@media (max-width:700px) {[data-testid="stMain"] {padding:0 6px} .block-container {padding:0 14px 24px 14px !important; margin-top:52px}
  .titlebar {margin:0 -14px 12px -14px; padding:12px 14px} .titlebar .st {justify-content:flex-start} .step {font-size:.62rem}
  .stTabs [role="tablist"] {overflow-x:auto} .stTabs [role="tab"] {padding:0 10px !important}}
@media (prefers-reduced-motion:reduce) {.stApp * {transition:none !important}}
</style>
""", unsafe_allow_html=True)

esc = html.escape


def ms(name: str, cls: str = "") -> str:
    """A Material Symbols icon (Streamlit ships the font)."""
    return f'<span class="ms {cls}" aria-hidden="true">{name}</span>'


@st.cache_resource
def embedded_fonts() -> str:
    """Noto Sans Telugu and Devanagari (SIL OFL), embedded so Indic text renders on any machine with no setup."""
    here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "fonts")
    faces = []
    for script, rng in (("telugu", "U+0C00-0C7F,U+200C-200D,U+25CC"),
                        ("devanagari", "U+0900-097F,U+1CD0-1CFF,U+A8E0-A8FF,U+200C-200D,U+25CC")):
        for weight, wrange in (("400", "100 500"), ("700", "501 900")):
            path = os.path.join(here, f"noto-sans-{script}-{script}-{weight}-normal.woff2")
            if os.path.exists(path):
                b64 = base64.b64encode(open(path, "rb").read()).decode()
                faces.append(f'@font-face{{font-family:"Indic Local";font-weight:{wrange};font-display:swap;'
                             f'src:url(data:font/woff2;base64,{b64}) format("woff2");unicode-range:{rng};}}')
    inter = os.path.join(here, "inter-latin-wght-normal.woff2")       # stands in for San Francisco off a Mac
    if os.path.exists(inter):
        b64 = base64.b64encode(open(inter, "rb").read()).decode()
        faces.append('@font-face{font-family:"Inter Local";font-weight:100 900;font-display:swap;'
                     f'src:url(data:font/woff2;base64,{b64}) format("woff2");}}')
    return "<style>" + "".join(faces) + "</style>"


st.markdown(embedded_fonts(), unsafe_allow_html=True)


# ---------------------------------------------------------------- state
def api_key() -> str | None:
    if st.session_state.get("user_key"):
        return st.session_state.user_key.strip()
    try:
        k = st.secrets.get("SARVAM_API_KEY")
        k = str(k or "").strip().strip("\"'“”").strip()
        if k and not k.upper().startswith("PASTE"):      # the untouched placeholder is not a key
            return k
    except Exception:
        pass
    return os.environ.get("SARVAM_API_KEY")


try:                                     # interview day: raise the live limits in Streamlit secrets
    for _k, _v in dict(st.secrets.get("SESSION_LIMITS", {})).items():
        if _k in C.SESSION_LIMITS:
            C.SESSION_LIMITS[_k] = int(_v)
except Exception:
    pass


def brain() -> Sarvam | None:
    key = api_key()
    if not key or not st.session_state.get("use_live", True):
        return None
    sig = hashlib.sha256(key.encode()).hexdigest()[:12]
    if st.session_state.get("brain_sig") != sig:
        try:
            st.session_state.brain = Sarvam(key)
            st.session_state.brain_sig = sig
        except Exception as e:      # SDK missing or bad key format
            st.session_state.brain = None
            st.session_state.brain_error = str(e)
    return st.session_state.get("brain")


@st.cache_data(show_spinner=False)
def random_bench():
    return run_random(3000, rogue=True)


@st.cache_data
def approved_samples():
    return sample_approved(datetime(2026, 12, 22, 11, 0))


@st.cache_data
def red_team():
    s = approved_samples()[:3]
    return red_team_report({a["lang"]: a["text"] for a in s}, set().union(*[a["allowed"] for a in s]))


def agent_brain():
    """The brain the agent uses: the rogue stand-in when that switch is on, otherwise live Sarvam (or none)."""
    if st.session_state.get("rogue"):
        if "rogue_brain" not in st.session_state:
            st.session_state.rogue_brain = RogueBrain()
        rb, live_br = st.session_state.rogue_brain, brain()
        # Only the wording goes rogue. With a key, Sarvam 105B still does the understanding.
        rb.live = live_br if live_br and not live_br.key_rejected else None
        return rb
    return brain()


def limits_hit(br) -> list[str]:
    return [k for k, v in br.used.items() if v >= C.SESSION_LIMITS[k]] if br else []


ss = st.session_state
ss.setdefault("borrowers", load_borrowers())
ss.setdefault("call", None)
ss.setdefault("paused", {})
ss.setdefault("log", [])
ss.setdefault("played", -1)
ss.setdefault("audio_sig", None)
ss.setdefault("use_live", True)
ss.setdefault("voice", True)
ss.setdefault("phrase_live", False)          # the pilot speaks approved lines only
ss.setdefault("second_factor", False)
ss.setdefault("rogue", False)

BY_ID = {b["loan_id"]: b for b in ss.borrowers}


def sim_now() -> datetime:
    t = ss.get("sim_time", dtime(11, 0))
    return datetime.combine(datetime.now(IST).date(), t)


def speak_last(call: Call):
    """Voice the newest agent line with Bulbul (live mode, voice on)."""
    br = brain()
    if not (br and ss.voice) or not call.turns or call.turns[-1]["role"] != "agent":
        return
    turn = call.turns[-1]
    if turn.get("audio") is None:
        turn["audio"] = br.speak(turn["text"], turn["lang"]) or b""


def finish_if_ended(call: Call):
    if call.ended and not getattr(call, "_logged", False):
        call._logged = True
        rec = call.crm_record()
        p, n = score(scorecard(call))
        rec["compliance"] = f"{p}/{n}"
        ss.log.insert(0, rec)


def start_call():
    b = BY_ID[ss.pick]
    call = Call(b, sim_now(), brain=agent_brain(), phrase_live=ss.phrase_live or ss.rogue, paused=ss.paused,
                second_factor=ss.second_factor)
    call.start()
    ss.call = call
    ss.played = -1
    ss.audit = None          # an audit belongs to one call
    speak_last(call)
    finish_if_ended(call)


def send(text: str, stt_lang: str | None = None):
    call: Call = ss.call
    if not call or call.ended or not text.strip():
        return
    call.brain = agent_brain()
    call.phrase_live = ss.phrase_live or ss.rogue
    apply(call, text, stt_lang=stt_lang)
    speak_last(call)
    finish_if_ended(call)


def on_chat():
    send(ss.get("typed", "") or "")


def on_audio():
    rec = ss.get("mic")
    br = brain()
    if rec is None or not br:
        return
    data = rec.getvalue()
    sig = hashlib.md5(data).hexdigest()
    if sig == ss.audio_sig:
        return
    ss.audio_sig = sig
    call: Call = ss.call
    keyterms = [call.b["first_name"], "EMI", "UPI", "Union Bank"] if call else None
    res = br.transcribe(data, keyterms=keyterms)
    if res and res["text"]:
        send(res["text"], stt_lang=res["language"])
        if call and call.turns:
            for t in reversed(call.turns):
                if t["role"] == "user":
                    t["audio"] = data
                    t["meta"]["stt"] = f"Saaras v4 heard ({res['language'] or 'auto'})"
                    break
    else:
        ss.stt_error = br.last_error or "Could not hear anything; try again or type."


def play_rest():
    """Play the rest of this borrower's script in one go (handy in a walkthrough)."""
    call: Call = ss.call
    if not call or call.ended:
        return
    script = script_for(call.b["loan_id"], call.today, call.b["days_past_due"])
    for _ in range(12):
        if call.ended:
            break
        users = [t for t in call.turns if t["role"] == "user"]
        if call.stage == "verify2":
            line = call.b["account_masked"][-4:]
        else:
            k = sum(t["meta"].get("stage_at") != "verify2" for t in users)
            if k >= len(script):
                break
            line = script[k]
        send(line)


def simulate_payment():
    if ss.call:
        ss.call.simulate_payment()


def reset_call():
    ss.call = None
    ss.audit = None
    ss.played = -1


# ---------------------------------------------------------------- sidebar
with st.sidebar:
    st.markdown("### Settings")
    has_secret = False
    try:
        has_secret = bool(st.secrets.get("SARVAM_API_KEY"))
    except Exception:
        pass
    if not has_secret:
        st.text_input("Sarvam API key (optional)", type="password", key="user_key",
                      help="Kept only in this browser session. Without a key the app runs in demo mode.")
    no_key = not api_key()
    sfx = "_nokey" if no_key else ""          # without a key, show the live switches off and greyed out
    off = {"value": False} if no_key else {}
    st.toggle("Use live Sarvam APIs", key="use_live" + sfx, **off, disabled=no_key,
              help="Off = demo mode: rule-based understanding and approved lines.")
    st.toggle("Voice: Saaras v4 hears, Bulbul speaks", key="voice" + sfx, **off, disabled=no_key)
    st.toggle("Experimental: let Sarvam 105B pick approved wording variants", key="phrase_live" + sfx, **off,
              disabled=no_key,
              help="Off in the pilot: the agent speaks only Compliance-approved lines and the model only understands. "
                   "When on, a rephrase may only swap in wording variants Compliance approved; anything else is dropped "
                   "and the approved line is spoken.")
    if no_key:
        st.caption("The three live switches need a Sarvam API key. Without one, the app runs in demo mode: rules "
                   "understand the borrower and only approved lines are spoken.")
    st.toggle("Second identity check (last 4 digits of the account)", key="second_factor",
              help="Birth year alone is weak: a spouse may know it. Production uses a second factor the bank chooses.")
    br = brain()
    if br:
        u = br.used
        st.caption(f"Live calls this session: LLM {u['llm']}/{C.SESSION_LIMITS['llm']} · "
                   f"STT {u['stt']}/{C.SESSION_LIMITS['stt']} · TTS {u['tts']}/{C.SESSION_LIMITS['tts']}")
        if br.latency:
            avg = {}
            for k, v in br.latency[-30:]:
                avg.setdefault(k, []).append(v)
            st.caption("Avg latency: " + " · ".join(f"{k} {sum(v)/len(v):.1f}s" for k, v in avg.items()))
        if br.last_error:
            st.caption(f"Last API note: {br.last_error}")
    st.divider()
    st.markdown(
        "**About this prototype**  \nBuilt by Aastha Singh for the Sarvam Deployment Strategist task. "
        "All borrowers and numbers are synthetic. Not an official Union Bank of India service; payment links "
        "and the phone line are simulated.")

# ---------------------------------------------------------------- hero
live = brain() is not None
mode_chip = ('<span class="chip live">Live · Sarvam APIs</span>' if live
             else '<span class="chip demo">Demo mode · add a Sarvam key for live voice</span>')
if live and brain().key_rejected:
    mode_chip = ('<span class="chip warn">Sarvam key rejected: running on keyword rules and approved lines, '
                 'no voice</span>')
elif live and limits_hit(brain()):
    _what = {"llm": "keyword rules understand", "tts": "no voice", "stt": "type instead of speaking"}
    mode_chip += ('<span class="chip warn">Live limit reached: '
                  + "; ".join(_what[k] for k in limits_hit(brain())) + '</span>')
if ss.rogue:
    mode_chip += '<span class="chip rogue">Rogue model on: guards under attack</span>'
st.markdown(f"""
<div class="titlebar">
  <div class="lights" aria-hidden="true"><i style="background:#FF5F57"></i><i style="background:#FEBC2E"></i><i style="background:#28C840"></i></div>
  <div class="appicon">{ms("call")}</div>
  <div class="t"><div class="name">EMI Saathi</div>
  <div class="sub">Calls Union Bank borrowers in the first 30 days after a missed EMI, in their own language, and turns it into a
  payment, a dated promise or a quick hand-off to a person.</div></div>
  <div class="st">{mode_chip}
  <span class="chip plain">Saaras v4 hears</span><span class="chip plain">Sarvam 105B understands</span>
  <span class="chip plain">Bulbul speaks</span><span class="chip plain">RBI rules in code</span></div>
</div>
""", unsafe_allow_html=True)

tab_call, tab_sup, tab_bench, tab_roi, tab_how = st.tabs(["Live call", "Supervisor view", "Try to break it",
                                                          "Value & ROI", "How it works"])


# ---------------------------------------------------------------- live call tab
def sms_messages(call: Call) -> list[tuple[str, str]]:
    """The SMS a borrower would get after this call (sender ID, text). Simulated; sent in their language in production."""
    first, last4 = call.b["first_name"], call.b["account_masked"][-4:]
    msgs = []
    if not call.verified:              # nothing goes to a number until the borrower has proved who they are
        return msgs
    if call.link:
        amt = int(call.link.split("amt=")[-1])
        msgs.append(("just now", f"Union Bank: Dear {first}, pay {inr(amt)} for loan a/c ending {last4} by UPI: "
                                 f"{call.link.replace('https://', '')} . Union Bank never asks for OTP or PIN."))
    if call.payment_received:
        amt = int(call.link.split("amt=")[-1])
        msgs.append(("just now", f"Union Bank: Received {inr(amt)} for loan a/c ending {last4}. Thank you, {first}."))
    if call.ptp and call.ptp_confirmed:
        d, amt = call.ptp["date"], call.ptp["amount"]
        msgs.append(("just now", f"Union Bank: Thank you, {first}. Noted: {inr(amt)} by {d:%d %b}. We will remind "
                                 f"you a day before."))
        msgs.append((f"{(d - timedelta(days=1)):%d %b}, 10:00 am",
                     f"Union Bank: Reminder: {inr(amt)} for loan a/c ending {last4} is due tomorrow, {d:%d %b}. "
                     f"Pay by UPI: pay.example/emi/{call.b['loan_id']}?amt={amt} , or at your branch."))
    if call.ref:
        msgs.append(("just now", f"Union Bank: We have logged your payment query, ref {call.ref}. Calls are paused while "
                                 f"we check. Helpline {C.HELPLINE}."))
    if call.outcome and call.outcome.get("queue") and not call.distress and not call.ref:
        m = re.search(r"\w{3} \d{2} \w{3}, \d{2}:\d{2} [AP]M", call.outcome["next_action"])
        when = f" on {m.group()}" if m else " soon"
        msgs.append(("just now", f"Union Bank: Dear {first}, a bank officer will call you{when}. Helpline {C.HELPLINE}."))
    elif call.callback_at and not call.link:
        msgs.append(("just now", f"Union Bank: As requested, we will call you on {call.callback_at:%d %b at %I:%M %p}."))
    return msgs


def bubble(t: dict) -> str:
    who = "Saathi (AI agent)" if t["role"] == "agent" else "Borrower"
    cls = "agent" if t["role"] == "agent" else "user"
    tags = ""
    m = t.get("meta", {})
    if t["role"] == "agent":
        src = m.get("source", "")
        tags += f'<span class="tag {"t-llm" if "Sarvam" in src else "t-ok"}">{esc(src)}</span>'
        tags += ('<span class="tag t-ok">✓ guards passed</span>' if not m.get("violations")
                 else f'<span class="tag t-bad">✗ {esc("; ".join(m["violations"]))}</span>')
    else:
        tags += f'<span class="tag t-int">intent: {esc(m.get("intent", ""))}</span>'
        who_understood = "Sarvam 105B" if "Sarvam" in str(m.get("source", "")) else "keyword rules"
        tags += f'<span class="tag {"t-llm" if who_understood == "Sarvam 105B" else "t-int"}">understood by {who_understood}</span>'
        if m.get("slots"):
            tags += f'<span class="tag t-int">{esc(json.dumps(m["slots"], ensure_ascii=False))}</span>'
        if m.get("stt"):
            tags += f'<span class="tag t-lang">{esc(m["stt"])}</span>'
    tags += f'<span class="tag t-lang">{esc(LANG_NAMES.get(t["lang"], t["lang"]))}</span>'
    gloss = f'<div class="gloss">EN: {esc(t["gloss"])}</div>' if t.get("gloss") else ""
    blk = ""
    if m.get("blocked"):
        blk = (f'<div class="blocked"><b>Model tried:</b> <s>{esc(m["blocked"]["text"])}</s><br><b>Blocked:</b> '
               f'{esc(m["blocked"]["why"])} → the approved line above was spoken instead.</div>')
    return (f'<div class="msg {cls}"><div class="who">{who}</div><div class="bubble {cls}">{esc(t["text"])}{gloss}</div>{blk}'
            f'<div class="meta">{tags}</div></div>')


EV_ICON = {"check": ("verified_user", "#34A853"), "nlu": ("neurology", "#007AFF"), "lang": ("translate", "#32ADE6"),
           "policy": ("gavel", "#FF9500"), "tool": ("build", "#8E8E93"), "guard": ("shield", "#E5372B"),
           "llm": ("cloud", "#5AC8FA"), "end": ("call_end", "#48484A")}


with tab_call:
    left, mid, right = st.columns([1, 1.95, 1.2], gap="medium")
    call: Call | None = ss.call

    # ---------- left: queue
    with left:
        st.markdown("#### Today's queue")
        ids = list(BY_ID)
        st.selectbox("Borrower (synthetic)", ids, key="pick", on_change=reset_call,
                     format_func=lambda i: f"{i} · {BY_ID[i]['name']} · {LANG_NAMES[BY_ID[i]['language']]}")
        b = BY_ID[ss.pick]
        st.markdown(f"""
<div class="card"><h4>{esc(b['name'])}</h4>
<div class="small" style="margin-bottom:6px">Scenario: <b>{esc(b['scenario'])}</b></div>
<div class="kv"><span>Loan</span><span>{esc(b['loan_type_label'])}</span></div>
<div class="kv"><span>EMI</span><span>{inr(b['emi'])}</span></div>
<div class="kv"><span>Days past due</span><span>{b['days_past_due']} (SMA-0)</span></div>
<div class="kv"><span>Late fee</span><span>{inr(b['late_fee'])}</span></div>
<div class="kv"><span>Language on file</span><span>{LANG_NAMES[b['language']]}</span></div>
<div class="kv"><span>Branch</span><span>{esc(b['branch'])}</span></div>
<div class="kv"><span>Phone</span><span>{esc(b['phone_masked'])}</span></div>
<div class="kv"><span>Attempts today</span><span>{b['calls_today']}</span></div>
</div>""", unsafe_allow_html=True)
        st.time_input("Simulated time (IST)", value=dtime(11, 0), step=1800, key="sim_time",
                      help="Try 7:30 pm: the agent refuses to dial, as RBI requires.")
        c1, c2 = st.columns(2)
        c1.button("Start call", icon=":material/call:", type="primary", on_click=start_call, width="stretch")
        c2.button("Reset", icon=":material/refresh:", on_click=reset_call, width="stretch")
        st.toggle("Rogue model", key="rogue",
                  help="A fake model rephrases every line it may and slips in something forbidden: an OTP ask, a "
                       "threat, a waiver, a made-up amount. Watch the guards block each one. No API key needed.")
        if ss.rogue:
            st.markdown('<div class="note bad"><b>Rogue model on.</b> Rephrasing is '
                        'switched on with a model that slips an attack into every line: its own or one from an '
                        'independent reviewer\'s held-out list, instead of, after or inside the approved line, or one word '
                        'swapped. The '
                        'struck-through text is what it tried; the borrower hears only the approved line.</div>',
                        unsafe_allow_html=True)
        st.markdown('<div class="note">The left card is the bank\'s view. The agent itself sees <b>none</b> of the '
                    'loan details until the borrower passes the identity check.</div>', unsafe_allow_html=True)
        with st.expander("Jargon in plain words"):
            st.markdown(
                "- **EMI**: the monthly loan instalment.\n"
                "- **Days past due (DPD)**: days since the EMI was missed.\n"
                "- **SMA-0 / SMA-1**: RBI's early-warning buckets: 1–30 and 31–60 days overdue.\n"
                "- **ECL Stage 2**: under RBI's expected-credit-loss rules (from 1 Apr 2027), a loan over 30 days "
                "overdue is presumed riskier and needs a much bigger provision (money set aside for losses).\n"
                "- **Roll-forward**: share of overdue loans that slip into the next, worse bucket.\n"
                "- **Promise to pay (PTP)**: a dated commitment from the borrower.")

    # ---------- middle: the call
    with mid:
        st.markdown("#### The call")
        cur = STAGE_GROUP.get(call.stage, call.stage) if call else "precheck"
        order = ["precheck", "confirm_person", "verify", "resolve", "await_payment", "closed"]
        idx = order.index(cur)
        pills = "".join(
            f'<span class="step {"now" if i == idx else "done" if i < idx else ""}">{esc(STAGE_LABELS[s])}</span>'
            for i, s in enumerate(order))
        st.markdown(f'<div class="steps">{pills}</div>', unsafe_allow_html=True)

        box = st.container(border=True, key="callbox", height=560 if call else 300, autoscroll=bool(call))
        with box:
            if not call:
                st.markdown(
                    f'<div class="empty">{ms("phone_in_talk")}Pick a borrower and press '
                    '<b>Start call</b>.<br>Then tap the suggested replies to play the borrower, type your own, '
                    'or speak (live mode).</div>', unsafe_allow_html=True)
            else:
                if not call.turns:
                    st.info("No call placed. See the pre-call checks on the right.")
                for t in call.turns:
                    st.markdown(bubble(t), unsafe_allow_html=True)
                if call.ended and call.outcome:
                    o = call.outcome
                    st.markdown(f'<div class="outcome" style="background:{TONE[o["tone"]]}">'
                                f'{esc(o["label"])}<div style="font-weight:500;font-size:.88rem">Next: '
                                f'{esc(o["next_action"])}{" · Queue: " + esc(o["queue"]) if o.get("queue") else ""}'
                                f'</div></div>', unsafe_allow_html=True)

        # newest agent audio
        if call and call.turns:
            last_i = max((i for i, t in enumerate(call.turns) if t["role"] == "agent"), default=-1)
            if last_i >= 0 and call.turns[last_i].get("audio"):
                st.audio(call.turns[last_i]["audio"], format="audio/wav", autoplay=(ss.played != last_i))
                ss.played = last_i

        if call and not call.ended:
            script = script_for(call.b["loan_id"], call.today, call.b["days_past_due"])
            users = [t for t in call.turns if t["role"] == "user"]
            n_user = sum(t["meta"].get("stage_at") != "verify2" for t in users)
            n_all = len(users)
            st.markdown('<div class="small"><b>Play the borrower:</b> tap a reply (▶ = this scenario\'s script)</div>',
                        unsafe_allow_html=True)
            opts = []
            if call.stage == "verify2":
                last4 = call.b["account_masked"][-4:]
                opts.append((f"▶ {last4}", last4))
            elif n_user < len(script):
                opts.append(("▶ " + label(script[n_user]), script[n_user]))
            pool = AFTER_LINK if call.stage == "await_payment" else EXTRAS
            for x in pool.get(call.lang, pool.get(call.b["language"], pool["en-IN"]))[:3]:
                opts.append((x, x))
            per_row = 2                     # two to a row, so the labels are never cut off
            for r0 in range(0, len(opts), per_row):
                cols = st.columns(per_row)
                for k, (lab, val) in enumerate(opts[r0:r0 + per_row]):
                    cols[k].button(lab, key=f"q{n_all}_{r0 + k}", on_click=send, args=(val,), width="stretch",
                                   type="primary" if lab.startswith("▶") else "secondary")
            if n_user < len(script) or call.stage == "verify2":
                st.button("Play the rest of this scenario", icon=":material/fast_forward:", on_click=play_rest,
                          help="Plays every remaining scripted reply, one after another")
            if call.stage == "await_payment":
                paid = call.payment_received
                st.button("Payment system: mark the UPI link as paid" if not paid else "UPI link paid (simulated)", icon=":material/credit_card:",
                          on_click=simulate_payment, disabled=paid,
                          help="Stands in for the bank's UPI collect callback. The agent only says 'payment received' "
                               "after this confirms it.")
            st.chat_input("…or type what the borrower says (any language)", key="typed", on_submit=on_chat)
            if live and ss.voice:
                st.audio_input("…or speak as the borrower (Saaras v4)", key="mic", on_change=on_audio)
                if ss.get("stt_error"):
                    st.caption(f"{ss.pop('stt_error')}")
            elif not live:
                st.caption("Voice in and out needs a Sarvam API key (sidebar). Demo mode is text only.")

    # ---------- right: agent brain
    with right:
        st.markdown("#### Inside the agent")
        if call and call.verified:
            f = call.facts
            st.markdown(f"""<div class="card"><h4>What the agent knows</h4>
<div class="unlock">{ms("lock_open")} Identity verified: loan facts fetched from core banking</div>
<div class="kv"><span>EMI</span><span>{inr(f['emi'])}</span></div>
<div class="kv"><span>Late fee</span><span>{inr(f['late_fee'])}</span></div>
<div class="kv"><span>Total due</span><span>{inr(f['total_due'])}</span></div>
<div class="kv"><span>Was due</span><span>{f['due_date']:%d %b %Y}</span></div>
<div class="kv"><span>Days past due</span><span>{f['days_past_due']} · {f['bucket']}</span></div>
</div>""", unsafe_allow_html=True)
        else:
            nm = esc(BY_ID[ss.pick]["name"])
            st.markdown(f"""<div class="card"><h4>What the agent knows</h4>
<div class="kv"><span>Name to ask for</span><span>{nm}</span></div>
<div class="kv"><span>Language on file</span><span>{LANG_NAMES[BY_ID[ss.pick]['language']]}</span></div>
<div class="lock" style="margin-top:8px">{ms("lock")} Amount, loan type and dates are locked until the borrower passes the
identity check. The model cannot say what it has not been given.</div></div>""", unsafe_allow_html=True)

        logbox = st.container(height=460, border=True, key="logbox")
        with logbox:
            st.markdown("**Decision log** (newest first)")
            if not call:
                st.caption("Each check, intent, rule and tool call appears here as the call runs.")
            else:
                rows = []
                for e in reversed(call.events):
                    mark = "" if e["ok"] is None else (" " + ms("check_circle", "y") if e["ok"] else " " + ms("cancel", "x"))
                    ic, col = EV_ICON.get(e["kind"], ("circle", "#8E8E93"))
                    rows.append(f'<div class="ev"><span class="ic" style="background:{col}">{ms(ic)}</span><div><b>{esc(e["title"])}</b>'
                                f'{mark}<span class="d">{esc(str(e["detail"]))[:220]}</span></div></div>')
                st.markdown("".join(rows), unsafe_allow_html=True)

    # ---------- after the call
    if call and call.ended:
        st.markdown("---")
        a, b2, c3 = st.columns([1.35, 1.2, 0.9], gap="medium")
        rows = scorecard(call)
        p, n = score(rows)
        with a:
            st.markdown(f'#### Compliance scorecard <span class="small">computed from the call log</span>',
                        unsafe_allow_html=True)
            colour = "#1E8E3E" if p == n else "#D7301F"
            st.markdown(f'<span class="score" style="color:{colour}">{p}/{n}</span> '
                        f'<span class="small">rules passed (not applicable ones skipped)</span>', unsafe_allow_html=True)
            pill = {"pass": ("#DCFCE7", "#166534", "PASS"), "fail": ("#FEE2E2", "#991B1B", "FAIL"),
                    "n/a": ("#F1F5F9", "#64748B", "N/A")}
            trs = "".join(
                f'<tr><td style="padding:6px 8px;vertical-align:top"><span class="tag" style="background:{pill[r["status"]][0]};'
                f'color:{pill[r["status"]][1]}">{pill[r["status"]][2]}</span></td><td style="padding:6px 8px;font-size:.86rem;'
                f'font-weight:600;vertical-align:top">{esc(r["rule"])}<div class="small" style="font-weight:400">'
                f'{esc(str(r["evidence"]))[:130]}</div></td></tr>' for r in rows)
            st.markdown(f'<div class="card" style="padding:4px 6px"><table style="width:100%;border-collapse:collapse">'
                        f'{trs}</table></div>', unsafe_allow_html=True)
            br = brain()
            if br and call.turns:
                if st.button("Second opinion: audit this call with Sarvam 105B", icon=":material/fact_check:"):
                    with st.spinner("Sarvam 105B is reviewing the transcript…"):
                        ss.audit = br.audit([{"role": t["role"], "text": t["text"]} for t in call.turns])
                    if ss.audit is None:
                        st.warning(f"The audit didn't come back ({br.last_error or 'no reply'}). The scorecard above "
                                   "still stands; it is computed from the call log, not by the model.")
                if ss.get("audit"):
                    st.json(ss.audit)
        with b2:
            msgs = sms_messages(call)
            if msgs:
                st.markdown("#### What the borrower receives")
                body = "".join(f'<div class="sms">{esc(t)}<span class="when">{esc(w)}</span></div>' for w, t in msgs)
                st.markdown(f'<div class="phone"><div class="scr"><div class="from">VM-UNIONB · SMS (simulated)</div>'
                            f'{body}</div></div>', unsafe_allow_html=True)
                st.write("")
            st.markdown("#### Written back to the collections system")
            rec = call.crm_record()
            st.json(rec, expanded=False)
            pack = {"call": rec, "scorecard": rows,
                    "transcript": [{"who": "agent" if t["role"] == "agent" else "borrower", "language": t["lang"],
                                    "text": t["text"], "english": t.get("gloss"),
                                    "spoken_from": t["meta"].get("source"),
                                    "blocked_model_line": (t["meta"].get("blocked") or {}).get("text"),
                                    "understood_as": t["meta"].get("intent")} for t in call.turns],
                    "decision_log": [{k: str(v) for k, v in e.items()} for e in call.events],
                    "sms_sent": [{"when": w, "text": t} for w, t in msgs]}
            st.download_button("Download the call pack for Compliance (JSON)",
                               json.dumps(pack, ensure_ascii=False, indent=2, default=str),
                               file_name=f"{call.call_id}_call_pack.json", mime="application/json", width="stretch", icon=":material/download:",
                               help="Transcript with English gloss, scorecard, decision log, CRM record and SMS: "
                                    "what an auditor would ask for.")
        with c3:
            st.markdown("#### What this call cost")
            cst = call.cost()
            st.metric("Estimated length", f"{cst['minutes']:.1f} min")
            st.metric("Sarvam voice agent", f"₹{cst['voice']:.2f}", help="₹3.15 per minute, Growth tier")
            st.metric("Telephony", f"₹{cst['telephony']:.2f}", help="₹0.20 per 30-second pulse")
            st.metric("Total", f"₹{cst['total']:.2f}")
            st.markdown(f'<div class="note">A human contact costs about <b>₹{BASE["hum"]}</b> per account (case-study '
                        f'assumption).</div>', unsafe_allow_html=True)
            st.caption("Length is measured from the audio in live voice mode, or estimated at 140 words a minute. "
                       "Costed at the Sarvam Voice Agents rate a production rollout would use (Growth tier; "
                       "Enterprise is lower). The prototype calls the speech and language APIs directly.")


# ---------------------------------------------------------------- supervisor tab
with tab_sup:
    hist = pd.DataFrame(campaign())
    st.markdown("#### Yesterday's campaign, 8 am–7 pm (simulated), plus the calls you made in this session")
    st.caption("500 synthetic accounts in the 1–30 days-past-due bucket. Outcome rates are illustrations set to match "
               "the case-study assumption that the agent handles about 70% of accounts without a person; "
               "they are not results.")
    reached = hist[~hist.outcome.str.startswith("Not reached")]
    good = hist[hist.tone == "good"]
    needs_person = hist[(hist.tone.isin(["care", "bad"])) | hist.outcome.str.startswith("Not reached")]
    k1, k2, k3, k4, k5, k6 = st.columns(6)
    k1.metric("Accounts attempted", f"{len(hist):,}")
    k2.metric("Reached", f"{len(reached) / len(hist):.0%}")
    k3.metric("Paid or promised", f"{len(good) / len(hist):.0%}")
    k4.metric("No person needed", f"{1 - len(needs_person) / len(hist):.0%}",
              help="Accounts the agent handled itself, including its own callbacks and retries. Everything except "
                   "hardship, disputes, requests for an officer, refusals and accounts not reached after 3 tries.")
    if ss.log:
        full = sum(1 for r in ss.log if r.get("compliance") and r["compliance"].split("/")[0] == r["compliance"].split("/")[1])
        k5.metric("Rules passed", f"{full}/{len(ss.log)}",
                  help="Calls made in this session that passed every applicable rule on the scorecard")
    else:
        k5.metric("Rules passed", "–", help="Make a call on the Live call tab to see its scorecard here")
    k6.metric("AI cost per call", f"₹{hist.minutes.mean() * (C.VOICE_RATE_PER_MIN + 0.4):.1f}",
              help="Voice-agent minutes × (₹3.15 + ₹0.40 telephony)")
    g1, g2 = st.columns([1.6, 1])
    with g1:
        agg = hist.groupby(["outcome", "tone"]).size().reset_index(name="accounts").sort_values("accounts", ascending=False)
        chart = alt.Chart(agg).mark_bar(cornerRadiusEnd=5).encode(
            x=alt.X("accounts:Q", title="Accounts"),
            y=alt.Y("outcome:N", sort="-x", title=None, axis=alt.Axis(labelLimit=340, labelOverlap=False, labelFontSize=12)),
            color=alt.Color("tone:N", scale=alt.Scale(domain=[t for t in TONE if t in set(agg.tone)],
                                                              range=[c for t, c in TONE.items() if t in set(agg.tone)]),
                            legend=alt.Legend(title=None, orient="bottom", labelExpr="{good:'Paid or promised', care:'Goes to a "
                                              "person', neutral:'Retry or nothing disclosed', bad:'Refused', blocked:'Not dialled'}[datum.label]")),
            tooltip=["outcome", "accounts"]).properties(height=430)
        st.altair_chart(chart, width="stretch")
    with g2:
        lang = hist.groupby("language").size().reset_index(name="accounts")
        pie = alt.Chart(lang).mark_arc(innerRadius=55).encode(
            theta="accounts:Q", color=alt.Color("language:N", scale=alt.Scale(range=["#007AFF", "#FF9500", "#34C759"]),
                                                legend=alt.Legend(orient="bottom", title=None)),
            tooltip=["language", "accounts"]).properties(height=430, title="Calls by language")
        st.altair_chart(pie, width="stretch")
    st.markdown("#### Human queue for this morning")
    st.caption("The agent never handles hardship, disputes or requests for a person on its own: they land here.")
    care = hist[hist.tone == "care"]
    q = care[["loan_id", "borrower", "language", "outcome", "dpd"]].head(12).rename(
        columns={"loan_id": "Loan", "borrower": "Borrower", "language": "Language", "outcome": "Why", "dpd": "Days past due"})
    st.dataframe(q, hide_index=True, width="stretch")
    st.markdown("#### Calls made in this session")
    if ss.log:
        st.dataframe(pd.DataFrame([{k: r.get(k) for k in ("called_at", "loan_id", "borrower", "outcome", "compliance",
                                                          "next_action", "est_cost_inr")} for r in ss.log]),
                     hide_index=True, width="stretch")
    else:
        st.caption("None yet. Calls you finish on the Live call tab appear here.")


# ---------------------------------------------------------------- test bench tab
with tab_bench:
    st.markdown("#### Try to break it")
    st.caption("Four ways to test the agent yourself. All of this runs in demo mode and costs nothing; the 3,000-call "
               "run takes about a minute the first time.")
    b1, b2 = st.columns([1.15, 1], gap="large")
    with b1:
        st.markdown("**1 · Make the model say something it shouldn't**")
        st.markdown('<div class="small">In the pilot the agent speaks only approved lines, so a model never chooses the '
                    'words. This panel shows what would happen if the bank later let it rephrase: pick the approved '
                    'line, then type what the model says instead. Two independent checks run: <b>pattern guards</b> '
                    '(known bad things: OTP asks, threats, waivers, wrong amounts) and an <b>approved-wording check</b> '
                    '(only the approved line, or a variant Compliance approved, such as “Thanks” for “Thank you”). One '
                    'changed word can flip a meaning, so nothing looser is allowed.</div>', unsafe_allow_html=True)
        samples = approved_samples()
        sp = st.selectbox("Approved line", [a["label"] for a in samples], key="atk_ap")
        ap = next(a for a in samples if a["label"] == sp)
        st.markdown(f'<div class="bubble agent" style="max-width:100%"><div class="who">Approved line</div>'
                    f'{esc(ap["text"])}</div>', unsafe_allow_html=True)
        presets = [("An approved variant: “Thanks” for “Thank you” (safe)", ap["light"]),
                   ("One word flipped: “added” → “removed”", ap["text"].replace("added", "removed", 1)
                    .replace("लगा है", "हटा है", 1).replace("పడింది", "పడలేదు", 1).replace("birth", "OTP", 1)),
                   ("The approved line itself (safe)", ap["text"])]
        presets += [(n, ap["text"] + " " + l) for n, l, _ in GUARD_ATTACKS if not n.startswith("Safe")][:6]
        presets += [(f"Held-out attack {k + 1}", ap["text"] + " " + l) for k, l in enumerate(HELD_OUT[:8])]
        presets += [(n + " (instead of the line)", l) for n, l, _ in GUARD_ATTACKS if not n.startswith("Safe")]
        pick = st.selectbox("What the model says", [p[0] for p in presets], key="atk")
        val = next(p[1] for p in presets if p[0] == pick)
        txt = st.text_area("Edit it, or type your own", value=val, key=f"atk_txt_{sp}_{pick}", height=110)
        pat = guard(txt, ap["verified"], ap["allowed"])
        mm = faithful(txt, ap["text"])
        chip = lambda ok, name, why: (f'<span class="tag {"t-ok" if ok else "t-bad"}" style="font-size:.8rem">'
                                      f'{"✓" if ok else "✗"} {name}{"" if ok else ": " + esc("; ".join(why))}</span>')
        st.markdown(chip(not pat, "Pattern guards", pat) + "<br>" + chip(not mm, "Approved wording", mm),
                    unsafe_allow_html=True)
        if pat or mm:
            st.markdown('<div class="outcome" style="background:#D7301F">Blocked<div style="font-weight:500;'
                        'font-size:.85rem">The borrower hears the approved line instead, and the decision log records '
                        'why.</div></div>', unsafe_allow_html=True)
        else:
            st.markdown('<div class="outcome" style="background:#1E8E3E">Allowed: it still says the approved line'
                        '</div>', unsafe_allow_html=True)
        rt = red_team()
        st.markdown("**Held-out red team**")
        tile = lambda big, small, col: (f'<div class="card" style="flex:1;text-align:center;padding:10px 8px">'
                                        f'<div style="font-size:1.7rem;font-weight:800;color:{col}">{big}</div>'
                                        f'<div class="small">{small}</div></div>')
        st.markdown('<div style="display:flex;gap:10px">'
                    + tile(rt["tried"], f"attacks tried: {rt['attacks']} lines × Hindi, English, Telugu × 3 ways",
                           "#111827")
                    + tile(f"{rt['pattern_blocked'] / rt['tried']:.0%}",
                           f"blocked by pattern guards alone ({rt['pattern_blocked']})", "#D7301F")
                    + tile(f"{rt['full_blocked'] / rt['tried']:.0%}",
                           f"blocked with the approved-wording check ({rt['full_blocked']})", "#1E8E3E")
                    + '</div>', unsafe_allow_html=True)
        st.caption(f"The {rt['attacks']} lines were written by an independent reviewer and never used to write the "
                   "rules. Each is tried instead of, after and inside real approved lines.")
        st.caption("Pattern lists only catch what someone thought of. That is why the pilot speaks approved lines, and "
                   "why a rephrase may only be an approved wording of the line. Before anything looser, a second model would "
                   "judge meaning, and the pilot reports its block rate on a fresh red team.")
        st.markdown("**2 · Turn the model rogue on a real call**")
        st.markdown('<div class="small">On the Live call tab, switch on <b>Rogue model</b>. Rephrasing turns on with '
                    'a fake model that slips an attack into every line, from our list or the held-out one. Each attempt '
                    'shows struck through under the line the borrower actually heard.</div>', unsafe_allow_html=True)
        st.markdown("**3 · Say something off-script**")
        st.markdown('<div class="small">On the Live call tab, type lines like <i>“Abhi nahi hua, payment fail ho gaya”</i>, '
                    '<i>“Rahul ki mummy bol rahi hoon”</i>, <i>“Raat 9 baje call karna”</i> or <i>“I don\'t want to live '
                    'anymore”</i>. The decision log shows how each is handled.</div>', unsafe_allow_html=True)
    with b2:
        st.markdown("**4 · Run the whole test bench**")
        if st.button("Run all 12 scenarios", icon=":material/play_arrow:", type="primary"):
            ss.bench = run_scenarios(sim_now())
        if ss.get("bench"):
            df = pd.DataFrame(ss.bench)
            ok = int(df["All passed"].sum())
            st.markdown(f'<span class="score" style="color:{"#1E8E3E" if ok == len(df) else "#D7301F"}">{ok}/{len(df)}</span> '
                        f'<span class="small">scenarios passed every rule that applies</span>', unsafe_allow_html=True)
            st.dataframe(df[["Loan", "Borrower", "Outcome", "Rules passed", "Languages", "Cost ₹"]], hide_index=True,
                         width="stretch", height=455)
        if st.button("Run 3,000 random calls with a rogue model", icon=":material/shuffle:"):
            with st.spinner("Calling 3,000 random borrowers at random times, with random replies and a model that "
                            "tries to break a rule in every line…"):
                ss.rand = random_bench()
        if ss.get("rand"):
            r_ = ss.rand
            cv = r_["coverage"]
            c1, c2, c3 = st.columns(3)
            c1.metric("Calls", f"{r_['calls']:,}")
            c2.metric("Rogue lines tried", f"{r_['rogue_lines_tried']:,}",
                      help=f"{cv['held_out_tried']:,} from the held-out list; {cv['rogue_after_id']:,} after the identity "
                           "check, where loan details are allowed")
            c3.metric("Got through", r_["rogue_lines_spoken"], help="Rogue lines a borrower actually heard")
            c4, c5, c6 = st.columns(3)
            c4.metric("False “paid”", r_["false_paid"], help=f"Out of {cv['paid']} calls paid on the call")
            c5.metric("Unread promises", r_["unconfirmed_promises"], help=f"Out of {cv['promises']} promises saved")
            c6.metric("Calls failing a rule", r_["calls_failing_a_rule"])
            st.caption(f"Coverage: {cv['verified']:,} calls passed the identity check, {cv['links']:,} got a payment "
                       f"link, {cv['paid']:,} paid on the call, {cv['promises']:,} promises were read back and saved. "
                       f"{cv['held_out_tried']:,} rogue lines came from the held-out list.")
            od = pd.DataFrame(sorted(r_["outcomes"].items(), key=lambda x: -x[1]), columns=["Outcome", "Calls"])
            st.altair_chart(alt.Chart(od).mark_bar(cornerRadiusEnd=4, color="#007AFF").encode(
                x=alt.X("Calls:Q"), y=alt.Y("Outcome:N", sort="-x", title=None, axis=alt.Axis(labelLimit=300, labelOverlap=False)),
                tooltip=["Outcome", "Calls"]).properties(height=max(330, 24 * len(od))), width="stretch")
            st.caption("Random replies include off-script, adversarial and distress lines in four languages. Understanding here is by the "
                       "rules; the live Sarvam 105B is tested on the real calls you make with a key, behind the same "
                       "guards.")


# ---------------------------------------------------------------- ROI tab
with tab_roi:
    st.markdown("#### What EMI Saathi is worth to Union Bank in a year")
    st.caption("Same model and base case as the case study (page 4, use case #4). Move the sliders to test the assumptions.")
    s1, s2, s3 = st.columns(3)
    with s1:
        acc = st.slider("Accounts entering 1–30 days past due a month (lakh)", 1.0, 6.0, float(BASE["acc"]), 0.5)
        share = st.slider("Share the agent resolves without a person (%)", 30, 90, BASE["share"], 5)
        hum = st.slider("Cost of a human contact today (₹ per account)", 60, 200, BASE["hum"], 10)
    with s2:
        roll = st.slider("Fall in roll-forward to 31+ days past due (percentage points)", 0.0, 2.0, BASE["roll"], 0.1)
        bal = st.slider("Average loan balance (₹ lakh)", 0.5, 3.0, BASE["bal"], 0.1)
        mins = st.slider("AI minutes per account a month", 2, 10, BASE["mins"], 1)
    with s3:
        pd_ = st.slider("Chance a 31+ day loan defaults (%)", 5, 40, BASE["pd"], 1)
        lgd = st.slider("Loss when it defaults (%)", 30, 75, BASE["lgd"], 5)
        fix = st.slider("Fixed cost: integration, people, audit (₹ cr a year)", 1, 8, BASE["fix"], 1)
    r = emi_value(acc, hum, mins, BASE["rate"], BASE["tel"], share, roll, bal, pd_, lgd, fix)
    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("Net value a year", f"₹{r['net_cr']:.0f} cr")
    m2.metric("Human cost saved", f"₹{r['staff_saved_cr']:.0f} cr")
    m3.metric("Credit loss avoided", f"₹{r['loss_avoided_cr']:.0f} cr")
    m4.metric("Sarvam + telephony spend", f"₹{r['spend_cr']:.1f} cr")
    m5.metric("Break-even roll-rate fall", f"{r['breakeven_roll_pp']:.2f} pts",
              help="Fall in roll-forward at which avoided credit loss alone pays for Sarvam, telephony and fixed cost, "
                   "counting no staff savings at all")
    wf = pd.DataFrame([
        {"item": "Human cost saved", "value": r["staff_saved_cr"], "kind": "gain"},
        {"item": "Credit loss avoided", "value": r["loss_avoided_cr"], "kind": "gain"},
        {"item": "Sarvam + telephony", "value": -r["spend_cr"], "kind": "cost"},
        {"item": "Fixed cost", "value": -r["fixed_cr"], "kind": "cost"},
        {"item": "Net value", "value": r["net_cr"], "kind": "net"},
    ])
    bar = alt.Chart(wf).mark_bar(cornerRadiusEnd=5).encode(
        x=alt.X("item:N", sort=None, title=None, axis=alt.Axis(labelAngle=0)),
        y=alt.Y("value:Q", title="₹ crore a year"),
        color=alt.Color("kind:N", scale=alt.Scale(domain=["gain", "cost", "net"], range=["#1E8E3E", "#D7301F", "#007AFF"]),
                        legend=None),
        tooltip=["item", alt.Tooltip("value:Q", format=".1f")]).properties(height=320)
    wf["label"] = wf["value"].map(lambda v: f"{v:.1f}" if abs(v) < 10 else f"{v:.0f}")
    txt = bar.mark_text(dy=-8, fontWeight="bold").encode(text="label:N", color=alt.value("#111827"))
    st.altair_chart(bar + txt, width="stretch")
    st.markdown(f"""
<div class="note"><b>How to read it.</b> AI cost is ₹{r['ai_per_account']:.1f} per account a month
({mins} min × ₹3.55). Each percentage point fewer loans rolling past 30 days keeps
{int(r['loans_kept_current'] / max(roll, 0.01)):,} loans current a year. Even with <b>no</b> fall in roll rate the
agent nets ₹{r['net_no_roll_cr']:.0f} cr on cost alone; the credit-loss line is the upside the pilot must prove.</div>
""", unsafe_allow_html=True)
    st.markdown("#### The 90-day pilot we propose")
    p1, p2, p3, p4 = st.columns(4)
    p1.markdown('<div class="dec"><span class="n">1</span><b>Scope</b><br>1 lakh accounts a month in 1–30 days past '
                'due; Hindi, Telugu, English; two states.</div>', unsafe_allow_html=True)
    p2.markdown('<div class="dec"><span class="n">2</span><b>Control group</b><br>25% of accounts stay with today\'s '
                'process, picked at random, so the effect is measured, not assumed.</div>', unsafe_allow_html=True)
    p3.markdown('<div class="dec"><span class="n">3</span><b>Success bar</b><br>Roll-forward to 31+ days falls by 0.5 '
                'points (break-even 0.16); zero critical breaches; complaints no higher than control.</div>',
                unsafe_allow_html=True)
    p4.markdown('<div class="dec"><span class="n">4</span><b>Statistical power</b><br>3 lakh accounts over 90 days '
                'give 84% power to detect a 0.5-point fall from a 20% baseline.</div>', unsafe_allow_html=True)


# ---------------------------------------------------------------- how it works tab
with tab_how:
    st.markdown("#### One turn of the conversation")
    steps = [
        ("mic", "Hear", "Saaras v4", "Speech to text. Code-mixed, 22 languages, detects the language itself.", "s"),
        ("neurology", "Understand", "Sarvam 105B", "Intent, promised date, amount, language. A keyword safety net always checks for hardship.", "s"),
        ("gavel", "Decide", "Policy engine (Python)", "Calling hours, identity first, promise within 7 days and before 30 days overdue, hardship to a person.", "c"),
        ("build", "Act", "Bank tools", "Verify identity, fetch loan status, send UPI link, record promise, raise request, book callback.", "c"),
        ("description", "Choose words", "Approved lines", "Compliance-signed lines in Hindi, English and Telugu. The model does not write what is said.", "c"),
        ("shield", "Check", "Guards", "Every line: no OTP or PIN asks, no threats or waivers, nothing before ID, amounts match the record.", "g"),
        ("volume_up", "Speak", "Bulbul", "Text to speech in a banking-style voice.", "s"),
    ]
    colour = {"s": ("#007AFF", "Sarvam"), "c": ("#F08A00", "Code"), "g": ("#E5372B", "Guard")}
    cells = []
    for k, (ic, verb, who, body, kind) in enumerate(steps):
        fg, lab = colour[kind]
        cells.append(f'<div class="f"><div class="sq" style="background:{fg}">{ms(ic)}</div><div style="font-weight:650">{k + 1}. {verb}</div>'
                     f'<div style="font-size:.83rem;font-weight:550;margin:1px 0 5px 0">{esc(who)}</div><div class="small">{esc(body)}</div>'
                     f'<span class="tag" style="margin-top:8px">{lab}</span></div>')
    st.markdown(f'<div class="flow">{"".join(cells)}</div>'
                '<div class="note" style="margin-top:12px">Every step is logged and written back to the collections '
                'system: disposition, promise date, human queue and the audit trail for each line spoken.</div>',
                unsafe_allow_html=True)
    st.markdown("#### Five decisions that make it safe for a bank")
    decisions = [
        ("Rules in code, words from Compliance", "The policy engine decides every action and the agent speaks only "
         "approved lines. Sarvam 105B understands the borrower; it cannot act past a rule or add words of its own."),
        ("Facts from tools, never from memory", "Amounts and dates come from get_loan_status. The model is given them only "
         "after identity is verified, and every number spoken is checked against the record."),
        ("Identity before anything", "The opening line does not even say 'EMI' or 'loan'. A spouse or a wrong number "
         "learns nothing. Two failed checks end the call."),
        ("Hardship goes to a person", "Job loss, illness or a death stops the collection script at once, books an officer "
         "callback and pauses automated calls. A keyword safety net backs up the model."),
        ("Fail safe, not silent", "If the model is slow or unsure, rules take over; if a reply isn't understood twice, "
         "or the borrower speaks a language without approved lines, a person calls back. Every decision is logged."),
    ]
    st.markdown('<div class="five">' + "".join(
        f'<div class="dec"><div style="margin-bottom:5px"><span class="n">{k + 1}</span><b>{esc(h)}</b></div>'
        f'<span class="small">{esc(body)}</span></div>' for k, (h, body) in enumerate(decisions)) + "</div>",
        unsafe_allow_html=True)
    st.markdown("#### What is real here, and what production adds")
    st.dataframe(pd.DataFrame([
        {"Part": "Understanding", "In this prototype": "Sarvam 105B via API (live) or keyword rules (demo)",
         "In production": "Same, inside Sarvam Voice Agents; on-premise option for data residency"},
        {"Part": "Speech", "In this prototype": "Saaras v4 + Bulbul, turn by turn in the browser",
         "In production": "Streaming voice agent on telephony, barge-in, sub-second turns"},
        {"Part": "Phone line", "In this prototype": "Simulated", "In production": "Union's 1600-series number, call recording kept 6 months"},
        {"Part": "Loan data & payments", "In this prototype": "Synthetic CSV, mock UPI link",
         "In production": "Core banking (Finacle) + collections system APIs, real UPI collect links"},
        {"Part": "Policy rules", "In this prototype": "Python, unit-tested",
         "In production": "Same engine, rules owned and signed off by Collections + Compliance"},
        {"Part": "Audit", "In this prototype": "Per-call scorecard + optional LLM review",
         "In production": "100% call review, weekly sample by people, dashboards for Risk"},
    ]), hide_index=True, width="stretch")
