from pydantic import BaseModel


class HealthLiveResponse(BaseModel):
    status: str
    service: str


class HealthReadyResponse(BaseModel):
    status: str
    service: str
    dependencies: dict[str, str]
