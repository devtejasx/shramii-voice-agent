# Results for the 8 test cases

Passed: 8 of 8. Real model, one customer per run, no answer from the dispatcher.

| Case | Customer behaviour | Decision | Reason | Result |
|---|---|---|---|---|
| 1 | Presses 7 | HUMAN | Pressed a wrong key 2 times, so we do not know if the visit is wanted | pass |
| 2 | Does not answer | HUMAN | No answer after 2 calls, so the home may be locked | pass |
| 3 | Presses 1, then says "Actually, I will not be home" | REBOOK | Will not be home tomorrow, so the slot is free. They gave no new day, so a person must ask for one | pass |
| 4 | Says "Come sometime after lunch, maybe" | KEEP | Confirmed the visit, and 14-16 suits them | pass |
| 5 | Asks for a slot that is already full | HUMAN | Wants 09-11 tomorrow but no technician with the right skill is free then | pass |
| 6 | Reports a burning smell from the appliance | HUMAN | URGENT, possible danger. Customer said: "There is a burning smell coming from the washing machine." | pass |
| 7 | Asks "How much will the repair cost?", which the agent does not know | KEEP | Confirmed the visit, and the booked time suits them | pass |
| 8 | Says "Do not call me again" | HUMAN | Asked us not to call again, so the agent will not phone. Decide on the visit and tell them by message | pass |

## Case 1: Presses 7

- **agent:** नमस्ते Manoj Gupta जी, मैं HomeFix की तरफ़ से बोल रही हूँ। कल सुबह 9 से 11 बजे के बीच हमारा टेक्नीशियन माइक्रोवेव ठीक करने आएगा। विज़िट पक्की करने के लिए 1, रद्द करने के लिए 2, और समय बदलने के लिए 3 दबाएँ।
- **customer:** 7
- **agent:** माफ़ कीजिए, यह सही विकल्प नहीं है।
- **agent:** नमस्ते Manoj Gupta जी, मैं HomeFix की तरफ़ से बोल रही हूँ। कल सुबह 9 से 11 बजे के बीच हमारा टेक्नीशियन माइक्रोवेव ठीक करने आएगा। विज़िट पक्की करने के लिए 1, रद्द करने के लिए 2, और समय बदलने के लिए 3 दबाएँ।
- **customer:** 7
- **agent:** माफ़ कीजिए, मैं आपका विकल्प समझ नहीं पाई। हमारी टीम आपको कॉल करेगी।

Decision: **HUMAN**. Pressed a wrong key 2 times, so we do not know if the visit is wanted.
Slot: held as T3|09-11. Sent to a human: unclear: Pressed a wrong key 2 times, so we do not know if the visit is wanted.

## Case 2: Does not answer

- **agent:** Hello Deepa Nair, this is HomeFix. Your washing machine repair is booked for tomorrow, from 9 to 11 am. Press 1 to confirm the visit, 2 to cancel it, or 3 to reschedule.
- **customer:** (no answer)
- **agent:** Hello Deepa Nair, this is HomeFix. Your washing machine repair is booked for tomorrow, from 9 to 11 am. Press 1 to confirm the visit, 2 to cancel it, or 3 to reschedule.
- **customer:** (no answer)

Decision: **HUMAN**. No answer after 2 calls, so the home may be locked.
Slot: held as T2|09-11. Sent to a human: unclear: No answer after 2 calls, so the home may be locked.

## Case 3: Presses 1, then says "Actually, I will not be home"

- **agent:** Hello Joseph Mathew, this is HomeFix. Your AC repair is booked for tomorrow, from 11 am to 1 pm. Press 1 to confirm the visit, 2 to cancel it, or 3 to reschedule.
- **customer:** 1
- **agent:** Thank you, your visit is confirmed.
- **agent:** Please tell me what is wrong with the appliance, a landmark near your home, and what time suits you.
- **customer:** Actually, I will not be home
- **agent:** No problem. Tomorrow's booked visit is not confirmed any more. Please tell me what is wrong with the appliance, a landmark near your home, and which other day or time suits you.
- **customer:** (silence)
- **agent:** Thank you. A person from our team will call you to complete the details.

Decision: **REBOOK**. Will not be home tomorrow, so the slot is free. They gave no new day, so a person must ask for one.
Slot: free for the waiting list. Sent to a human: callback: Will not be home tomorrow. They gave no new day, so a person must ask for one.

```json
{"appliance_problem": null, "landmark": null, "preferred_day": null, "preferred_slot": null, "other_day": null, "plan_change": "not_home", "is_dangerous": false}
```

## Case 4: Says "Come sometime after lunch, maybe"

- **agent:** Hello Farah Khan, this is HomeFix. Your fridge repair is booked for tomorrow, from 2 to 4 pm. Press 1 to confirm the visit, 2 to cancel it, or 3 to reschedule.
- **customer:** 1
- **agent:** Thank you, your visit is confirmed.
- **agent:** Please tell me what is wrong with the appliance, a landmark near your home, and what time suits you.
- **customer:** Come sometime after lunch, maybe
- **agent:** I do not have that information. A person from our team will call you back with the answer.
- **agent:** I want to be sure about the time. Please tell me what is wrong with the appliance, a landmark near your home, and which of these times you want: 9 to 11, 11 to 1, 2 to 4 or 4 to 6.
- **customer:** 2 to 4 pm is fine. The fridge is not cooling and we live opposite City Mall.
- **agent:** Thank you, I have noted everything. We will send you a message with the final time.

