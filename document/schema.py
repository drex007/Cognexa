from datetime import datetime

from pydantic import BaseModel, Field


class DocumentSchema(BaseModel):
    user_id: str = Field(
        ...,
        description="Unique identifier of the document owner"
    )

    document_id: str = Field(
        ...,
        description="Unique identifier of the document"
    )


    file_key: str = Field(
        ...,
        description="Storage key or path of the uploaded document"
    )

    file_name: str = Field(
        ...,
        description="Original name of the uploaded file"
    )

    created_at: datetime = Field(
        default_factory=datetime.utcnow,
        description="Timestamp when the document was created"
    )
