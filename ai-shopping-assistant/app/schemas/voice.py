from pydantic import BaseModel, Field


class TranscribeResponse(BaseModel):
    text: str
    language: str
    language_probability: float
    segments: list[dict] = Field(default_factory=list)


class SynthesizeRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=2000)
    language: str = Field(default="en", max_length=10)
