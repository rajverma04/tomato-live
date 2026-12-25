CREATE INDEX IF NOT EXISTS offers_batch ON offers(batch_id,state);
CREATE TABLE IF NOT EXISTS dispatch_metrics(id INTEGER PRIMARY KEY AUTOINCREMENT,order_id TEXT NOT NULL,offered_at REAL NOT NULL,accepted_at REAL);
