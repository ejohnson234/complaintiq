CREATE TABLE IF NOT EXISTS snapshots (
 id text primary key, manifest jsonb not null, loaded timestamptz default now(),
 active boolean not null default false
);
CREATE UNIQUE INDEX IF NOT EXISTS one_active ON snapshots(active) WHERE active;
CREATE TABLE IF NOT EXISTS complaints (
 snapshot text references snapshots, complaint_id bigint check(complaint_id>0),
 received date not null, raw_product text not null, product text not null,
 issue text not null, company text, state text, timely boolean,
 primary key(snapshot,complaint_id)
);
CREATE INDEX IF NOT EXISTS trend ON complaints(snapshot,product,received);
CREATE INDEX IF NOT EXISTS issues ON complaints(snapshot,issue);

-- Locate bad records in the private source without exposing raw text.
CREATE TABLE IF NOT EXISTS quarantine (
 snapshot text REFERENCES snapshots,
 record_number bigint CHECK(record_number>0),
 disposition text NOT NULL CHECK(disposition IN ('duplicate','rejected')),
 PRIMARY KEY(snapshot,record_number)
);
