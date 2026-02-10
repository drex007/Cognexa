from pathlib import Path
from fastapi import APIRouter, Depends, File, UploadFile
from auth.helper import current_active_or_anonymous_user
from database.db import get_db
from document.repo import DocumentRepository
from document.schema import DocumentSchema
from document.serializer import DeleteDocumentMessage, DocumentSerializer, DocumentSerializerList, DocumentUploadResponse
from document.service import DocumentService
from embedder.document_processor import DocumentProcessor
from utils import generate_unique_id
from fastapi import APIRouter, Depends, HTTPException, status


router = APIRouter(prefix="/documents", tags=["Documents"])

db=get_db()
repo = DocumentRepository(db)
document_service = DocumentService(repo = repo)
document_processor = DocumentProcessor()



@router.post("/upload", response_model=DocumentUploadResponse)
async def upload_pdf(file: UploadFile = File(...), user=Depends(current_active_or_anonymous_user())):
    """
    Upload a PDF file and save it to the database.

    Args:
        user: The user who is uploading the file.
        file: The PDF file to upload.

    Returns:
        dict: The document ID of the uploaded file.
    """

    user_id = str(user.id)
    try:
        file_byte =  await file.read()
        ext = Path(file.filename).suffix.lower()
        file_name =file.filename
        document_id = generate_unique_id()

        vector_store, upload_res =  document_processor.process_and_store(file_input=file_byte, file_key = document_id,  file_extension=ext, user_id=str(user.id))
        await document_service.create_document(document=DocumentSchema(
            user_id=user_id, 
            document_id=document_id,
            file_key=upload_res,
            file_name=file_name
        ))

        return DocumentUploadResponse(docId=document_id)
    
    except Exception as e:
        raise HTTPException(status_code=404, detail="Error occurred while uploading file")

@router.get(
    "",
    response_model=DocumentSerializerList
)
async def list_user_documents(
    page: int = 1,
    page_size:int = 100,
    user=Depends(current_active_or_anonymous_user())
):
    return await document_service.list_user_documents(page, page_size, str(user.id))

