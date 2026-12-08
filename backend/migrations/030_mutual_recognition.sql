CREATE TABLE mutual_certificates (
    pair text PRIMARY KEY REFERENCES optical_pairs(code),
    job_id bigint NOT NULL UNIQUE REFERENCES jobs(id),
    witness_ref text NOT NULL UNIQUE,
    discrepancy_pct numeric(5,3) NOT NULL CHECK (discrepancy_pct >= 0),
    signed_by text NOT NULL REFERENCES users(username),
    signed_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE interschool_kits (
    pair text PRIMARY KEY REFERENCES mutual_certificates(pair),
    lending_eyepiece text NOT NULL REFERENCES eyepieces(code),
    crate_seal text NOT NULL UNIQUE,
    aperture_hundredths integer NOT NULL,
    packed_by text NOT NULL REFERENCES users(username),
    packed_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX kits_eyepiece ON interschool_kits(lending_eyepiece);
