from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..db import User, get_db
from ..schemas import AskIn, AskOut, QuestionsIn, QuestionsOut, SummaryIn, SummaryOut
from ..security import current_user
from ..services import assistant

router = APIRouter(prefix="/api", tags=["inteligência artificial"])

# Rotas síncronas: o FastAPI as executa em threadpool, sem bloquear o servidor durante a chamada ao modelo.


@router.post("/ask", response_model=AskOut)
def ask(body: AskIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return assistant.ask(db, user, body)


@router.post("/summaries", response_model=SummaryOut)
def summary(body: SummaryIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return assistant.summarize(db, user, body)


@router.post("/questions", response_model=QuestionsOut)
def questions(body: QuestionsIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return assistant.generate_questions(db, user, body)
