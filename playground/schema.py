from datetime import datetime
from enum import Enum
from typing import Optional

from fastapi import Form
from pydantic import BaseModel, Field

from config import AGENT_LABEL


class ModelChoice(str, Enum):
    GPT_4O_MINI = "gpt-4o-mini"


class AgentBranding(BaseModel):
    logo_file_key: Optional[str] = Field(
        default="AYF_LOGO_URL",
        description="Logo URL displayed on the agent iframe"
    )
    display_name: Optional[str] = Field(
        default=AGENT_LABEL,
        description="Agent name shown on the agent iframe"
    )


class PlaygroundSchema(BaseModel):
    playground_id: str = Field(
        ...,
        description="Unique identifier of the playground"
    )
    user_id: str = Field(
        ...,
        description="Unique identifier of the user"
    )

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


class CreatePlaygroundSchema(BaseModel):
    model: ModelChoice = ModelChoice.GPT_4O_MINI
    system_prompt: Optional[str] = None
    display_name: Optional[str] = None

    @classmethod
    def from_form(
        cls,
        model: ModelChoice = Form(ModelChoice.GPT_4O_MINI),
        system_prompt: Optional[str] = Form(None),
        display_name: Optional[str] = Form(None),
    ):
        return cls(
            model=model,
            system_prompt=system_prompt,
            display_name=display_name,
        )
        

class UpdatePlaygroundPayload(BaseModel):
    model: ModelChoice = ModelChoice.GPT_4O_MINI
    system_prompt: Optional[str] = None
    display_name: Optional[str] = None

    @classmethod
    def from_form(
        cls,
        model: ModelChoice = Form(ModelChoice.GPT_4O_MINI),
        system_prompt: Optional[str] = Form(None),
        display_name: Optional[str] = Form(None),
    ):
        return cls(
            model=model,
            system_prompt=system_prompt,
            display_name=display_name,
        )
        

class UpdatePlaygroundSchema(BaseModel):
 
    model: Optional[ModelChoice] = Field(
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

    updated_at: datetime = Field(
        default_factory=datetime.utcnow,
        description="Timestamp when the playground config was last updated"
    )