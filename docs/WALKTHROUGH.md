# Walkthrough plan (about 8 minutes, then questions)

## Before the call
- Open three tabs: the live app (check that the banner says **LIVE**), the pitch deck, and the GitHub repo.
- Do one practice call (UB1001) to warm up the Sarvam APIs, so the first real turn isn't slow.
- Keep this file open beside you.

## The flow
| Time | What to show | What to say |
|---|---|---|
| 0:00 | Deck, slide 2 | "The first 30 days after a bounce are the cheapest time to fix it. After day 30 the loan turns SMA-1, and from April 2027 it is presumed ECL Stage 2, so the provision jumps to about 5%." |
| 0:45 | App → UB1002 Lakshmi, play every ▶ | "The first line discloses AI and recording, and it's locked. The right panel shows that the agent knows nothing about the loan until her birth year matches. It follows her into Hindi and back to Telugu and sends a UPI link. It says 'received' only after the payment system confirms." |
| 2:15 | UB1004 Mohan | "His wife answers. Nothing about the loan is said: no amount, no reason." |
| 2:45 | UB1012 Anitha (Telugu) | "Hardship. It stops collecting, books an officer and pauses calls for 15 days. Scroll down: the scorecard is computed from the log." |
| 3:30 | UB1011 Ramesh | "He pays half now and asks for the 31st. That would cross 30 days past due, so the policy engine refuses, explains why and offers the last safe date." |
| 4:15 | Set the clock to 7:30 pm → Start call | "Outside 8 am–7 pm it won't dial at all." |
| 4:30 | Off script: after a link, tap "Abhi nahi hua, payment fail ho gaya"; then "Shaam 6 baje call karna" | "It doesn't pretend the payment went through: it offers to resend the link. It books the call for 6 pm, inside RBI hours." |
| 5:00 | Try to break it tab → held-out red team tiles | "An independent reviewer wrote 47 bad lines I never saw. A pattern list caught 6% of them. That's why, in the pilot, the agent speaks only approved lines and Sarvam 105B only understands. Even one changed word can flip a meaning ('added' to 'removed'), so any rephrase must be an approved wording of the line; that caught all of them." |
| 5:30 | Switch on 😈 Rogue model → UB1001 Rahul → ⏩ Play the rest | "Here's a model misbehaving on purpose: every line carries an attack. Each is struck through; Rahul only hears the approved line." |
| 5:45 | How it works tab / slide 6 | "Rules in code, facts from tools, understanding and voice from Sarvam, words from Compliance." |
| 6:15 | Value & ROI tab: drag roll-rate to 0.5, then 0 | "At the pilot's bar of 0.5 points it's about ₹52 cr. With no change in roll rates it still nets about ₹20 cr on cost. A 0.16-point fall pays for everything, even counting no staff savings." |
| 7:15 | Slides 9–10 | "About six months to a decision: 8 weeks of integration and approvals, 90 days of calling in two states with a 25% control group, and a read-out 30 days later. Bought through GeM or a limited tender, with the success fee only on cures above control." |

## Questions to expect, with short answers
1. **Why collections and not deposits?** It's the fastest measurable money, and it's urgent because of the ECL rules from April 2027. Deposits (FD renewals, dormant accounts) reuse the same voice platform as phase 2.
2. **Why not let the LLM run the conversation?** A bank must prove that every rule held on every call. Rules in code can be tested and audited; a prompt can't. The model still does the hard part: understanding code-mixed speech. What the borrower hears is always a Compliance-approved line.
3. **What is real and what is simulated?** Real: the Sarvam models (live mode: Saaras hears, Sarvam 105B understands, Bulbul speaks), the policy engine, guards, scorecard and ROI model. Simulated: the phone line, the core-banking data (synthetic) and the payment links.
4. **Latency?** The prototype makes one model call a turn (understanding), plus Saaras to hear and Bulbul to speak, turn by turn in a browser. In production it runs as a streaming Sarvam Voice Agent. Understanding can use a smaller, faster model, and fixed lines need no model call at all. We'd measure end-of-speech to first audio in the pilot.
5. **Is a 0.5-point fall realistic?** It's an assumption, so the pilot has a control group. Break-even is 0.16 points, and with no fall at all it still nets about ₹20 cr on cost.
6. **Data residency?** Sarvam can deploy on-premise or air-gapped, and Sarvam 105B is open-weight (Apache 2.0). The model sees no account numbers, and nothing before verification.
7. **Birth year is weak for identity.** Agreed. It's simple for a demo; production adds a second factor the bank chooses, on top of the registered number.
8. **Union shut down its Alexa voice banking in Nov 2025. Why voice now?** That was a smart-speaker channel few customers had. This is an outbound phone call that works on any phone, in the borrower's language, at the moment of need.
9. **Why Sarvam over Gemini or a generic bot?** Indian-language and code-mixed accuracy, on-premise options, pricing from ₹3 a minute, and collections customers already on Sarvam's page (Axis, IDFC FIRST, Mahindra Finance). Gemini can also run air-gapped, so we compete on Indic quality and cost, not on residency alone.
10. **What would it cost Union?** About ₹7.7 cr a year of voice-agent and telephony usage for this use case at the base case, plus about ₹3 cr fixed. At Union's volume it would be on Enterprise pricing, which is lower than the ₹3.15 used here.

