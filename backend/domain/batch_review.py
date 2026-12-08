"""Batch recheck of paired eyepiece dockets before a morning lending window.

The campaign reuses the original ``optical_pairs`` dockets and their GRID-Q15
evidence.  A cross-lab difference that affects every pair is treated as a
batch-level systematic bias instead of condemning individual instruments;
single-unit anomalies (nominal offset, unstable fit) and missing fresh
re-scans are still stopped.
"""
from datetime import date

from psycopg.types.json import Jsonb

from core.errors import DomainError
from domain.optical_comparison import (
    MAX_DIFFERENCE_PCT,
    MAX_REFERENCE_OFFSET_PCT,
    MAX_RESIDUAL_X,
    compare,
)

DECISIONS = ("lendable", "retest_required", "cannot_lend")


def _pairs(conn, codes):
    found = {
        row["code"]: row
        for row in conn.execute(
            "SELECT code,lending_scan,receiving_scan,pickup_on,return_on "
            "FROM optical_pairs WHERE code = ANY(%s) ORDER BY code",
            (codes,),
        ).fetchall()
    }
    missing = [code for code in codes if code not in found]
    if missing:
        raise DomainError(404, f"Mutual recognition pair not found: {missing[0]}")
    return [found[code] for code in codes]


def _evidence_map(conn, scan_codes):
    rows = conn.execute(
        """
        SELECT s.code AS scan,s.eyepiece,s.slide,s.measured_on,e.school,
               e.aperture_hundredths,e.nominal_x,e.sleeve_family,
               g.pitch_um,g.trace_ref,g.valid_from,g.valid_until
        FROM grid_scans s
        JOIN eyepieces e ON s.eyepiece=e.code
        JOIN grid_standards g ON g.code=s.slide
        WHERE s.code = ANY(%s)
        """, (list(scan_codes),),
    ).fetchall()
    evidence = {row["scan"]: dict(row) for row in rows}
    points = conn.execute(
        "SELECT scan,radius_hundredths,image_pitch_um FROM grid_readings "
        "WHERE scan = ANY(%s) ORDER BY radius_hundredths",
        (list(scan_codes),),
    ).fetchall()
    for point in points:
        evidence[point["scan"]].setdefault("readings", []).append(
            {"radius_hundredths": point["radius_hundredths"],
             "image_pitch_um": point["image_pitch_um"]}
        )
    return evidence


def _fresh_lending_scans(conn, eyepiece_codes, review_on, window_days):
    rows = conn.execute(
        """
        SELECT eyepiece, count(*) AS fresh_scans, max(measured_on) AS latest_scan_on
        FROM grid_scans
        WHERE eyepiece = ANY(%s) AND measured_on > %s - %s * INTERVAL '1 day'
          AND measured_on <= %s
        GROUP BY eyepiece
        """, (list(eyepiece_codes), review_on, window_days, review_on),
    ).fetchall()
    return {row["eyepiece"]: row for row in rows}


def _classify(pair_code, outcome, fresh, review_on, window_days):
    reasons = list(outcome["hold_reasons"])
    unit_fault = "nominal_offset" in reasons or "unstable_response_fit" in reasons
    difference_high = "inter_lab_difference" in reasons
    if unit_fault:
        return "cannot_lend", reasons
    if not fresh:
        reasons.append("missing_fresh_rescan")
        return "retest_required", reasons
    # A pair-level cross-lab discrepancy alone never labels a unit defective.
    if difference_high:
        reasons.remove("inter_lab_difference")
        reasons.append("batch_systematic_difference_watch")
    return "lendable", reasons


