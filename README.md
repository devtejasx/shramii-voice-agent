# HomeFix voice agent

AI/ML intern assignment for Shramii, by Tejas Nagmote.

A home appliance repair service has 10 visits tomorrow, 3 technicians and 4 people on a waiting list. This project calls every customer, collects the visit details in Hindi or English, answers questions from a FAQ, and builds a schedule in which every decision has a one-line reason. All data is made up.

- Result of a full run: [output/schedule.md](output/schedule.md) and [output/result.json](output/result.json)
- Integration design, one page: [docs/integration_design.pdf](docs/integration_design.pdf)
- LangSmith traces: successful run: `ADD LINK`, failed run: `ADD LINK`

## How it works

```mermaid
flowchart LR
  S([start]) --> N[next customer]
  N -->|someone to call| C[1. calling agent]
  C -->|no answer or wrong key, first time| C
  C -->|cancelled, or second failure| N
  C -->|confirm or reschedule| D[2. detail agent]
  D -->|something is missing| D
  D -->|customer asked a question| F[FAQ agent, RAG]
  F --> N
  F -->|details still missing| D
  D -->|complete, unclear or danger| N
  N -->|nobody left| P[3. decision agent]
  P -->|slot offered to a waiting customer| N
  P -->|open cases| H[human handoff]
  H --> P
  P -->|done| E([finish])
```

| Part | File | What it does |
|---|---|---|
| Graph and state | [graph.py](voice_agent/graph.py) | Connects the agents with LangGraph |
| Calling agent | [calling.py](voice_agent/calling.py) | Plays the menu, reads the key, tries twice |
| Detail agent | [detail.py](voice_agent/detail.py) | Free text to JSON with LangChain structured output, asks again only for what is missing |
| FAQ agent | [rag.py](voice_agent/rag.py) | Finds passages, answers from them, or passes the question to a human |
| Decision agent | [decision.py](voice_agent/decision.py) | Builds the schedule, offers free slots, lists cases for a human |
| Saved responses | [store.py](voice_agent/store.py) | One SQLite row for every key, silence and reply |

The graph stops at `interrupt()` each time it needs a customer or a dispatcher. The answer can come from the script, the terminal or the browser page, so all three use the same graph.

## Run it

You need Python 3.12 and [Ollama](https://ollama.com). No paid API is used.

```
ollama pull qwen2.5:7b
ollama pull all-minilm
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt

python -m voice_agent simulate        # all calls, with scripted customers
python -m voice_agent call B01        # you play the customer in the terminal
python -m voice_agent.web             # phone in the browser, http://localhost:5055
pytest                                # quick, needs no model
```

The browser page can speak and listen through Chrome. For traces, copy `.env.example` to `.env`, add a LangSmith key and run `python -m voice_agent.traces`.

## Choices I made

- **The model reads language, code makes decisions.** Key presses and scheduling use plain rules. A slot can never be booked twice and every reason is true, because the reason comes from the rule that fired.
- **A waiting customer is also called before a technician is sent.** Otherwise a filled slot could still be a locked home. If they do not answer, the next person gets the offer.
- **No answer does not free a slot.** The slot is held until the dispatcher says keep or release. If it is released, the graph goes back and offers it to the waiting list.
- **Danger is checked twice.** The model marks it, and a list of danger words in both languages catches what the model misses. The agent then gives fixed safety advice and stops asking questions.
- **FAQ answers are checked in code.** The model must name the passage it used, and every number in the answer must be in that passage. If not, the question goes to a human.
- **If the model fails, a human gets the call** with the customer's own words. The run does not stop.

## Tests on the real model

I wrote the expected answers by hand and ran the real model (`qwen2.5:7b`) on them with `python evals/run_evals.py replies_fresh`.

| Check | Result |
|---|---|
| 8 new Hindi, Hinglish and English replies, not used while improving the prompt | problem 8/8, landmark 8/8, day 8/8, time 8/8, danger 8/8, question to us 6/7 |
| 16 replies I used while improving the prompt | problem 14/15, landmark 16/16, day 15/16, time 16/16, danger 16/16, question to us 14/14 |
| 12 FAQ questions, 5 of them with no answer in the FAQ | 6 of 7 answered correctly, 5 of 5 passed to a human |

These sets are small, so they show that it works, not how it would do with thousands of customers. The mistakes I know about:

- "Kya aap UPI lete ho?" was not noticed as a question, so the customer got no answer to it.
- "Near Central Library." with no problem mentioned gave the problem "refrigerator", so the agent would not ask what is wrong.
- "Can a technician come on Sunday?" was passed to a human, although the FAQ says we are closed on Sunday.

What the tests changed: the model sometimes filled in a time nobody said, and once read "Somvaar" (Monday) as tomorrow. Code now compares the time with the words in the reply, and the agent asks again if they do not fit.

## Limits

- It is a simulation. No real phone call is made.
- On a laptop without a GPU, one reply takes about 15 to 30 seconds. A real call needs a hosted or GPU model.
- In the simulation the dispatcher decides after the calls end. The browser page shows a danger alert at once, and the integration design sends it by phone.
- LangGraph state is kept in memory. For production it would be in PostgreSQL, as shown in the design.
