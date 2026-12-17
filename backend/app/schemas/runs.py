from typing import Literal

from pydantic import BaseModel, Field

Identifier = Field(min_length=1, max_length=80)


class RunRequest(BaseModel):
    well_id: str = Identifier
    dt_curve: str = Identifier
    rhob_curve: str = Identifier
    checkshot_id: str = Identifier
    wavelet_id: str = Identifier
    seismic_id: str = Identifier


class RunCreated(BaseModel):
    id: str


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=4000)


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    history: list[ChatMessage] = Field(default_factory=list, max_length=20)


class ChatReply(BaseModel):
    reply: str
