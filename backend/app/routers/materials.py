from fastapi import APIRouter, Depends, File, UploadFile
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.orm import Session

from ..db import Material, User, get_db
from ..errors import InvalidFileError
from ..schemas import MaterialOut
from ..security import current_user
from ..services import materials as svc
from ..services.extraction import SUPPORTED, max_size_for

router = APIRouter(prefix="/api/materials", tags=["materiais"])


def _out(m: Material) -> MaterialOut:
    return MaterialOut(id=m.id, original_name=m.original_name, extension=m.extension, size_bytes=m.size_bytes,
                       status=m.status, error=m.error, n_chunks=m.n_chunks, created_at=m.created_at)


@router.get("/formats")
def formats():
    return [{"extension": e, "label": l, "max_mb": max_size_for(e) // (1024 * 1024)} for e, l in SUPPORTED.items()]


@router.get("", response_model=list[MaterialOut])
def list_materials(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return [_out(m) for m in svc.list_for(db, user)]


@router.post("", response_model=MaterialOut, status_code=201)
async def upload(file: UploadFile = File(...), user: User = Depends(current_user), db: Session = Depends(get_db)):
    limit = max(max_size_for(e) for e in SUPPORTED)
    data = await file.read(limit + 1)
    if len(data) > limit:
        raise InvalidFileError(f"O arquivo excede o tamanho máximo de {limit // (1024 * 1024)} MB.")
    m = await run_in_threadpool(svc.ingest, db, user, file.filename or "", data)
    return _out(m)


@router.delete("/{material_id}", status_code=204)
def delete(material_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    svc.delete(db, svc.get_owned(db, user, material_id, require_ready=False))
