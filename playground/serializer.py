from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field

from config import AGENT_LABEL


class ModelChoice(str, Enum):
    GPT_4O_MINI = "gpt-4o-mini"


class AgentBranding(BaseModel):
    logo_file_key: Optional[str] = None
    display_name: Optional[str] = None


class PlaygroundSerializer(BaseModel):
    model: ModelChoice = Field(
        default=ModelChoice.GPT_4O_MINI,
        description="LLM model selected for the agent"
    )

    system_prompt: Optional[str] = Field(
        default=None,
        description="Optional system or agent prompt template"
    )

    branding: Optional[AgentBranding] = Field(
        default_factory=AgentBranding,
        description="White-label branding configuration"
    )

    created_at: datetime = Field(
        default_factory=datetime.utcnow,
        description="Timestamp when the playground config was created"
    )

    updated_at: datetime = Field(
        default_factory=datetime.utcnow,
        description="Timestamp when the playground config was last updated"
    )



class CreatePlaygroundResponse(BaseModel):
    playground_id:str