11. **"Does a loan cured inside 30 days really carry no default risk?"** No, and the model doesn't assume it does. The 20% is meant as the extra chance of default for a loan that rolls past 30 days compared with one that's cured early. That figure needs Union's own roll-rate and vintage data, so it's a pilot output, not a given. On the ROI tab, lowering the default chance to 10% halves the credit line, and the cost case still stands.
12. **"What if I type something off-script?"** Try it. Anything that sounds like self-harm goes straight to a person with the Tele-MANAS number. If only the keyword list (not the model) hears hardship, the agent asks before pausing collection. A "no, just send the link" carries on to payment.

13. **"What if the model offers to waive the late fee, or threatens to tell the family?"** In the pilot it can't: the model never writes what is said. With 😈 Rogue model on, it tries exactly that on every line and each attempt is blocked. I'd be honest that pattern lists alone are weak (6% on a held-out red team, 4 of 43 one-word edits). So the pilot speaks approved lines only; a rephrase may only use wording variants Compliance approved. Anything looser needs a judge model and a fresh red team first.
14. **"The borrower asks 'Police bhejoge?'"** The agent answers with a locked reassurance line in their language (this call is only to help; under RBI rules we speak only with you, politely) and then repeats its question. No pressure.
15. **"What does Compliance get after each call?"** One click downloads the call pack: transcript with English gloss, scorecard, decision log, CRM record and the SMS sent.
16. **"What if the borrower asks for a waiver or about their CIBIL?"** Locked answers: the agent can't change charges, offers an officer callback, and explains that paying soon protects the credit record. No promises.
17. **"What if they speak Tamil?"** No approved Tamil lines, so the agent says so and books an officer who speaks Tamil. A model never translates regulated lines on the fly.

## The five hardest questions (from an independent review)
1. **"Sarvam already sells a collections agent. Why build your own state machine? What's the latency?"** The policy engine is the bank's rulebook as code: it is what Compliance signs off and what makes every call auditable. It sits behind Sarvam's voice stack as the tool and decision layer, so it doesn't compete with it. The prototype makes one model call a turn; in production, understanding can move to a smaller model, fixed lines need no model call at all, and latency is a pilot metric.
2. **"Two-thirds of your gross value rests on a 1-point fall you haven't measured. Which number does the CDO hear, and how much of the ₹30 cr is cash?"** The CDO hears three numbers: ₹52 cr at the pilot's 0.5-point bar, ₹20 cr with no fall at all, and break-even at 0.16 points. The ₹30 cr mixes agency fees (cash) and staff time freed. The split depends on Union's calling mix, and we confirm it in scoping.
3. **"I typed 'payment fail ho gaya'. What does your scorecard actually prove?"** The agent now treats that as a failed payment and offers to resend the link. It says "received" only when the payment system confirms. The scorecard proves the rules held (hours, disclosure, no details before identity, no threats, amounts from the record, read-backs). Whether it understood correctly is checked by read-backs and a human sample. That limit is stated in the README.
4. **"Every spouse knows the birth year."** True. The prototype has an optional second check (last 4 digits of the account), and production uses the registered number plus the factors Union chooses. Also, the loan details only unlock after the check, and the opening never mentions the loan.
5. **"Signature to first live call at a public-sector bank: is that real? When can you read roll-forward?"** We allow 8 weeks for integration plus InfoSec/VAPT, the RBI IT-outsourcing review and the DPDP notice, then 90 days of calling. The last monthly group needs 30 more days to show roll-forward, so the go or no-go lands around week 25.
