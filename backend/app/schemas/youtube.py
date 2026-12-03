from pydantic import BaseModel, Field


class YoutubeRequest(BaseModel):
    url: str = Field(min_length=1, max_length=300, description="A link to one YouTube video")


class YoutubeVideo(BaseModel):
    video_id: str
    url: str
    title: str
    channel: str
    thumbnail: str | None
    duration_seconds: int | None
    published_at: str | None
    live: bool
