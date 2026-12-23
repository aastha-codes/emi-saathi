# What Union Bank would connect: the integration contract

The agent never talks to core banking directly. It calls seven bank-side tools through Union's API gateway. Each tool below has the system that owns its data, its inputs and outputs, and the rule that governs it. In the prototype every tool is simulated inside `saathi/agent.py`, with the same names.

| Tool | System of record | Input | Output | Rule it serves |
|---|---|---|---|---|
| `dial` | Telephony (1600-series number) | loan id, masked phone | connected / no answer | Calls only 8 am–7 pm, at most 3 attempts a day (checked before dialling) |
| `verify_identity` | Customer master (CBS) | birth year; optional last 4 digits of the account | match / no match | Nothing about the loan is said before a match; two misses end the call |
| `get_loan_status` | Loan system (Finacle) | loan id | EMI, late fee, total due, due date, days past due | Amounts come only from here; every number spoken is checked against it |
| `send_payment_link` | UPI collect (payments switch) | loan id, amount, channel | link id, expiry | Link opens only in Union's name |
| `check_payment_status` | UPI collect callback | link id | paid / pending / failed | The agent says "received" only after **paid** |
| `record_promise_to_pay` | Collections system | loan id, date, amount, read-back flag | promise id; reminder scheduled | Date ≤ 7 days out and before 30 days past due; saved only after the borrower confirms the read-back |
| `raise_service_request` | CRM / complaints | loan id, type ("payment not reflected") | SR number | Automated calls pause until Operations resolves it |
| `flag_hardship_and_handoff`, `warm_transfer`, `schedule_callback` | Collections system + officer queues | loan id, reason, priority, time | queue item, callback slot | Hardship → officer + 15-day pause; distress → transfer now; callbacks only inside calling hours |

## Data the model sees
- **Before identity is verified:** the borrower's name and preferred language. Nothing else.
- **After:** EMI, late fee, total due, due date, days past due. No account number, PAN, Aadhaar or transaction history.
- **Never:** OTPs, PINs or passwords. The agent has no tool that could receive them.

## Events written back after each call
Disposition, promise date and amount (with the read-back flag), payment-link status, service-request number, human queue, pause-until date, language path, call minutes and cost, plus the full compliance scorecard and decision log. The record has the same shape as the one on the app's Live call tab.

## Non-functional requirements for the pilot
- **Residency:** the pilot runs in Sarvam's India region under a data agreement; production runs on-premise or in the bank's private cloud.
- **Retention:** recordings and transcripts are kept 6 months (RBI recovery directions), then deleted. Decision logs are kept for audit.
- **Latency target:** under about 1 second from the end of the borrower's speech to the start of the agent's audio. This is measured in the pilot; the prototype's turn-by-turn browser mode is slower.
- **Availability:** if a model call fails, the agent falls back to approved lines. If the gateway fails, the agent does not call.
- **Access:** tools use service accounts with least privilege; there is no write access to loan balances.

## Day-1 checklist for Union's team
1. A sample bounce file (anonymised) and the loan-status API spec.
2. UPI collect sandbox credentials and callback URL.
3. Collections-system fields for dispositions and promises.
4. Compliance owner for the locked lines in Hindi, Telugu and English.
5. 500 real recorded calls (masked) for the word-error-rate test in each language.
