from pydantic import BaseModel


class HealthResponse(BaseModel):
    """Response model for the service health check endpoint."""

    status: str
    service: str
