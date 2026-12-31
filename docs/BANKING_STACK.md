# What banks run behind a chatbot, and where this demo stands

Checked on 1 January 2027 with a web search. Public sources say a lot about adoption and governance
and very little about model choice, retrieval or guardrail tooling inside Indian banks, so this
note does not claim to know those.

| Public signal | Source | Here |
| --- | --- | --- |
| Generative AI use cases under way at 86% of Indian lenders, up from 44% | [KNN on the BCG-FICCI-IBA report](https://knnindia.co.in/news/newsdetails/sectors/indian-banks-accelerate-genai-adoption-as-implementation-rises-to-86-report) | A working assistant on a mock bank |
| HDFC Bank built one shared in-house GenAI platform rather than one per team | [Business Today](https://www.businesstoday.in/technology/artificial-intelligence/story/hdfc-bank-bets-big-on-ai-with-in-house-genai-platform-neev-plans-to-transform-customer-service-lending-and-operations-542375-2026-07-11) | One guard pipeline and one gateway seam that any model plugs into |
| The RBI Governor asked for model inventories, board-approved policy, explainability and red teaming | [RBI Bulletin](https://www.rbi.org.in/ScriptS/BS_ViewBulletin.aspx?Id=24371) | Inventory and red teaming in place; the policy is an unapproved draft; refusals give a reason |
| Data localisation pushes banks toward keeping control of data | [IIBF Bank Quest](https://www.iibf.org.in/documents/BankQuest/October-December%202025/1_%20Ashwin%20Ramachandran%20Bank%20Quest%20%20Oct%20-%20Dec%202025.pdf) | Not met: prompts go to hosted models, and traces to LangSmith when switched on |

## What a real deployment would add

- Real identity (KYC, a second factor, device binding) instead of one demo login.
- Durable session and limit storage shared by several servers, not one process's memory.
- Models and traces hosted where the data is allowed to be.
- Staffed handling for complaints and held actions, with alerting on drift.