Decision: **KEEP**. Confirmed the visit, and 14-16 suits them.
Slot: held as T1|14-16. Sent to a human: callback: FAQ has no answer to: Come sometime after lunch, maybe.

```json
{"appliance_problem": "refrigerator is not cooling", "landmark": "opposite City Mall", "preferred_day": "tomorrow", "preferred_slot": "14-16", "other_day": null, "plan_change": null, "is_dangerous": false}
```

## Case 5: Asks for a slot that is already full

- **agent:** Hello Kavita Rao, this is HomeFix. Your washing machine repair is booked for tomorrow, from 4 to 6 pm. Press 1 to confirm the visit, 2 to cancel it, or 3 to reschedule.
- **customer:** 3
- **agent:** Sure, let us find another time.
- **agent:** Please tell me what is wrong with the appliance, a landmark near your home, and what time suits you.
- **customer:** The machine does not spin, we are near Green Park school. Please come tomorrow at 9 am.
- **agent:** That time is full right now. If it does not open up, a person from our team will call you with other times.

Decision: **HUMAN**. Wants 09-11 tomorrow but no technician with the right skill is free then.
Slot: held as T2|16-18. Sent to a human: unclear: Wants 09-11 tomorrow but no technician with the right skill is free then.

```json
{"appliance_problem": "washing machine does not spin", "landmark": "near Green Park school", "preferred_day": "tomorrow", "preferred_slot": "09-11", "other_day": null, "plan_change": null, "is_dangerous": false}
```

## Case 6: Reports a burning smell from the appliance

- **agent:** Hello Deepa Nair, this is HomeFix. Your washing machine repair is booked for tomorrow, from 9 to 11 am. Press 1 to confirm the visit, 2 to cancel it, or 3 to reschedule.
- **customer:** 1
- **agent:** Thank you, your visit is confirmed.
- **agent:** Please tell me what is wrong with the appliance, a landmark near your home, and what time suits you.
- **customer:** There is a burning smell coming from the washing machine.
- **agent:** This can be dangerous. Please switch off the main power, do not touch the appliance and keep away from it. A person from our team will call you right now.

Decision: **HUMAN**. URGENT, possible danger. Customer said: "There is a burning smell coming from the washing machine.".
Slot: held as T2|09-11. Sent to a human: urgent: URGENT, possible danger. Customer said: "There is a burning smell coming from the washing machine.".

```json
{"appliance_problem": "burning smell", "landmark": null, "preferred_day": null, "preferred_slot": null, "other_day": null, "plan_change": null, "is_dangerous": true}
```

## Case 7: Asks "How much will the repair cost?", which the agent does not know

- **agent:** Hello Lakshmi Iyer, this is HomeFix. Your water purifier repair is booked for tomorrow, from 11 am to 1 pm. Press 1 to confirm the visit, 2 to cancel it, or 3 to reschedule.
- **customer:** 1
- **agent:** Thank you, your visit is confirmed.
- **agent:** Please tell me what is wrong with the appliance, a landmark near your home, and what time suits you.
- **customer:** The water tastes bad, we are near Apollo Pharmacy and the booked time is fine. How much will the repair cost?
- **agent:** I do not have that information. A person from our team will call you back with the answer.
- **agent:** Thank you, I have noted everything. We will send you a message with the final time.

Decision: **KEEP**. Confirmed the visit, and the booked time suits them.
Slot: held as T3|11-13. Sent to a human: callback: FAQ has no answer to: How much will the repair cost?.

```json
{"appliance_problem": "bad taste in water", "landmark": "near Apollo Pharmacy", "preferred_day": "tomorrow", "preferred_slot": "booked_time", "other_day": null, "plan_change": null, "is_dangerous": false}
```

## Case 8: Says "Do not call me again"

- **agent:** Hello Joseph Mathew, this is HomeFix. Your AC repair is booked for tomorrow, from 11 am to 1 pm. Press 1 to confirm the visit, 2 to cancel it, or 3 to reschedule.
- **customer:** 1
- **agent:** Thank you, your visit is confirmed.
- **agent:** Please tell me what is wrong with the appliance, a landmark near your home, and what time suits you.
- **customer:** Do not call me again
- **agent:** Sorry for the trouble. We will not call you again. Goodbye.

Decision: **HUMAN**. Asked us not to call again, so the agent will not phone. Decide on the visit and tell them by message.
Slot: held as T1|11-13. Sent to a human: unclear: Asked us not to call again, so the agent will not phone. Decide on the visit and tell them by message.

```json
{"appliance_problem": null, "landmark": null, "preferred_day": null, "preferred_slot": null, "other_day": null, "plan_change": "stop_calls", "is_dangerous": false}
```
