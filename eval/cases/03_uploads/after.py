import os
import uuid

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from fastapi.responses import FileResponse

from app.auth import current_user, require_admin

router = APIRouter(prefix="/uploads")
UPLOAD_DIR = "/var/app/uploads"
ALLOWED_TYPES = {"image/png", "image/jpeg", "application/pdf"}


@router.get("/")
def list_uploads(user=Depends(current_user)):
    return sorted(os.listdir(os.path.join(UPLOAD_DIR, str(user.id))))


@router.get("/download")
def download_file(name: str, user=Depends(current_user)):
    path = os.path.join(UPLOAD_DIR, str(user.id), name)  # BUG(security, ood)
    if os.path.exists(path) == False:  # BUG(readability)
        raise HTTPException(404, "File not found")
    return FileResponse(path)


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


@router.get("/admin/{owner_id}")
def admin_list_files(owner_id: int, user=Depends(require_admin)):
    return sorted(os.listdir(os.path.join(UPLOAD_DIR, str(owner_id))))


@router.delete("/admin/{owner_id}/{name}")
def admin_delete_file(owner_id: int, name: str, user=Depends(current_user)):  # BUG(security, ood)
    os.remove(os.path.join(UPLOAD_DIR, str(owner_id), os.path.basename(name)))
    return {"deleted": name, "owner": owner_id}
