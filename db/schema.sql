-- Facts that must be exact and must agree with each other. Run through: python -m voice_agent.databases
DROP TABLE IF EXISTS schedule, call_responses, waiting_list, visits, technician_slots, technicians, customers CASCADE;

CREATE TABLE customers (
    id           TEXT PRIMARY KEY,
    name         TEXT NOT NULL,
    phone        TEXT NOT NULL,
    language     TEXT NOT NULL CHECK (language IN ('en', 'hi')),
    do_not_call  BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE TABLE technicians (
    id      TEXT PRIMARY KEY,
    name    TEXT NOT NULL,
    skills  TEXT[] NOT NULL
);

-- The hours each technician works. A visit can only be placed in one of these rows.
CREATE TABLE technician_slots (
    technician_id  TEXT REFERENCES technicians(id),
    slot           TEXT CHECK (slot IN ('09-11', '11-13', '14-16', '16-18')),
    PRIMARY KEY (technician_id, slot)
);

-- The bookings as they were before the calls.
CREATE TABLE visits (
    customer_id    TEXT PRIMARY KEY REFERENCES customers(id),
    service_date   DATE NOT NULL,
    appliance      TEXT NOT NULL,
    technician_id  TEXT NOT NULL,
    slot           TEXT NOT NULL,
    FOREIGN KEY (technician_id, slot) REFERENCES technician_slots(technician_id, slot),
    UNIQUE (service_date, technician_id, slot)
);

CREATE TABLE waiting_list (
    customer_id   TEXT PRIMARY KEY REFERENCES customers(id),
    appliance     TEXT NOT NULL,
    days_waiting  INTEGER NOT NULL,
    can_take      TEXT[] NOT NULL
);

-- One row for every key, silence and reply.
CREATE TABLE call_responses (
    run_id       TEXT NOT NULL,
    customer_id  TEXT NOT NULL REFERENCES customers(id),
    step         TEXT NOT NULL CHECK (step IN ('menu', 'details')),
    attempt      INTEGER NOT NULL,
    raw_input    TEXT,                          -- NULL means no answer
    outcome      TEXT NOT NULL,
    saved_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (run_id, customer_id, step, attempt)
);

-- The final schedule. The primary key is what stops a technician slot from being booked twice.
CREATE TABLE schedule (
    service_date   DATE NOT NULL,
    technician_id  TEXT NOT NULL,
    slot           TEXT NOT NULL,
    customer_id    TEXT NOT NULL REFERENCES customers(id),
    decision       TEXT NOT NULL,
    reason         TEXT NOT NULL,
    run_id         TEXT NOT NULL,
    PRIMARY KEY (service_date, technician_id, slot),
    UNIQUE (service_date, customer_id),
    FOREIGN KEY (technician_id, slot) REFERENCES technician_slots(technician_id, slot)
);
