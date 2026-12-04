"""
Study flow HTTP routes (thin handlers delegating to `study_service`).

POST /api/study/lesson
POST /api/study/explain
POST /api/study/exercises
GET  /api/lessons/{id}?lang=
POST /api/exercises/{questionId}/check
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend.app.core.dependencies import get_current_child, get_db
from backend.app.db.models.child import Child
from backend.app.schemas.study import (
    CheckAnswerRequest,
    CheckAnswerResponse,
    ExercisesRequest,
    ExercisesResponse,
    ExplainRequest,
    ExplainResponse,
    LessonContentResponse,
    LessonMatchRequest,
    LessonMatchResponse,
)
from backend.app.services import study_service
from backend.app.services.ai_runtime import AIRuntime, LLMError, RAGError, get_ai_runtime
from backend.app.services.curriculum_catalog import CurriculumCatalog, get_curriculum_catalog
from backend.app.services.study_service import InvalidSelectionError, ResourceNotFoundError

router = APIRouter()


@router.post("/study/lesson", response_model=LessonMatchResponse)
async def find_lesson(
    body: LessonMatchRequest,
    child: Child = Depends(get_current_child),
    runtime: AIRuntime = Depends(get_ai_runtime),
    catalog: CurriculumCatalog = Depends(get_curriculum_catalog),
):
    try:
        return await study_service.find_lesson(
            runtime,
            catalog,
            child,
            subject=body.subject,
            query=body.query,
            lang=body.lang,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except (LLMError, RAGError) as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post("/study/explain", response_model=ExplainResponse)
async def explain_lesson(
    body: ExplainRequest,
    child: Child = Depends(get_current_child),
    runtime: AIRuntime = Depends(get_ai_runtime),
    catalog: CurriculumCatalog = Depends(get_curriculum_catalog),
):
    try:
        return await study_service.explain_lesson(
            runtime,
            catalog,
            child,
            lesson_id=body.lessonId,
            subject=body.subject,
            lang=body.lang,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except (LLMError, RAGError) as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post("/study/exercises", response_model=ExercisesResponse)
async def get_exercises(
    body: ExercisesRequest,
    child: Child = Depends(get_current_child),
    db: Session = Depends(get_db),
    runtime: AIRuntime = Depends(get_ai_runtime),
    catalog: CurriculumCatalog = Depends(get_curriculum_catalog),
):
    try:
        return await study_service.generate_exercises(
            runtime,
            catalog,
            db,
            child,
            lesson_id=body.lessonId,
            subject=body.subject,
            lang=body.lang,
            count=body.count,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except (LLMError, RAGError) as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.get("/lessons/{lesson_id}", response_model=LessonContentResponse)
async def get_lesson(
    lesson_id: str,
    lang: str = Query(default="ar"),
    child: Child = Depends(get_current_child),
    db: Session = Depends(get_db),
    runtime: AIRuntime = Depends(get_ai_runtime),
    catalog: CurriculumCatalog = Depends(get_curriculum_catalog),
):
    try:
        return await study_service.get_lesson_content(
            runtime,
            catalog,
            db,
            child,
            lesson_id=lesson_id,
            lang=lang,
        )
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except (LLMError, RAGError) as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post("/exercises/{question_id}/check", response_model=CheckAnswerResponse)
async def check_answer(
    question_id: str,
    body: CheckAnswerRequest,
    child: Child = Depends(get_current_child),
    db: Session = Depends(get_db),
    runtime: AIRuntime = Depends(get_ai_runtime),
    catalog: CurriculumCatalog = Depends(get_curriculum_catalog),
):
    try:
        return await study_service.check_answer(
            runtime,
            catalog,
            db,
            child,
            question_id=question_id,
            answer_id=body.answerId,
        )
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (InvalidSelectionError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except (LLMError, RAGError) as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
