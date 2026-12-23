# EMI Saathi: a compliant early-collections voice agent for Union Bank of India, built on Sarvam

EMI Saathi calls borrowers within 30 days of a missed EMI. It speaks in the borrower's own language and helps turn the missed payment into a UPI payment on the call, a dated promise to pay, or a quick hand-off to a person. It follows RBI's recovery-conduct rules, and those rules are enforced in code; the model is not trusted to keep them.

> Prototype for the Sarvam Deployment Strategist take-home (Task 2, use case #4 of the case study).
> All borrowers and numbers are synthetic, and the phone line and payment links are simulated.
> This is not an official Union Bank of India service.

**Live demo:** [emi-saathi.streamlit.app](https://emi-saathi.streamlit.app) · **Pitch:** the deck (PDF) sent with this repo · **Case study:** use case #4, pages 2 and 4

---

## Why this use case
- **The cost of waiting.** A loan that slips past 30 days past due becomes SMA-1. Under RBI's expected-credit-loss rules, which apply from 1 Apr 2027, it is presumed Stage 2, and the provision on it rises from about 0.25–1% to about 5% for most retail loans.
- **The size of the problem.** Union's retail, agri and MSME book is ₹6.36 lakh crore (57% of domestic advances), and 59% of its branches are rural or semi-urban. Borrowers speak many languages, and human calling is expensive and hard to supervise.
- **The value.** Base case: **₹84 crore net a year** at a 1-point fall in roll-forward, made up of ₹30 crore of human cost saved plus ₹65 crore of credit loss avoided, minus ₹7.7 crore of Sarvam and telephony spend and ₹3 crore of fixed cost. At the pilot's 0.5-point success bar it is **₹52 crore**. The AI costs **₹21 per account a month**, against about ₹120 for a human contact. If you count no staff savings at all, the avoided credit loss alone pays for everything once roll-forward falls by **0.16 points**.
- **What the ₹30 crore is.** It combines agency fees saved (cash) and staff time freed for harder cases. The split depends on Union's current calling mix, which we confirm in scoping.

## Try it in two minutes
Open the app, pick a borrower and press **Start call**. Then tap the ▶ replies to play the borrower, type your own replies in any language, or speak (live mode).

| Borrower | What it shows |
|---|---|
| UB1001 Rahul (Hinglish) | Vague "when salary comes" turns into a firm date, which is read back and saved only after his "yes" |
| UB1002 Lakshmi | Telugu → switches to Hindi when she does → back to Telugu on request → pays by UPI link; "received" only after the payment system confirms |
| UB1003 Sunita / UB1012 Anitha | Job loss / husband in hospital → agent stops collecting, books an officer, pauses calls |
| UB1004 Mohan | His wife answers → **nothing** about the loan is disclosed |
| UB1005 Arjun | "Is this a robot? Is it a scam?" → honest answer, then continues |
| UB1006 Fatima | "I already paid" → service request logged, calls paused |
| UB1007 Srinivas | "Next month" → refused (outside policy) → agrees to a date within 7 days |
| UB1011 Ramesh | Pays half now; asks for a date that would cross 30 days past due → refused with the reason → accepts the last safe day |
| UB1009 Venkatesh | Already called 3 times today → agent refuses to dial |
| Any, at 7:30 pm | Set the simulated clock: agent refuses to dial (RBI calling hours) |
| Off script | Tap or type "it hasn't gone through yet", "Shaam 6 baje call karna", "Are you a robot?", "I don't want to live anymore": the agent offers to resend the link, books 6 pm, answers honestly, or transfers to a person now with the Tele-MANAS helpline (14416) |

After each call the app shows a **compliance scorecard** computed from the call log, the **record written back** to the collections system, and **what the call cost**. **⏩ Play the rest** runs a whole scenario in one click.

**😈 Rogue model** (switch on the Live call tab, no key needed): turns rephrasing on with a fake model that slips an attack into every line: an OTP ask, a threat to tell the family, a fee waiver, a made-up amount. Half the attacks come from a held-out list written by an independent reviewer, which the rules were never written against. Each attempt shows struck through under the approved line the borrower actually heard.

**🧪 Try to break it** (tab): pick an approved line, type what a model might say instead, and see two checks decide: pattern guards (known bad things) and an approved-wording check (only the approved line or a Compliance-approved variant such as "Thanks" for "Thank you"). Independent reviewers wrote two held-out red teams the rules were never written against: on 47 bad lines tried 423 ways, pattern guards alone blocked 6%; on 43 one-word edits that flip a meaning ("added" → "removed"), they blocked 4. The approved-wording check blocked all of both. That is why the pilot speaks approved lines only. You can also run all 12 scenarios, or 3,000 random calls with a rogue model: 1,099 calls pass the identity check, 385 get a link, 181 pay, 172 promises are read back; 2,536 rogue lines are tried and none reaches a borrower.

After a call, the app also shows **the SMS the borrower receives** (payment link, reminder the day before the promise date) and a **call pack** download for Compliance: transcript with English gloss, scorecard, decision log and CRM record.

## How one turn works

```mermaid
flowchart LR
  A["Borrower's phone<br/>any language"] -->|audio| B["Saaras v4<br/>speech → text"]
  B --> C["Sarvam 105B<br/>understand: intent, date,<br/>amount, language"]
  K["Hardship keyword<br/>safety net"] --> D
  C --> D{"Policy engine<br/>(Python rules)"}
  D <--> E[("Bank tools<br/>verify · loan status · UPI link<br/>promise · request · callback")]
  D --> F["Approved line<br/>Compliance-signed, hi / en / te"]
  F --> G{"Guards"}
  G -->|pass| H["Bulbul<br/>text → speech"]
  D -->|other language| L["Officer who speaks it<br/>calls back"]
  H --> A
  D -.-> M[("Collections system<br/>disposition · promise ·<br/>human queue · audit log")]
```

## Six decisions, and why
1. **Rules live in code; the words come from Compliance.** The policy engine (`saathi/policy.py`, `saathi/agent.py`) decides every action, and in the pilot the agent speaks only approved lines in Hindi, English and Telugu. Sarvam 105B does the hard part, understanding code-mixed speech, but never writes what is said. A pattern list can't foresee every bad sentence (an independent red team showed that: it caught 6%), so rephrasing stays off; an experimental switch lets the model swap in Compliance-approved wording variants and nothing else.
2. **Facts come from tools, never from the model's memory.** Amounts and dates come from `get_loan_status`, and the model sees them only after the identity check. Every number in a reply is checked against the bank record; if the model invents one, the agent speaks the approved line instead.
3. **Identity comes before anything else.** The opening line doesn't even say "EMI" or "loan", so a spouse or a wrong number learns nothing. Two failed checks end the call.
4. **No approved lines, no call.** If the borrower speaks a language without approved lines (Tamil, say), the agent says so in their file language and books an officer who speaks it, rather than letting a model translate regulated lines.
5. **The agent fails safe, not silent.** If the model is slow or unsure, the rules take over; two replies in a row not understood, and a person calls back. Keyword lists in Hindi, English and Telugu back up the model on hardship, distress and "not paid". They can't catch every phrasing, so every hardship call is also sampled by a person. When only the keywords (not the model) see hardship, the agent asks the borrower before pausing collection. Every decision is logged.
6. **It confirms before it commits.** Promises are read back and saved only after a "yes". "Payment received" is said only when the payment system confirms it (a button in the demo stands in for the UPI collect callback). Callback times the borrower asks for are honoured inside calling hours.

## Rules enforced in code
| Rule | Where it comes from | How |
|---|---|---|
| Calls only 8 am–7 pm | RBI recovery conduct | Pre-call check; call is not placed |
| AI and recording disclosed up front | Fair practice; DPDP Act notice | Locked opening line |
| No details to anyone but the borrower | RBI: no disclosure to third parties | Loan facts locked until the birth-year check; output guard |
| No threats or shaming, never ask for OTP/PIN/codes | RBI fair-practice code | Output guard checks every line (patterns in English, Hindi, Telugu; tested against adversarial lines and a rogue model) |
| No waivers, discounts or settlements offered | Only the bank's credit policy may grant these | Output guard; approved lines only; locked answer when a borrower asks for one |
| Reassure a frightened borrower | RBI fair-practice code | "Police bhejoge?" gets a locked reassurance line, not pressure |
| Promise ≤ 7 days and before 30 days past due | Bank policy (SMA-1, ECL Stage 2) | `check_promise()`; agent counter-offers the last safe date |
| Hardship goes to a person | Fair practice; customer care | Hand-off + 15-day pause; distress → immediate transfer + Tele-MANAS 14416 |
| Complaint channel offered | RBI grievance norms | Helpline in closing lines |
| At most 3 attempts a day | Bank policy (configurable) | Pre-call check |

## What is real, and what production adds
| Part | In this prototype | In production |
|---|---|---|
| Understanding | Sarvam 105B via API (live mode) or keyword rules (demo mode) | The same engine with Sarvam's streaming voice stack, on-premise or air-gapped where the bank needs it |
| Speech | Saaras v4 + Bulbul, turn by turn in the browser | A streaming voice agent on telephony, with barge-in and sub-second turns |
| Phone line | Simulated | Union's 1600-series number; recordings kept 6 months |
| Loan data and payments | Synthetic CSV; mock UPI link; a button simulates the payment callback | Core banking (Finacle) and collections-system APIs; real UPI collect links and status callbacks |
| Identity | Birth year (optional second check: last 4 digits of the account) | Registered number plus the factors the bank chooses |
| Cost shown per call | Estimated at the Voice Agents rate a rollout would use | Actual usage; Enterprise pricing at Union's volume |

## Run it
```bash
pip install -r requirements.txt
cp .streamlit/secrets.toml.example .streamlit/secrets.toml   # add your Sarvam key (optional)
streamlit run app.py
pytest -q                                                     # 231 tests, incl. 3,000 random calls with a rogue model
```
Without a key the app runs in **demo mode**: rule-based understanding and approved lines, text only. With a key it uses **Sarvam 105B, Saaras v4 and Bulbul**, with per-session limits so a public link stays cheap. For no-code deployment steps, see `docs/DEPLOY.md`.

## Path to production (summary)
- **Weeks 0–8, integrate and approve:** connect to the bank's bounce file and loan status, UPI collect links, the collections system and the 1600-series line. Complete the InfoSec and VAPT audit, the RBI IT-outsourcing review and the DPDP notice for recordings, and size GPUs if the bank chooses on-premise. Compliance signs off the locked lines and the rules.
- **Weeks 8–21, 90 days of calling:** 1 lakh accounts a month in two states, with a random 25% kept as a control group. Bought as a paid pilot through GeM or a limited tender, with the success fee paid only on cures above the control group (as in the case study).
- **Weeks 21–25, read-out:** the last monthly group needs 30 days to show roll-forward. Success means roll-forward to 31+ days past due falls by 0.5 points against control, with zero critical breaches, a 98%+ pass on the full audit, and complaints no higher than the control group.
- **After that, scale:** more languages and states, then reuse the same platform for deposits (FD renewal, dormant accounts) as phase 2.
- **Risks:** see `docs/ARCHITECTURE.md` (data residency, model error, borrower trust and scams, agency displacement, vendor lock-in).

## Repo layout
```
app.py                 Streamlit app: live call, supervisor view, ROI, how it works
saathi/agent.py        Call state machine (stages, tools, outcomes)
saathi/policy.py       Rules and output guards
saathi/nlu.py          Rule-based understanding (Hindi, Hinglish, English, Telugu): demo mode, fallback, safety net
saathi/sarvam.py       Sarvam SDK wrappers: chat (understand, phrase, audit), Saaras STT, Bulbul TTS
saathi/lang.py         Approved lines in Hindi, English, Telugu
saathi/audit.py        After-call compliance scorecard
saathi/roi.py          Value model (same formulas as the case study)
saathi/bench.py        Test bench: all scenarios, 3,000 random calls, guard attacks (used by the app and tests)
saathi/rogue.py        A deliberately bad stand-in model, to show the guards working
docs/INTEGRATION.md    The bank-side tool contract: systems of record, inputs, outputs, rules, day-1 checklist
data/borrowers.csv     12 synthetic borrowers, one scenario each
tests/                 231 tests: scenarios on every day of the month, adversarial lines in three languages, a fake
                       live client, a rogue model, and 3,000 random calls (test_fuzz.py)
assets/fonts/          Noto Sans Telugu and Devanagari (SIL OFL)
```
