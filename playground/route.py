from pathlib import Path
from typing import Optional
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status

from adapters.cloud_storage import S3Storage
from auth.helper import current_active_or_anonymous_user
from database.db import get_db
from playground.repo import PlaygroundRepository
from playground.schema import AgentBranding, CreatePlaygroundSchema, PlaygroundSchema, UpdatePlaygroundPayload, UpdatePlaygroundSchema
from playground.serializer import CreatePlaygroundResponse, PlaygroundSerializer
from playground.service import PlaygroundService
from utils import generate_unique_id


router = APIRouter(prefix="/playground", tags=["Playground"])

repo = PlaygroundRepository(db = get_db())
service = PlaygroundService(repo)
s3_service = S3Storage()


@router.post(
    "",
    response_model=CreatePlaygroundResponse,
    status_code=status.HTTP_201_CREATED
)
async def create_playground(payload: CreatePlaygroundSchema = Depends(CreatePlaygroundSchema.from_form), file: Optional[UploadFile] = File(...), user=Depends(current_active_or_anonymous_user())):
    try:
        
        file_byte =  await file.read()
        ext = Path(file.filename).suffix.lower()
        file_id = generate_unique_id()
        res  =  s3_service.upload_file(file=file_byte, key=f"{file_id+ext}")
        payload_schema = PlaygroundSchema(user_id=str(user.id),
                                          playground_id=generate_unique_id(),
                                          system_prompt=payload.system_prompt,
                                          model=payload.model,
                                          branding=AgentBranding(
                                              display_name=payload.display_name,
                                              logo_file_key=res
                                          )
                                          
                                          
                                          )
        return await service.create_playground(payload_schema)
    except ValueError as e:
        raise HTTPException(status_code=400, detail="Error occurred while creating playground")


@router.get(
    "",
    response_model=PlaygroundSerializer
)
async def get_playground(user=Depends(current_active_or_anonymous_user())):
    result = await service.get_playground(str(user.id))
    if not result:
        raise HTTPException(status_code=404, detail="Playground not found")
    return result


@router.put(
    "",
    response_model=PlaygroundSerializer
)
async def update_playground(
    payload: UpdatePlaygroundPayload =  Depends(UpdatePlaygroundPayload.from_form),file: Optional[UploadFile] = File(default=None),
    user=Depends(current_active_or_anonymous_user())
):
    
    upload_response = None
    if file:
        file_byte =  await file.read()
        ext = Path(file.filename).suffix.lower()
        file_id = generate_unique_id()
        upload_response  =  s3_service.upload_file(file=file_byte, key=f"{file_id+ext}")
    payload_schema = UpdatePlaygroundSchema(
                                        system_prompt=payload.system_prompt,
                                        model=payload.model,
                                        branding=AgentBranding(
                                            display_name=payload.display_name,
                                            logo_file_key=upload_response
                                        )
                                        
                                        
                                        )
    
    result = await service.update_playground(str(user.id), payload_schema)
    if not result:
        raise HTTPException(status_code=404, detail="Playground not found")
    return result