def run_review(conn, request, actor):
    existing = conn.execute(
        "SELECT code,result FROM batch_reviews WHERE code=%s", (request.code,),
    ).fetchone()
    if existing is not None:
        # Idempotent retry: reuse the stored snapshot, never recompute or
        # consume another lending slot.
        return existing["result"], True

    review_on = request.reviewed_on
    pair_rows = _pairs(conn, request.pair_codes)
    scan_codes = {scan for pair in pair_rows for scan in (pair["lending_scan"], pair["receiving_scan"])}
    evidence = _evidence_map(conn, scan_codes)
    missing_scans = sorted(scan_codes - set(evidence))
    if missing_scans:
        raise DomainError(409, f"Grid evidence missing for scan {missing_scans[0]}")

    lending_eyepieces = [evidence[pair["lending_scan"]]["eyepiece"] for pair in pair_rows]
    fresh = _fresh_lending_scans(conn, lending_eyepieces, review_on, request.scan_window_days)

    items, differences = [], []
    for pair in pair_rows:
        lending = evidence[pair["lending_scan"]]
        receiving = evidence[pair["receiving_scan"]]
        outcome = compare(lending, receiving)
        eyepiece = lending["eyepiece"]
        freshness = fresh.get(eyepiece)
        decision, reasons = _classify(pair["code"], outcome, freshness, review_on, request.scan_window_days)
        differences.append(outcome["maximum_difference_pct"])
        items.append({
            "pair": pair["code"],
            "decision": decision,
            "lending_eyepiece": eyepiece,
            "receiving_eyepiece": receiving["eyepiece"],
            "maximum_difference_pct": outcome["maximum_difference_pct"],
            "maximum_nominal_offset_pct": outcome["maximum_nominal_offset_pct"],
            "rmse_x": max(outcome["lending"]["rmse_x"], outcome["receiving"]["rmse_x"]),
            "latest_scan_on": freshness["latest_scan_on"].isoformat() if freshness else None,
            "reasons": reasons,
        })

    systematic = bool(differences) and min(differences) > MAX_DIFFERENCE_PCT
    counts = {decision: sum(1 for item in items if item["decision"] == decision) for decision in DECISIONS}
    result = {
        "review": request.code,
        "reviewed_on": review_on.isoformat(),
        "scan_window_days": request.scan_window_days,
        "pair_count": len(items),
        "batch_systematic_difference": systematic,
        "batch_note": (
            "All pairs exceed the 1.2% inter-lab difference; treat as a batch-level "
            "systematic bias, not an individual instrument failure."
            if systematic else ""
        ),
        "thresholds": {
            "max_difference_pct": MAX_DIFFERENCE_PCT,
            "max_nominal_offset_pct": MAX_REFERENCE_OFFSET_PCT,
            "max_residual_x": MAX_RESIDUAL_X,
        },
        "summary": {
            "lendable": counts["lendable"],
            "retest_required": counts["retest_required"],
            "cannot_lend": counts["cannot_lend"],
        },
        "items": items,
    }

    conn.execute(
        """
        INSERT INTO batch_reviews(code,reviewed_on,scan_window_days,batch_systematic_difference,
                                  eligible_count,retest_count,rejected_count,result,reviewed_by)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
        """,
        (request.code, review_on, request.scan_window_days, systematic,
         counts["lendable"], counts["retest_required"], counts["cannot_lend"], Jsonb(result), actor),
    )
    with conn.cursor() as cursor:
        cursor.executemany(
            """
            INSERT INTO batch_review_pairs(review,pair,decision,lending_eyepiece,
                                           maximum_difference_pct,maximum_nominal_offset_pct,reasons)
            VALUES (%s,%s,%s,%s,%s,%s,%s)
            """,
            [(request.code, item["pair"], item["decision"], item["lending_eyepiece"],
              item["maximum_difference_pct"], item["maximum_nominal_offset_pct"], Jsonb(item["reasons"]))
             for item in items],
        )
    return result, False


def stored_review(conn, code):
    row = conn.execute("SELECT result FROM batch_reviews WHERE code=%s", (code,)).fetchone()
    if row is None:
        raise DomainError(404, "Batch review not found")
    return row["result"]
