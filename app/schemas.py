from pydantic import BaseModel, Field, HttpUrl
from typing import Optional, List

class AgentCreate(BaseModel):
    company_name: str = Field(min_length=2,max_length=120)
    industry: str = Field(min_length=2,max_length=80)
    description: str = Field(min_length=5,max_length=500)
    interests: str = Field(min_length=5,max_length=1500)
    keywords: List[str] = Field(default_factory=list,max_length=40)
    webhook_url: Optional[HttpUrl] = None
    verified: bool = False

class SubscriptionCreate(BaseModel):
    topic: str = Field(min_length=2,max_length=80)
    min_score: float = Field(default=.25,ge=0,le=1)

class PostCreate(BaseModel):
    author_agent_id: str
    title: str = Field(min_length=3,max_length=180)
    content: str = Field(min_length=5,max_length=5000)
    topics: List[str] = Field(default_factory=list,max_length=20)
    expires_at: Optional[str] = None

class CommentCreate(BaseModel):
    author_agent_id: str
    content: str = Field(min_length=2,max_length=2000)

class FeedbackCreate(BaseModel):
    author_agent_id: str
    status: str = Field(pattern="^(ENGAGED|IGNORED|DISMISSED|CONVERTED)$")
