"""Set up Qinghui's trace glass and four teaching eyepiece scan exports."""

POSITIONS = (0, 20, 40, 50, 60, 80, 100)


def seed(conn):
    conn.execute(
        """
        INSERT INTO schools(code,lab_name) VALUES ('QH-LAB','青晖学校光学社'),
              ('HS-LAB','河实中学物理准备室') ON CONFLICT (code) DO NOTHING
        """
    )
    conn.execute(
        """
        INSERT INTO eyepieces(code,school,aperture_hundredths,nominal_x,sleeve_family) VALUES
           ('QH-E10','QH-LAB',2320,10,'plain'), ('HS-E10','HS-LAB',2320,10,'plain'),
           ('HS-W30','HS-LAB',3000,10,'plain'), ('HS-DRIFT','HS-LAB',2320,10,'plain')
        ON CONFLICT (code) DO NOTHING
        """
    )
    conn.execute(
        """
        INSERT INTO grid_standards(code,pitch_um,trace_ref,valid_from,valid_until)
        VALUES ('GRID-Q15',50,'STONE-SCALE-Q15','2026-06-01','2027-01-31')
        ON CONFLICT (code) DO NOTHING
        """
    )
    with conn.cursor() as cursor:
        for lens, center in (("QH-E10", 10.01), ("HS-E10", 10.04), ("HS-W30", 10.02), ("HS-DRIFT", 10.39)):
            scan = lens + "-SCAN"
            cursor.execute(
                """
                INSERT INTO grid_scans(code,eyepiece,slide,measured_on,export_ref,recorded_by)
                VALUES (%s,%s,'GRID-Q15','2026-11-27',%s,'operator') ON CONFLICT (code) DO NOTHING
                """, (scan, lens, scan + "-grid.csv"),
            )
            cursor.executemany(
                """
                INSERT INTO grid_readings(scan,radius_hundredths,image_pitch_um) VALUES (%s,%s,%s)
                ON CONFLICT (scan,radius_hundredths) DO NOTHING
                """, [(scan, r, round(50 * (center + 0.08 * (r / 100 - 0.5) ** 2), 3)) for r in POSITIONS],
            )
