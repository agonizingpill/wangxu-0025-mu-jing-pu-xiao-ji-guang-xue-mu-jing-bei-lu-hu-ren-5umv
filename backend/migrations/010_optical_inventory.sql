CREATE TABLE schools (
    code text PRIMARY KEY,
    lab_name text NOT NULL
);
CREATE TABLE eyepieces (
    code text PRIMARY KEY,
    school text NOT NULL REFERENCES schools(code),
    aperture_hundredths integer NOT NULL CHECK (aperture_hundredths IN (2320,3000,3050)),
    nominal_x numeric(4,1) NOT NULL CHECK (nominal_x > 0),
    sleeve_family text NOT NULL CHECK (sleeve_family IN ('plain','threaded'))
);
CREATE TABLE grid_standards (
    code text PRIMARY KEY,
    pitch_um numeric(7,3) NOT NULL CHECK (pitch_um > 0),
    trace_ref text NOT NULL UNIQUE,
    valid_from date NOT NULL,
    valid_until date NOT NULL CHECK (valid_until > valid_from)
);
