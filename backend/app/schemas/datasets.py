from pydantic import BaseModel


class WellSummary(BaseModel):
    id: str


class WellDetail(BaseModel):
    id: str
    dt_curves: list[str]
    rhob_curves: list[str]
    checkshots: list[str]


class Created(BaseModel):
    id: str


class SeismicSummary(BaseModel):
    id: str


class Wavelet(BaseModel):
    id: str
    name: str
    time_ms: list[float]
    samples: list[float]


class LlmStatus(BaseModel):
    ready: bool
    model: str | None
    message: str
