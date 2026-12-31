from pydantic import BaseModel, Field


class InvestigationRequest(BaseModel):
    question: str = Field(
        default="Why did delivery performance change, and which segment is most affected?",
        min_length=4, max_length=1000,
    )
    window_days: int = Field(default=30, ge=7, le=90)
