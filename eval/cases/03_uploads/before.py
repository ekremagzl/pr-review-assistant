import os
import uuid

from fastapi import APIRouter, Depends, HTTPException, UploadFile

from app.auth import current_user

router = APIRouter(prefix="/uploads")
UPLOAD_DIR = "/var/app/uploads"
ALLOWED_TYPES = {"image/png", "image/jpeg", "application/pdf"}


@router.get("/")
def list_uploads(user=Depends(current_user)):
    return sorted(os.listdir(os.path.join(UPLOAD_DIR, str(user.id))))


@router.post("/")
async def upload_file(file: UploadFile, user=Depends(current_user)):
    if file.content_type not in ALLOWED_TYPES:
        raise HTTPException(400, "Unsupported file type")
    name = f"{uuid.uuid4().hex}_{os.path.basename(file.filename)}"
    target = os.path.join(UPLOAD_DIR, str(user.id), name)
    with open(target, "wb") as out:
        out.write(await file.read())
    return {"name": name}


@router.delete("/{name}")
def delete_own_file(name: str, user=Depends(current_user)):
    os.remove(os.path.join(UPLOAD_DIR, str(user.id), os.path.basename(name)))
    return {"deleted": name}
