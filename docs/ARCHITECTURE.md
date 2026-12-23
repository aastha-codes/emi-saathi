# EMI Saathi: architecture note

## 1. The problem in one line
Within 30 days of a missed EMI, the bank needs a fast, polite call in the borrower's language that ends in a payment, a firm date or a hand-off to a person. The call must follow RBI's recovery-conduct rules every time, and it must cost far less than a human or agency call.

## 2. Prototype architecture (this repo)

```mermaid
flowchart LR
  subgraph Browser["Streamlit app (demo surface)"]
    UI["Live call · supervisor view<br/>ROI · how it works"]
  end
  subgraph Agent["EMI Saathi (Python)"]
    SM["Call state machine<br/>agent.py"]
    PE["Policy engine + guards<br/>policy.py"]
    NL["Rule-based understanding<br/>nlu.py (fallback + safety net)"]
    LN["Approved lines hi / en / te<br/>lang.py"]
    AU["Compliance scorecard<br/>audit.py"]
  end
  subgraph Sarvam["Sarvam APIs"]
    S1["Saaras v4 (speech → text)"]
    S2["Sarvam 105B (understand, audit)"]
    S3["Bulbul (text → speech)"]
  end
  DB[("Synthetic loan book<br/>borrowers.csv")]
  UI <--> SM
  SM <--> PE
  SM <--> NL
  SM <--> LN
  SM --> AU
  SM <--> S1 & S2 & S3
  SM <--> DB
```

**One turn:** hear (Saaras) → understand (Sarvam 105B, with the keyword safety net) → decide (policy engine) → act (bank tools) → choose the approved line (Compliance-signed, in Hindi, English or Telugu) → check (guards) → speak (Bulbul).

## 3. Production architecture (what the bank would run)

```mermaid
flowchart TB
  subgraph Bank["Union Bank: on-premise or bank VPC in India"]
    CBS["Core banking (Finacle)<br/>bounce file · loan status"]
    SCH["Campaign scheduler<br/>calling hours · attempt caps · pauses · priorities"]
    GW["API gateway<br/>verify · loan status · UPI collect link<br/>promise · service request · callback"]
    COL["Collections system / CRM<br/>dispositions · human queues"]
    REC[("Recordings + transcripts<br/>kept 6 months")]
    QA["Audit & QA<br/>100% scorecards · weekly human sample · Risk dashboards"]
  end
  subgraph Run["Sarvam stack, deployed on-premise or in an India region"]
    VA["Sarvam Voice Agents<br/>Saaras v4 · Sarvam 105B · Bulbul, streaming"]
    POL["EMI Saathi policy engine + guards<br/>(bank-owned code)"]
  end
  TEL["Telephony<br/>1600-series number"]
  P["Borrower"]
  CBS --> SCH --> VA
  P <--> TEL <--> VA
  VA <--> POL <--> GW <--> CBS
  POL --> COL --> H["Officers: hardship · disputes · callbacks"]
  VA --> REC --> QA
```

## 4. Key design decisions and trade-offs

| Decision | Why | Trade-off we accept |
|---|---|---|
| Rules in code, words from Compliance | A rule written in code is testable and auditable; approved lines mean a model never writes what a borrower hears | Less flexible and less natural: new situations need a code change and new approved lines |
| Facts only from tools, unlocked after identity check | The model can't leak or invent an amount; it never sees one before verification | One extra step at the start of every call |
| Every spoken line is approved | Disclosure, third-party, hardship, closing and every other line is approved once and spoken word for word | Lines sound less tailored to the moment |
| Model understands, never phrases (pilot) | Pattern guards caught 6% of an independent held-out red team, and one changed word can flip a meaning | Lines can't adapt to the moment; any rephrase is limited to Compliance-approved wording variants, behind an experimental switch |
| Other languages go to an officer | Regulated lines are never machine-translated on the fly | Some borrowers wait for a callback in their language |
| Keyword safety net for hardship and distress | Missing a distressed borrower is the costliest error | Keywords can misfire. When only the keywords see hardship, the agent asks the borrower first instead of pausing collection for 15 days; distress always goes to a person |
| Fail-safe fallbacks | The call carries on with approved lines if the model is slow, down or wrong | A fallback turn sounds more scripted |
| Birth year as the identity check (second check optional) | Simple to say on a call, and never a secret like an OTP | Weak on its own (a spouse may know it); the prototype can also ask for the last 4 digits of the account, and production uses the factors the bank chooses |
| Read back before saving; confirm payments with the payment system | A wrong promise or a false "payment received" is worse than a slower call | One extra turn per promise |

