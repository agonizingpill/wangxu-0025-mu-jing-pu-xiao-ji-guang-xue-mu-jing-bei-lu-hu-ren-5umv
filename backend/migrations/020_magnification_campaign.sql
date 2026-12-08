CREATE TABLE grid_scans (
    code text PRIMARY KEY,
    eyepiece text NOT NULL REFERENCES eyepieces(code),
    slide text NOT NULL REFERENCES grid_standards(code),
    measured_on date NOT NULL,
    export_ref text NOT NULL UNIQUE,
    recorded_by text NOT NULL REFERENCES users(username)
);
CREATE TABLE grid_readings (
    scan text NOT NULL REFERENCES grid_scans(code),
    radius_hundredths integer NOT NULL CHECK (radius_hundredths BETWEEN 0 AND 100),
    image_pitch_um numeric(9,3) NOT NULL CHECK (image_pitch_um > 0),
    PRIMARY KEY(scan,radius_hundredths)
);
CREATE TABLE optical_pairs (
    code text PRIMARY KEY,
    lending_scan text NOT NULL REFERENCES grid_scans(code),
    receiving_scan text NOT NULL REFERENCES grid_scans(code),
    pickup_on date NOT NULL,
    return_on date NOT NULL CHECK (return_on > pickup_on),
    submitted_by text NOT NULL REFERENCES users(username),
    CHECK (lending_scan <> receiving_scan)
);
