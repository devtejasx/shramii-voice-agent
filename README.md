# HomeFix voice agent

AI/ML intern assignment for Shramii, by Tejas Nagmote.

A home appliance repair service has 10 visits tomorrow, 3 technicians and 4 people on a waiting list. This project calls every customer, collects the visit details in Hindi or English, answers questions from a FAQ, and builds a schedule in which every decision has a one-line reason. All data is made up.

- **Live demo:** [homefix-voice-agent.vercel.app](https://homefix-voice-agent.vercel.app) (it runs [without the model and the databases](#the-online-version))
- **Results for the 8 test cases:** [output/test_cases.md](output/test_cases.md)
- Result of a full day: [output/schedule.md](output/schedule.md) and [output/result.json](output/result.json)
- Flow diagram: [docs/graph.svg](docs/graph.svg), also shown below
- Integration design, one page: [docs/integration_design.pdf](docs/integration_design.pdf)
- 10 training samples: [data/training_samples.jsonl](data/training_samples.jsonl)
- LangSmith traces: [successful run](https://smith.langchain.com/public/b18a2d55-02ad-4b91-8560-8361948b7b44/r), [failed run](https://smith.langchain.com/public/e55a6147-55c7-4004-b33f-336da6bce6d9/r) (the model server could not be reached)

## How it works

![The LangGraph graph: three agents, the FAQ agent and the human handoff](docs/graph.svg)

| Part | File | What it does |
|---|---|---|
| Graph and state | [graph.py](voice_agent/graph.py) | Connects the agents with LangGraph |
| Calling agent | [calling.py](voice_agent/calling.py) | Plays the menu, reads the key, tries twice |
| Detail agent | [detail.py](voice_agent/detail.py) | Free text to JSON with LangChain structured output, asks again only for what is missing |
| FAQ agent | [rag.py](voice_agent/rag.py) | Finds passages, answers from them, or passes the question to a human |
| Decision agent | [decision.py](voice_agent/decision.py) | Builds the schedule, offers free slots, lists cases for a human |
| Speech | [speech.py](voice_agent/speech.py), [voice/](voice) | Writes names, numbers, times and prices the way they are spoken, and records the agent's sentences |
| Databases | [databases.py](voice_agent/databases.py), [schema.sql](db/schema.sql) | Reads the day from PostgreSQL, saves the results to PostgreSQL and MongoDB |
| Test cases | [testcases.py](voice_agent/testcases.py), [test_cases.json](data/test_cases.json) | Runs the 8 cases from the assignment |

The graph stops at `interrupt()` each time it needs a customer or a dispatcher. The answer can come from the script, the terminal or the browser page, so all three use the same graph.

## Which data goes in which database

| Database | Data | Why it belongs there |
|---|---|---|
| PostgreSQL | customers, visits, technicians and their hours, waiting list | Fixed columns that point to each other. Foreign keys stop a visit for an unknown customer or outside a technician's hours. |
| PostgreSQL | call responses | Every row has the same few columns, and we count and filter them, for example all "no answer" rows. |
| PostgreSQL | state of running calls (LangGraph checkpoints) | LangGraph saves every step, so a call goes on from the same point after a restart. A step must be saved completely or not at all. |
| PostgreSQL | final schedule | It must never be half saved or double-booked. It needs transactions and a primary key. |
| MongoDB | call transcripts | A list of lines with a different length for each call, always read as one whole. |
| MongoDB | extracted JSON | The fields change when the prompt changes. A new field needs no table change. |
| MongoDB | agent decision logs | Each has a different mix of reasons, human cases and dispatcher notes. |

**The same technician slot cannot be booked twice.** The primary key of `schedule` is `(service_date, technician_id, slot)`, so PostgreSQL refuses a second booking even if the code has a bug. The new schedule is saved in one transaction, so if one row is refused, the old schedule stays. [test_databases.py](tests/test_databases.py) proves this.

The two queries for the demo are [tomorrow's schedule by technician](db/tomorrow_schedule.sql) (SQL) and [cases sent to a human](db/human_cases.js) (MongoDB). `python -m voice_agent.databases report` runs both and shows one saved document.

## Run it

You need Python 3.12, [Ollama](https://ollama.com), and Docker for the two databases. No paid API is used.

```
docker compose up -d                  # PostgreSQL on 5433, MongoDB on 27018
ollama pull qwen2.5:7b
ollama pull all-minilm
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python -m voice_agent.databases       # create the tables and load the mock data

python -m voice_agent simulate        # a full day with scripted customers
python -m voice_agent.testcases       # the 8 test cases
python -m voice_agent.databases report
python -m voice_agent call B01        # you play the customer in the terminal
python -m voice_agent.web             # phone in the browser, http://localhost:5055
pytest                                # quick, needs no model
```

The browser page can speak and listen through Chrome. Tap a customer to answer the call yourself, or press **Play script** to watch the whole run. For traces, copy `.env.example` to `.env`, add a LangSmith key and run `python -m voice_agent.traces`. Without Docker, set `POSTGRES_URL` and `MONGO_URL` in `.env` to your own servers.

## The online version

A free web host cannot run a 7B model, so the public page is a demo of the same graph and the same screens, with two differences:

- **No model runs there.** Every scripted reply gets the answer that `qwen2.5:7b` gave on my laptop ([online/recorded.json](online/recorded.json), made with `python -m online.record`). Other words are read by phrase rules in [online/reader.py](online/reader.py). On 18 new replies the rules read 15 fully right the first time ([evals/replies_online.json](evals/replies_online.json)). I then fixed the other three. Later I wrote 44 harder replies, and the rules read only 20 of them fully right. I fixed the rules with [24 of those](evals/replies_online_new.json) and kept [the other 20](evals/replies_online_blind.json) aside: these went from 9 to 19 right. "After 4" and "half past four" are still not understood, so the agent asks for the time again.
- **No databases.** Nothing a visitor types is saved. Vercel Web Analytics only counts page visits.

The checks for danger, time and "do not call me" are the same code. To judge the language part, please use the laptop version.

## The voice

Browsers read "₹299", "9 से 11" or an English name inside a Hindi sentence badly, and Windows has no Hindi voice at all. So:

- [speech.py](voice_agent/speech.py) turns `कल सुबह 9 से 11 बजे` into `कल सुबह नौ से ग्यारह बजे`, `₹2,499` into words, and names into Hindi letters.
- The fixed sentences are recorded clips in `web/audio`, made once with the open voice model [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) (Apache 2.0). [voice/record.py](voice/record.py) makes them again and lists the words I had to correct by hand.
- I let speech recognisers for Hindi and for Indian English listen to several voices, and took `hf_beta` for Hindi and `af_bella` for English, the only voice that said "HomeFix" clearly every time. They also showed me lines to rephrase: "HomeFix से" was hard to understand, and "HomeFix की तरफ़ से" is not.
- In Edge the page uses Microsoft's natural Indian voices. A sentence without a clip, such as a free answer from the model, is read by the best voice the browser has.

## Choices I made

- **The model reads language, code makes decisions.** Key presses and scheduling use plain rules. A slot can never be booked twice and every reason is true, because the reason comes from the rule that fired.
- **A waiting customer is also called before a technician is sent.** Otherwise a filled slot could still be a locked home. If they do not answer, the next person gets the offer.
- **No answer does not free a slot.** The slot is held until the dispatcher says keep or release. If it is released, the graph goes back and offers it to the waiting list.
- **Danger is checked twice.** The model marks it, and a list of danger words in both languages catches what the model misses. The agent then gives fixed safety advice and stops asking questions.
- **A "yes" can change.** If a customer presses 1 and then says they will not be home, the visit is not confirmed any more and the slot is freed.
- **A vague time is not a time.** "After lunch, maybe" leads to one more question with the exact time slots.
- **"Do not call me again" is saved at once.** No later run dials that customer. A person decides on the visit and tells them by message.
- **FAQ answers are checked in code.** The model must name the passage it used, and every number in the answer must be in that passage. If not, the question goes to a human.
- **The model never writes Hindi to a customer.** In a test it said Saturday instead of Sunday in Hindi. So it finds and judges the FAQ entry in English, and the customer hears the checked Hindi text of that entry from [faq_hindi.json](data/faq_hindi.json).
- **If the model fails, a human gets the call** with the customer's own words. The run does not stop.

## Tests on the real model

I wrote the expected answers by hand and ran the real model (`qwen2.5:7b`) on them with `python evals/run_evals.py replies_fresh`.

| Check | Result |
|---|---|
| The 8 test cases from the assignment | [8 of 8](output/test_cases.md) |
| 8 new Hindi, Hinglish and English replies, with labels written before the run and nothing tuned on them (`replies_new`) | problem 7/8, landmark 8/8, day 8/8, time 8/8, danger 8/8, question to us 8/8 |
| 24 replies I used while improving the agent (`replies`, `replies_fresh`) | problem 23/23, landmark 23/24, day 23/24, time 24/24, danger 24/24, question to us 21/21 |
| 20 FAQ questions, 8 of them with no answer in the FAQ. I also used these while improving the agent | 12 of 12 answered from the right entry, 8 of 8 passed to a human |

These sets are small, so they show that it works, not how it would do with thousands of customers. The mistakes I know about:

- "AC se ajeeb smell aati hai" (a strange smell) was not noted as the problem, so the agent asks for it again.
- "बस स्टैंड के पीछे" became "behind the stand" and lost the word "bus".
- "Somvaar ko aana, kal hum shaadi mein ja rahe hain" was read without the day, so the agent asks for the day again.

What the tests changed:

- The model sometimes filled in a time nobody said. Code now compares the time with the words in the reply, and the agent asks again if they do not fit.
- It missed questions in Hindi, and once took the name of the appliance for the problem. Code now checks both.
- It read "come on Monday, tomorrow we are at a wedding" as a cancelled visit. A reply that names another day can no longer cancel the visit.
- It answered "No" to questions that the FAQ does not cover. An answer must now use the words of the FAQ entry.

## Limits

- It is a simulation. No real phone call is made.
- On a laptop without a GPU, one reply takes about 15 to 30 seconds. A real call needs a hosted or GPU model.
- In the simulation the dispatcher decides after the calls end. The browser page shows a danger alert at once, and the integration design sends it by phone.
