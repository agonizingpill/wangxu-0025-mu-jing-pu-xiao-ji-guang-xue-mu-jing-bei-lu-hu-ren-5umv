CREATE TABLE batch_reviews (
    code text PRIMARY KEY,
    reviewed_on date NOT NULL,
    scan_window_days integer NOT NULL CHECK (scan_window_days BETWEEN 1 AND 365),
    batch_systematic_difference boolean NOT NULL DEFAULT false,
    eligible_count integer NOT NULL DEFAULT 0,
    retest_count integer NOT NULL DEFAULT 0,
    rejected_count integer NOT NULL DEFAULT 0,
    result jsonb NOT NULL,
    reviewed_by text NOT NULL REFERENCES users(username),
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE batch_review_pairs (
    review text NOT NULL REFERENCES batch_reviews(code) ON DELETE CASCADE,
    pair text NOT NULL REFERENCES optical_pairs(code),
    decision text NOT NULL CHECK (decision IN ('lendable','retest_required','cannot_lend')),
    lending_eyepiece text NOT NULL REFERENCES eyepieces(code),
    maximum_difference_pct numeric(9,5) NOT NULL,
    maximum_nominal_offset_pct numeric(9,5) NOT NULL,
    reasons jsonb NOT NULL,
    PRIMARY KEY(review, pair)
);
CREATE INDEX batch_review_pairs_decision ON batch_review_pairs(review, decision);
