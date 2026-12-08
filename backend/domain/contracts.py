"""Inputs shared by the optical measurement and interschool lending modules."""
from datetime import date
from enum import IntEnum, StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, model_validator

Code = Annotated[str, Field(min_length=2, max_length=55, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]+$")]


class Aperture(IntEnum):
    STUDENT = 2320
    PLAN = 3000
    WIDE = 3050


class Sleeve(StrEnum):
    PLAIN = "plain"
    THREADED = "threaded"


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class SchoolInput(Input):
    code: Code
    lab_name: str = Field(min_length=2, max_length=100)


class EyepieceInput(Input):
    code: Code
    school: Code
    aperture_hundredths: Aperture
    nominal_x: float = Field(ge=2, le=90, multiple_of=.1)
    sleeve_family: Sleeve


class GridInput(Input):
    code: Code
    pitch_um: float = Field(gt=0.1, le=1000)
    trace_ref: Code
    valid_from: date
    valid_until: date

    @model_validator(mode="after")
    def dates(self):
        if self.valid_from >= self.valid_until:
            raise ValueError("Grid certificate end must follow the start")
        return self


class Reading(Input):
    radius_hundredths: int = Field(ge=0, le=100)
    image_pitch_um: float = Field(ge=.001, le=90000)


class ScanInput(Input):
    code: Code
    eyepiece: Code
    slide: Code
    measured_on: date
    export_ref: Code
    readings: list[Reading] = Field(min_length=5, max_length=40)


class PairInput(Input):
    code: Code
    lending_scan: Code
    receiving_scan: Code
    pickup_on: date
    return_on: date

    @model_validator(mode="after")
    def duration(self):
        if not 1 <= (self.return_on - self.pickup_on).days <= 90:
            raise ValueError("Interschool loan window must span 1 to 90 days")
        return self


class WitnessInput(Input):
    job_id: int = Field(gt=0)
    witness_ref: Code
    observed_lending_x: float = Field(gt=0, le=200)
    observed_receiving_x: float = Field(gt=0, le=200)


class KitInput(Input):
    crate_seal: Code
    observed_aperture_hundredths: Aperture
    observed_serial: Code


class BatchReviewInput(Input):
    code: Code
    reviewed_on: date
    pair_codes: list[Code] = Field(min_length=1, max_length=100)
    scan_window_days: int = Field(default=30, ge=1, le=365)

    @model_validator(mode="after")
    def unique_pairs(self):
        if len(set(self.pair_codes)) != len(self.pair_codes):
            raise ValueError("Pair dockets must not repeat within a batch review")
        return self
