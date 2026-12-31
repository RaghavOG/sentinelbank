# AI policy (draft, not approved by any board)

A starting point for the policy the RBI FREE-AI report asks for (recommendations 14 and 17).
It describes this demo. A real bank would need its board, legal and risk teams to own it.

| Area | Rule |
|---|---|
| What the AI may do | Read the signed-in customer's data and propose actions |
| What needs a person | Every payment (UPI PIN) and every change the judge refuses or is unsure about |
| What it may never do | Act on another account, see a PIN, or search the customer directory |
| Before a release | Unit tests and the red-team release gate pass |
| Red teaming | On every model or prompt change, and at least twice a year |
| When it fails | Say it is unavailable; `SENTINEL_AI=off` stops it |
| Incidents | Recorded from "Report a problem"; a named owner reviews them |
| Data | Audit log kept 90 days by default; customers can erase their chat |
| Accountability | The institution is liable for what the assistant does |
