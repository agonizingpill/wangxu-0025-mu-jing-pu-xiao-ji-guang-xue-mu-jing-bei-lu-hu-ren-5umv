"""Check the mechanical, institutional and traceability conditions for a pair."""
from core.errors import DomainError


def validate_pair(lending, receiving, pickup):
    if lending["school"] == receiving["school"] or lending["eyepiece"] == receiving["eyepiece"]:
        raise DomainError(409, "Recognition requires eyepieces from two schools")
    if any(lending[field] != receiving[field] for field in ("aperture_hundredths", "sleeve_family", "nominal_x")):
        raise DomainError(409, "Eyepieces require the same aperture, sleeve family and nominal magnification")
    if lending["slide"] != receiving["slide"]:
        raise DomainError(409, "Both labs must measure the same traceable grid artifact")
    if max(lending["measured_on"], receiving["measured_on"]) > pickup:
        raise DomainError(409, "Optical evidence must predate pickup")
    if pickup > lending["valid_until"]:
        raise DomainError(409, "Grid trace certificate expires before the loan pickup")
    if abs((lending["measured_on"] - receiving["measured_on"]).days) > 14:
        raise DomainError(409, "Both labs must scan the reference within the same 14-day comparison window")
