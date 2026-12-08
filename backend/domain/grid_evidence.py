"""Import physical grid measurements with synthetic, non-biological standards."""
from core.errors import DomainError
from domain.inventory import standard


def record_scan(conn, batch, actor):
    grid = standard(conn, batch.slide)
    if not grid["valid_from"] <= batch.measured_on <= grid["valid_until"]:
        raise DomainError(409, "Grid trace certificate was invalid on the measurement date")
    positions = {reading.radius_hundredths for reading in batch.readings}
    if len(positions) != len(batch.readings) or min(positions) > 20 or max(positions) < 80:
        raise DomainError(409, "Grid evidence must contain distinct positions covering radii 0.2 through 0.8")
    rec = conn.execute(
        """
        INSERT INTO grid_scans(code,eyepiece,slide,measured_on,export_ref,recorded_by)
        VALUES (%s,%s,%s,%s,%s,%s) RETURNING *
        """, (batch.code, batch.eyepiece, batch.slide, batch.measured_on, batch.export_ref, actor),
    ).fetchone()
    with conn.cursor() as cursor:
        cursor.executemany(
            "INSERT INTO grid_readings(scan,radius_hundredths,image_pitch_um) VALUES (%s,%s,%s)",
            [(batch.code, point.radius_hundredths, point.image_pitch_um) for point in batch.readings],
        )
    return rec


def evidence(conn, code):
    data = conn.execute(
        """
        SELECT s.*,e.school,e.aperture_hundredths,e.nominal_x,e.sleeve_family,
               g.pitch_um,g.trace_ref,g.valid_from,g.valid_until
        FROM grid_scans s JOIN eyepieces e ON s.eyepiece=e.code
        JOIN grid_standards g ON g.code=s.slide WHERE s.code=%s
        """, (code,),
    ).fetchone()
    if data is None:
        raise DomainError(404, "Grid scan not found")
    points = conn.execute(
        "SELECT radius_hundredths,image_pitch_um FROM grid_readings WHERE scan=%s ORDER BY radius_hundredths",
        (code,),
    ).fetchall()
    return {**data, "readings": points}
