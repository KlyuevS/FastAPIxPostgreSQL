CREATE TABLE IF NOT EXISTS tasks (
    task_id SERIAL PRIMARY KEY,
    description TEXT NOT NULL,
    time TIMESTAMP NOT NULL,
    worker TEXT NOT NULL,
    lead TEXT NOT NULL
);

INSERT INTO tasks (description, time, worker, lead)
VALUES ('Test task', '2026-01-01 10:00:00', 'Sergey', 'Klyuev')
ON CONFLICT DO NOTHING;
