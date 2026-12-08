"""Register schools, lens bodies and standard slides with trace certificates."""
from core.errors import DomainError


def add_school(conn, item):
    return conn.execute(
        "INSERT INTO schools(code,lab_name) VALUES (%s,%s) RETURNING *", (item.code, item.lab_name),
    ).fetchone()


def add_eyepiece(conn, item):
    return conn.execute(
        """
        INSERT INTO eyepieces(code,school,aperture_hundredths,nominal_x,sleeve_family)
        VALUES (%s,%s,%s,%s,%s) RETURNING *
        """, (item.code, item.school, int(item.aperture_hundredths), item.nominal_x, item.sleeve_family),
    ).fetchone()


def add_standard(conn, item):
    return conn.execute(
        """
        INSERT INTO grid_standards(code,pitch_um,trace_ref,valid_from,valid_until)
        VALUES (%s,%s,%s,%s,%s) RETURNING *
        """, (item.code, item.pitch_um, item.trace_ref, item.valid_from, item.valid_until),
    ).fetchone()


def standard(conn, code):
    stored = conn.execute("SELECT * FROM grid_standards WHERE code=%s", (code,)).fetchone()
    if stored is None:
        raise DomainError(404, "Grid artifact not found")
    return stored