## 5. Data and security
- **Minimum data to the model:** name and language before verification; EMI, fee, total and due date after. No account numbers, no Aadhaar, no PAN.
- **Residency:** for production, deploy the Sarvam stack on-premise or in an Indian region, inside the bank's network. Sarvam 105B is open-weight (Apache 2.0), so the bank can host it itself.
- **No training on bank data** without written approval, in line with the bank's 2023 GenAI expression of interest.
- **Secrets:** API keys live in the platform's secret store, never in code (`.gitignore` covers `secrets.toml`).
- **Audit:** every check, intent, rule, tool call and guard decision is logged per turn, and the scorecard is computed from that log, not from the model's opinion of itself.

## 6. Risks and how we handle them

| Risk | Mitigation |
|---|---|
| Model says something wrong or non-compliant | Rules in code; locked lines; output guards on every line; approved-line fallback; 100% scorecards |
| Borrower thinks it's a scam | 1600-series number; never asks for OTP/PIN; offers the bank's helpline to verify; pre-call SMS from the bank's sender ID |
| Hardship or distress mishandled | Model + keyword safety net; instant hand-off; 15-day pause; phrases that signal self-harm (model plus keyword lists in three languages) get an immediate transfer to a person and the Tele-MANAS helpline (14416); weekly review of every hardship call |
| Mishearing dates or amounts (dialects, noisy lines) | Read back every promise date and amount; Saaras key terms (name, EMI, UPI); hand off after repeated misunderstanding; word error rate per language measured in the pilot |
| Prompt injection ("waive my fee") | The model has no tool that waives anything; all actions come from the policy engine |
| Staff and agency displacement | Redeploy collections staff to hardship and 31+ day cases; agencies move to later buckets; agree this framing early with HR and unions |
| Regulatory change (RBI recovery directions, FREE-AI recommendations) | Rules kept in one reviewed file owned by Compliance; the decision log gives explainability |
| Vendor lock-in | Bank-owned policy engine and tools; OpenAI-compatible model API; open-weight model |
| Cost overrun | Attempt caps, minute caps per call, live cost per account on the supervisor view |

## 7. Pilot metrics
Right-party contact rate · promise-to-pay rate · promises kept · **roll-forward to 31+ days past due vs a 25% control group**, read 30 days after the last monthly group is called (success bar: a 0.5-point fall, worth about ₹52 cr a year; break-even 0.16 points) · complaints per 10,000 calls · critical compliance breaches (target: zero) and full-audit pass rate (target: 98%+) · hand-off rate · AI cost per account · understanding accuracy per language (sampled by people).

## 8. Honest limits of the prototype
- The scorecard checks the rules; it can't tell whether the agent understood the borrower correctly. Read-backs and a human sample cover that.
- Pattern guards alone are a blocklist: on a held-out red team written by an independent reviewer they blocked 27 of 423 attempts (6%), and 4 of 43 one-word edits from a second reviewer ("added" → "removed"). That is why the pilot speaks approved lines only. The experimental rephrase path allows only Compliance-approved wording variants (after removing invisible characters), which blocked all of both sets; it buys little naturalness, and anything looser would need a judge model and a fresh red team.
- The keyword safety net for distress, fear and disputes was widened after an independent review found misses; it will still miss phrasings nobody listed. In live mode Sarvam 105B understands first and the keywords are a backstop; two unclear replies in a row go to a person.
- The 3,000 random calls use rules for understanding. Live understanding by Sarvam 105B is tested on real calls made with a key, and in the pilot by a human sample.
- Voice runs turn by turn through the speech and language APIs. Production uses a streaming voice agent, and latency is measured in the pilot.
