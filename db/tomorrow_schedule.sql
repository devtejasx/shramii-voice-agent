-- Tomorrow's schedule by technician, from the newest day we planned. Free slots are listed too.
SELECT t.name AS technician, ts.slot, c.name AS customer, COALESCE(s.decision, 'EMPTY') AS decision, s.reason
FROM technicians t
JOIN technician_slots ts ON ts.technician_id = t.id
LEFT JOIN schedule s ON s.technician_id = t.id AND s.slot = ts.slot AND s.service_date = (SELECT MAX(service_date) FROM schedule)
LEFT JOIN customers c ON c.id = s.customer_id
ORDER BY t.name, ts.slot;
