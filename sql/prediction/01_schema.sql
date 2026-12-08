CREATE SCHEMA IF NOT EXISTS prediction;

CREATE TABLE IF NOT EXISTS prediction.scoring_dates (
    scoring_at timestamp PRIMARY KEY,
    split_name text NOT NULL CHECK (split_name IN ('train', 'validation', 'test')),
    config_version text NOT NULL
);
