from pydantic import BaseModel, Field

Identifier = Field(min_length=1, max_length=80)


class RunRequest(BaseModel):
    well_id: str = Identifier
    dt_curve: str = Identifier
    rhob_curve: str = Identifier
    checkshot_id: str = Identifier
    wavelet_id: str = Identifier


class RunCreated(BaseModel):
    id: str
