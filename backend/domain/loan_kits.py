"""Pack a certificate-backed loan kit and prevent overlapping use of a loan lens."""
from core.errors import DomainError
from domain.calibration_certificates import certificate
from domain.comparison_book import get
from domain.grid_evidence import evidence


def pack(conn, code, handoff, actor):
    pair = get(conn, code, lock=True)
    if certificate(conn, code) is None:
        raise DomainError(409, "Signed optical recognition is required before packing")
    instrument = evidence(conn, pair["lending_scan"])
    if (
        handoff.observed_serial != instrument["eyepiece"]
        or int(handoff.observed_aperture_hundredths) != instrument["aperture_hundredths"]
    ):
        raise DomainError(409, "Packed eyepiece must carry the certified aperture and serial mark")
    conn.execute("SELECT code FROM eyepieces WHERE code=%s FOR UPDATE", (instrument["eyepiece"],)).fetchone()
    overlap = conn.execute(
        """
        SELECT k.pair FROM interschool_kits k JOIN optical_pairs p ON p.code=k.pair
        WHERE k.lending_eyepiece=%s AND k.pair<>%s AND p.pickup_on<%s AND p.return_on>%s
        """, (instrument["eyepiece"], code, pair["return_on"], pair["pickup_on"]),
    ).fetchone()
    if overlap:
        raise DomainError(409, "This optical instrument is already sealed for an overlapping loan")
    return conn.execute(
        """
        INSERT INTO interschool_kits(pair,lending_eyepiece,crate_seal,aperture_hundredths,packed_by)
        VALUES (%s,%s,%s,%s,%s) RETURNING *
        """,
        (code, instrument["eyepiece"], handoff.crate_seal, int(handoff.observed_aperture_hundredths), actor),
    ).fetchone()


def kit(conn, code):
    return conn.execute("SELECT * FROM interschool_kits WHERE pair=%s", (code,)).fetchone()
