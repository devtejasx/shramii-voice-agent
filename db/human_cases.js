// Cases sent to a human in the latest run (a full day or a single call):  mongosh "mongodb://127.0.0.1:27018/homefix" db/human_cases.js
const last = db.decision_logs.findOne({}, {}, { sort: { saved_at: -1 } });
printjson(db.decision_logs.find(
  { run_id: last.run_id, sent_to_human: true },
  { _id: 0, customer_id: 1, decision: 1, human_cases: 1, human_answer: 1 }
).sort({ customer_id: 1 }).toArray());
