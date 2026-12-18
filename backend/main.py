import json
import os
import secrets
import time
import uuid
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from fastapi import BackgroundTasks, Depends, FastAPI, File, Form, HTTPException, Request, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from auth import (
    create_access_token,
    get_current_user,
    get_db,
    hash_password,
    require_role,
    verify_password,
)
from models import Classroom, Lecture, LectureNote, Membership, StudyFile, User
import notes as notes_service
from pdf_export import build_notes_pdf
from transcription import (
    ALLOWED_EXTENSIONS,
    SUPPORTED_LANGUAGES,
    UPLOAD_DIR,
    recover_stuck_jobs,
    run_transcription_job,
)

app = FastAPI(title="Classmate AI")

_origins = [o.strip() for o in os.getenv("ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.on_event("startup")
def _on_startup() -> None:
    try:
        recover_stuck_jobs()
    except Exception:
        pass


_RATE_BUCKETS: dict[str, list[float]] = defaultdict(list)
RATE_LIMIT_PER_MINUTE = 120
MAX_AUDIO_UPLOAD_BYTES = 100 * 1024 * 1024
MAX_STUDY_UPLOAD_BYTES = 25 * 1024 * 1024
STUDY_UPLOAD_DIR = Path("study_uploads")
ALLOWED_STUDY_EXTENSIONS = {".pdf", ".txt", ".md", ".png", ".jpg", ".jpeg"}


@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    client_ip = request.client.host if request.client else "unknown"
    now = time.time()
    bucket = [t for t in _RATE_BUCKETS[client_ip] if now - t < 60.0]
    if len(bucket) >= RATE_LIMIT_PER_MINUTE:
        return JSONResponse(status_code=429, content={"detail": "Rate limit exceeded"})
    bucket.append(now)
    _RATE_BUCKETS[client_ip] = bucket
    return await call_next(request)


class RegisterRequest(BaseModel):
    email: str
    full_name: str
    password: str
    role: Literal["teacher", "student"] = "student"


class LoginRequest(BaseModel):
    email: str
    password: str


AccountTypeLiteral = Literal[
    "School student",
    "University student",
    "Teacher or lecturer",
    "Coaching academy or institute",
    "Corporate or training team",
    "Parent",
    "Self learner",
]


class UserOut(BaseModel):
    id: int
    email: str
    full_name: str
    role: str
    account_type: str | None = None
    theme: str = "system"
    default_recording_lang: str = "ur-Latn"
    default_notes_lang: str = "en"

    model_config = {"from_attributes": True}


class UserUpdateRequest(BaseModel):
    full_name: str | None = None
    account_type: AccountTypeLiteral | None = None
    theme: Literal["light", "dark", "system"] | None = None
    default_recording_lang: Literal["en", "ur", "ur-Latn"] | None = None
    default_notes_lang: Literal["en", "ur", "ur-Latn"] | None = None

    model_config = {"extra": "forbid"}


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


class ClassroomCreate(BaseModel):
    name: str
    subject: str | None = None


class ClassroomOut(BaseModel):
    id: int
    name: str
    subject: str | None
    join_code: str
    teacher_id: int

    model_config = {"from_attributes": True}


class JoinClassroomRequest(BaseModel):
    join_code: str


class MembershipOut(BaseModel):
    id: int
    user_id: int
    classroom_id: int
    role: str

    model_config = {"from_attributes": True}


class SegmentOut(BaseModel):
    id: int
    start_time: float
    end_time: float
    text: str
    corrected_text: str | None = None

    model_config = {"from_attributes": True}


class LectureOut(BaseModel):
    id: int
    classroom_id: int
    title: str
    language: str
    status: str
    progress_percent: int = 0
    error_message: str | None = None
    is_published: bool
    audio_path: str | None
    transcript_text: str | None
    cleaned_transcript_text: str | None = None

    model_config = {"from_attributes": True}


class LectureDetailOut(LectureOut):
    segments: list[SegmentOut] = []
    latest_note: "LectureNotesOut | None" = None


class GenerateNotesRequest(BaseModel):
    language: Literal["en", "ur", "ur-Latn", "ur-en"] = "en"


class LectureNotesOut(notes_service.GeneratedNotes):
    id: int
    lecture_id: int
    language: str


@app.get("/health")
def health_check() -> dict[str, str]:
    """Return service health status."""
    return {"status": "ok"}


@app.post("/auth/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)) -> User:
    if db.query(User).filter(User.email == payload.email).first():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email already registered")
    user = User(
        email=payload.email,
        full_name=payload.full_name,
        hashed_password=hash_password(payload.password),
        role=payload.role,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@app.post("/auth/login", response_model=TokenOut)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> TokenOut:
    user = db.query(User).filter(User.email == payload.email).first()
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
    return TokenOut(access_token=create_access_token(user.id, user.role))


@app.get("/auth/me", response_model=UserOut)
def me(current_user: User = Depends(get_current_user)) -> User:
    return current_user


@app.patch("/auth/me", response_model=UserOut)
def update_me(
    payload: UserUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> User:
    if payload.full_name is not None:
        current_user.full_name = payload.full_name
    if payload.account_type is not None:
        current_user.account_type = payload.account_type
    if payload.theme is not None:
        current_user.theme = payload.theme
    if payload.default_recording_lang is not None:
        current_user.default_recording_lang = payload.default_recording_lang
    if payload.default_notes_lang is not None:
        current_user.default_notes_lang = payload.default_notes_lang
    db.commit()
    db.refresh(current_user)
    return current_user


@app.post("/auth/change-password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(
    payload: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    if not verify_password(payload.current_password, current_user.hashed_password):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Current password is incorrect")
    current_user.hashed_password = hash_password(payload.new_password)
    db.commit()


@app.delete("/auth/me", status_code=status.HTTP_204_NO_CONTENT)
def delete_me(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    for sf in db.query(StudyFile).filter(StudyFile.user_id == current_user.id).all():
        Path(sf.file_path).unlink(missing_ok=True)
        db.delete(sf)
    for c in db.query(Classroom).filter(Classroom.teacher_id == current_user.id).all():
        for lec in list(c.lectures):
            if lec.audio_path:
                Path(lec.audio_path).unlink(missing_ok=True)
            for seg in list(lec.segments):
                db.delete(seg)
            for note in list(lec.notes):
                db.delete(note)
            db.delete(lec)
        for m in list(c.memberships):
            db.delete(m)
        db.delete(c)
    for m in db.query(Membership).filter(Membership.user_id == current_user.id).all():
        db.delete(m)
    db.delete(current_user)
    db.commit()


def _has_classroom_access(db: Session, user: User, classroom: Classroom) -> bool:
    if classroom.teacher_id == user.id:
        return True
    return (
        db.query(Membership)
        .filter(Membership.classroom_id == classroom.id, Membership.user_id == user.id)
        .first()
        is not None
    )


@app.post("/classrooms", response_model=ClassroomOut, status_code=status.HTTP_201_CREATED)
def create_classroom(
    payload: ClassroomCreate,
    teacher: User = Depends(require_role("teacher")),
    db: Session = Depends(get_db),
) -> Classroom:
    join_code = secrets.token_hex(4).upper()
    classroom = Classroom(
        name=payload.name,
        subject=payload.subject,
        join_code=join_code,
        teacher_id=teacher.id,
    )
    db.add(classroom)
    db.commit()
    db.refresh(classroom)
    return classroom


@app.delete("/classrooms/{classroom_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_classroom(
    classroom_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    classroom = db.get(Classroom, classroom_id)
    if not classroom:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Classroom not found")
    if classroom.teacher_id != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")

    for lec in list(classroom.lectures):
        if lec.audio_path:
            Path(lec.audio_path).unlink(missing_ok=True)
        for seg in list(lec.segments):
            db.delete(seg)
        for note in list(lec.notes):
            db.delete(note)
        db.delete(lec)
    for m in list(classroom.memberships):
        db.delete(m)
    db.delete(classroom)
    db.commit()


@app.post("/classrooms/{classroom_id}/leave", status_code=status.HTTP_204_NO_CONTENT)
def leave_classroom(
    classroom_id: int,
    student: User = Depends(require_role("student")),
    db: Session = Depends(get_db),
) -> None:
    m = (
        db.query(Membership)
        .filter(Membership.classroom_id == classroom_id, Membership.user_id == student.id)
        .first()
    )
    if not m:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Membership not found")
    db.delete(m)
    db.commit()


@app.delete("/classrooms/{classroom_id}/members/{student_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_student(
    classroom_id: int,
    student_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    classroom = db.get(Classroom, classroom_id)
    if not classroom:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Classroom not found")
    if classroom.teacher_id != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")
    m = (
        db.query(Membership)
        .filter(Membership.classroom_id == classroom_id, Membership.user_id == student_id)
        .first()
    )
    if not m:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Member not found")
    db.delete(m)
    db.commit()


@app.delete("/classrooms/{classroom_id}/lectures/{lecture_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_lecture(
    classroom_id: int,
    lecture_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    classroom = db.get(Classroom, classroom_id)
    if not classroom:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Classroom not found")
    if classroom.teacher_id != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")
    lecture = db.get(Lecture, lecture_id)
    if not lecture or lecture.classroom_id != classroom.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lecture not found")
    if lecture.audio_path:
        Path(lecture.audio_path).unlink(missing_ok=True)
    for seg in list(lecture.segments):
        db.delete(seg)
    for note in list(lecture.notes):
        db.delete(note)
    db.delete(lecture)
    db.commit()


@app.post("/classrooms/join", response_model=MembershipOut, status_code=status.HTTP_201_CREATED)
def join_classroom(
    payload: JoinClassroomRequest,
    student: User = Depends(require_role("student")),
    db: Session = Depends(get_db),
) -> Membership:
    classroom = db.query(Classroom).filter(Classroom.join_code == payload.join_code.strip().upper()).first()
    if not classroom:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invalid join code")

    existing = (
        db.query(Membership)
        .filter(Membership.classroom_id == classroom.id, Membership.user_id == student.id)
        .first()
    )
    if existing:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Already a member")

    membership = Membership(user_id=student.id, classroom_id=classroom.id, role="student")
    db.add(membership)
    db.commit()
    db.refresh(membership)
    return membership


@app.get("/classrooms", response_model=list[ClassroomOut])
def list_classrooms(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[Classroom]:
    if current_user.role == "teacher":
        return db.query(Classroom).filter(Classroom.teacher_id == current_user.id).all()
    return (
        db.query(Classroom)
        .join(Membership, Membership.classroom_id == Classroom.id)
        .filter(Membership.user_id == current_user.id)
        .all()
    )


@app.get("/classrooms/{classroom_id}", response_model=ClassroomOut)
def get_classroom(
    classroom_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Classroom:
    classroom = db.get(Classroom, classroom_id)
    if not classroom:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Classroom not found")
    if not _has_classroom_access(db, current_user, classroom):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")
    return classroom


@app.delete("/classrooms/{classroom_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_classroom(
    classroom_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    classroom = db.get(Classroom, classroom_id)
    if not classroom:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Classroom not found")
    if classroom.teacher_id != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")

    for lec in list(classroom.lectures):
        if lec.audio_path:
            Path(lec.audio_path).unlink(missing_ok=True)
        for seg in list(lec.segments):
            db.delete(seg)
        for note in list(lec.notes):
            db.delete(note)
        db.delete(lec)
    for m in list(classroom.memberships):
        db.delete(m)
    db.delete(classroom)
    db.commit()


@app.post("/classrooms/{classroom_id}/leave", status_code=status.HTTP_204_NO_CONTENT)
def leave_classroom(
    classroom_id: int,
    student: User = Depends(require_role("student")),
    db: Session = Depends(get_db),
) -> None:
    m = (
        db.query(Membership)
        .filter(Membership.classroom_id == classroom_id, Membership.user_id == student.id)
        .first()
    )
    if not m:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Membership not found")
    db.delete(m)
    db.commit()


@app.delete("/classrooms/{classroom_id}/members/{student_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_student(
    classroom_id: int,
    student_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    classroom = db.get(Classroom, classroom_id)
    if not classroom:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Classroom not found")
    if classroom.teacher_id != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")
    m = (
        db.query(Membership)
        .filter(Membership.classroom_id == classroom_id, Membership.user_id == student_id)
        .first()
    )
    if not m:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Member not found")
    db.delete(m)
    db.commit()


@app.delete("/classrooms/{classroom_id}/lectures/{lecture_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_lecture(
    classroom_id: int,
    lecture_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    classroom = db.get(Classroom, classroom_id)
    if not classroom:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Classroom not found")
    if classroom.teacher_id != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")
    lecture = db.get(Lecture, lecture_id)
    if not lecture or lecture.classroom_id != classroom.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lecture not found")
    if lecture.audio_path:
        Path(lecture.audio_path).unlink(missing_ok=True)
    for seg in list(lecture.segments):
        db.delete(seg)
    for note in list(lecture.notes):
        db.delete(note)
    db.delete(lecture)
    db.commit()


@app.post(
    "/classrooms/{classroom_id}/lectures/upload",
    response_model=LectureOut,
    status_code=status.HTTP_202_ACCEPTED,
)
async def upload_lecture_audio(
    classroom_id: int,
    background_tasks: BackgroundTasks,
    title: str = Form(...),
    language: str = Form("en"),
    file: UploadFile = File(...),
    teacher: User = Depends(require_role("teacher")),
    db: Session = Depends(get_db),
) -> Lecture:
    classroom = db.get(Classroom, classroom_id)
    if not classroom:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Classroom not found")
    if classroom.teacher_id != teacher.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")
    if language not in SUPPORTED_LANGUAGES:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unsupported language")

    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unsupported audio format")

    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    data_bytes = await file.read()
    if len(data_bytes) > MAX_AUDIO_UPLOAD_BYTES:
        raise HTTPException(status_code=status.HTTP_413_CONTENT_TOO_LARGE, detail="Audio file too large")
    dest_path = UPLOAD_DIR / f"{uuid.uuid4().hex}{ext}"
    dest_path.write_bytes(data_bytes)

    lecture = Lecture(
        classroom_id=classroom.id,
        title=title,
        language=language,
        status="pending",
        audio_path=str(dest_path),
    )
    db.add(lecture)
    db.commit()
    db.refresh(lecture)

    session_factory = db.get_bind()
    from sqlalchemy.orm import sessionmaker

    background_tasks.add_task(run_transcription_job, lecture.id, sessionmaker(bind=session_factory))
    return lecture


@app.get("/classrooms/{classroom_id}/lectures", response_model=list[LectureOut])
def list_lectures(
    classroom_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[Lecture]:
    classroom = db.get(Classroom, classroom_id)
    if not classroom:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Classroom not found")
    if not _has_classroom_access(db, current_user, classroom):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")

    query = db.query(Lecture).filter(Lecture.classroom_id == classroom.id)
    if current_user.role == "student":
        query = query.filter(Lecture.is_published.is_(True))
    return query.all()


@app.get("/classrooms/{classroom_id}/lectures/{lecture_id}", response_model=LectureDetailOut)
def get_lecture(
    classroom_id: int,
    lecture_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Lecture:
    classroom = db.get(Classroom, classroom_id)
    if not classroom:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Classroom not found")
    if not _has_classroom_access(db, current_user, classroom):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")

    lecture = db.get(Lecture, lecture_id)
    if not lecture or lecture.classroom_id != classroom.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lecture not found")
    if current_user.role == "student" and not lecture.is_published:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Lecture not published")

    latest_note_out = None
    if lecture.notes:
        rec = lecture.notes[-1]
        data = json.loads(rec.content_json)
        latest_note_out = LectureNotesOut(
            id=rec.id,
            lecture_id=rec.lecture_id,
            language=rec.language,
            **notes_service.GeneratedNotes.model_validate(data).model_dump(),
        )
    return LectureDetailOut(
        id=lecture.id,
        classroom_id=lecture.classroom_id,
        title=lecture.title,
        language=lecture.language,
        status=lecture.status,
        progress_percent=lecture.progress_percent,
        error_message=lecture.error_message,
        is_published=lecture.is_published,
        audio_path=lecture.audio_path,
        transcript_text=lecture.transcript_text,
        cleaned_transcript_text=lecture.cleaned_transcript_text,
        segments=[SegmentOut.model_validate(s) for s in lecture.segments],
        latest_note=latest_note_out,
    )


@app.get("/classrooms/{classroom_id}/lectures/{lecture_id}/audio")
def get_lecture_audio(
    classroom_id: int,
    lecture_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FileResponse:
    classroom = db.get(Classroom, classroom_id)
    if not classroom:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Classroom not found")
    if not _has_classroom_access(db, current_user, classroom):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")

    lecture = db.get(Lecture, lecture_id)
    if not lecture or lecture.classroom_id != classroom.id or not lecture.audio_path:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Audio not found")
    if current_user.role == "student" and not lecture.is_published:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Lecture not published")

    audio_file = Path(lecture.audio_path)
    if not audio_file.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Audio file missing")
    return FileResponse(audio_file)


@app.post(
    "/classrooms/{classroom_id}/lectures/{lecture_id}/notes",
    response_model=LectureNotesOut,
    status_code=status.HTTP_201_CREATED,
)
def generate_lecture_notes(
    classroom_id: int,
    lecture_id: int,
    payload: GenerateNotesRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> LectureNotesOut:
    classroom = db.get(Classroom, classroom_id)
    if not classroom:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Classroom not found")
    if not _has_classroom_access(db, current_user, classroom):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")

    lecture = db.get(Lecture, lecture_id)
    if not lecture or lecture.classroom_id != classroom.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lecture not found")
    if not lecture.segments:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No transcript segments available")

    try:
        generated = notes_service.call_llm_for_notes(lecture.segments, payload.language)
    except notes_service.AIServiceBusyError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))
    valid_ids = {seg.id for seg in lecture.segments}
    try:
        notes_service.validate_citations(generated, valid_ids)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))

    record = LectureNote(
        lecture_id=lecture.id,
        language=payload.language,
        content_json=generated.model_dump_json(),
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    data = json.loads(record.content_json)
    return LectureNotesOut(
        id=record.id,
        lecture_id=record.lecture_id,
        language=record.language,
        **notes_service.GeneratedNotes.model_validate(data).model_dump(),
    )


@app.get("/classrooms/{classroom_id}/lectures/{lecture_id}/notes/pdf")
def download_notes_pdf(
    classroom_id: int,
    lecture_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    classroom = db.get(Classroom, classroom_id)
    if not classroom:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Classroom not found")
    if not _has_classroom_access(db, current_user, classroom):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")

    lecture = db.get(Lecture, lecture_id)
    if not lecture or lecture.classroom_id != classroom.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lecture not found")
    if current_user.role == "student" and not lecture.is_published:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Lecture not published")
    if not lecture.notes:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No notes generated yet")

    rec = lecture.notes[-1]
    structured = notes_service.GeneratedNotes.model_validate(json.loads(rec.content_json))
    pdf_bytes, _ = build_notes_pdf(
        structured,
        classroom.name,
        lecture.title,
        lecture.created_at.strftime("%Y-%m-%d"),
        rec.language,
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="lecture-{lecture.id}-notes.pdf"'},
    )


@app.patch(
    "/classrooms/{classroom_id}/lectures/{lecture_id}/notes/{note_id}",
    response_model=LectureNotesOut,
)
def edit_lecture_notes(
    classroom_id: int,
    lecture_id: int,
    note_id: int,
    payload: notes_service.GeneratedNotes,
    teacher: User = Depends(require_role("teacher")),
    db: Session = Depends(get_db),
) -> LectureNotesOut:
    classroom = db.get(Classroom, classroom_id)
    if not classroom:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Classroom not found")
    if classroom.teacher_id != teacher.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")

    lecture = db.get(Lecture, lecture_id)
    if not lecture or lecture.classroom_id != classroom.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lecture not found")

    record = db.get(LectureNote, note_id)
    if not record or record.lecture_id != lecture.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notes not found")

    valid_ids = {seg.id for seg in lecture.segments}
    try:
        notes_service.validate_citations(payload, valid_ids)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))

    record.content_json = payload.model_dump_json()
    db.commit()
    db.refresh(record)
    data = json.loads(record.content_json)
    return LectureNotesOut(
        id=record.id,
        lecture_id=record.lecture_id,
        language=record.language,
        **notes_service.GeneratedNotes.model_validate(data).model_dump(),
    )


@app.get("/classrooms/{classroom_id}/lectures/{lecture_id}/notes/pdf")
def download_notes_pdf(
    classroom_id: int,
    lecture_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    classroom = db.get(Classroom, classroom_id)
    if not classroom:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Classroom not found")
    if not _has_classroom_access(db, current_user, classroom):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")

    lecture = db.get(Lecture, lecture_id)
    if not lecture or lecture.classroom_id != classroom.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lecture not found")
    if current_user.role == "student" and not lecture.is_published:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Lecture not published")
    if not lecture.notes:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No notes generated yet")

    rec = lecture.notes[-1]
    structured = notes_service.GeneratedNotes.model_validate(json.loads(rec.content_json))
    pdf_bytes, _ = build_notes_pdf(
        structured,
        classroom.name,
        lecture.title,
        lecture.created_at.strftime("%Y-%m-%d"),
        rec.language,
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="lecture-{lecture.id}-notes.pdf"'},
    )


@app.post(
    "/classrooms/{classroom_id}/lectures/{lecture_id}/publish",
    response_model=LectureOut,
)
def publish_lecture(
    classroom_id: int,
    lecture_id: int,
    teacher: User = Depends(require_role("teacher")),
    db: Session = Depends(get_db),
) -> Lecture:
    classroom = db.get(Classroom, classroom_id)
    if not classroom:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Classroom not found")
    if classroom.teacher_id != teacher.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")

    lecture = db.get(Lecture, lecture_id)
    if not lecture or lecture.classroom_id != classroom.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lecture not found")

    lecture.approved_at = datetime.now(timezone.utc)
    lecture.is_published = True
    db.commit()
    db.refresh(lecture)
    return lecture


@app.post(
    "/classrooms/{classroom_id}/lectures/{lecture_id}/retry",
    response_model=LectureOut,
    status_code=status.HTTP_202_ACCEPTED,
)
def retry_transcription(
    classroom_id: int,
    lecture_id: int,
    background_tasks: BackgroundTasks,
    teacher: User = Depends(require_role("teacher")),
    db: Session = Depends(get_db),
) -> Lecture:
    classroom = db.get(Classroom, classroom_id)
    if not classroom:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Classroom not found")
    if classroom.teacher_id != teacher.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")

    lecture = db.get(Lecture, lecture_id)
    if not lecture or lecture.classroom_id != classroom.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lecture not found")

    lecture.status = "pending"
    lecture.progress_percent = 0
    db.commit()
    db.refresh(lecture)

    from sqlalchemy.orm import sessionmaker

    background_tasks.add_task(run_transcription_job, lecture.id, sessionmaker(bind=db.get_bind()))
    return lecture


class CleanedTranscriptRequest(BaseModel):
    cleaned_transcript_text: str


@app.post(
    "/classrooms/{classroom_id}/lectures/{lecture_id}/retranscribe",
    response_model=LectureOut,
    status_code=status.HTTP_202_ACCEPTED,
)
def retranscribe_lecture(
    classroom_id: int,
    lecture_id: int,
    background_tasks: BackgroundTasks,
    teacher: User = Depends(require_role("teacher")),
    db: Session = Depends(get_db),
) -> Lecture:
    classroom = db.get(Classroom, classroom_id)
    if not classroom or classroom.teacher_id != teacher.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")
    lecture = db.get(Lecture, lecture_id)
    if not lecture or lecture.classroom_id != classroom.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lecture not found")
    if lecture.transcript_text:
        lecture.previous_transcript_text = lecture.transcript_text
    for seg in list(lecture.segments):
        db.delete(seg)
    lecture.status = "pending"
    lecture.progress_percent = 0
    db.commit()
    db.refresh(lecture)
    from sqlalchemy.orm import sessionmaker

    background_tasks.add_task(run_transcription_job, lecture.id, sessionmaker(bind=db.get_bind()))
    return lecture


class SegmentEditRequest(BaseModel):
    corrected_text: str | None = None


@app.patch(
    "/classrooms/{classroom_id}/lectures/{lecture_id}/segments/{segment_id}",
    response_model=SegmentOut,
)
def edit_transcript_segment(
    classroom_id: int,
    lecture_id: int,
    segment_id: int,
    payload: SegmentEditRequest,
    teacher: User = Depends(require_role("teacher")),
    db: Session = Depends(get_db),
) -> TranscriptSegment:
    classroom = db.get(Classroom, classroom_id)
    if not classroom or classroom.teacher_id != teacher.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")
    seg = db.get(TranscriptSegment, segment_id)
    if not seg or seg.lecture_id != lecture_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Segment not found")
    seg.corrected_text = payload.corrected_text
    db.commit()
    db.refresh(seg)
    return seg


@app.patch(
    "/classrooms/{classroom_id}/lectures/{lecture_id}/cleaned-transcript",
    response_model=LectureOut,
)
def update_cleaned_transcript(
    classroom_id: int,
    lecture_id: int,
    payload: CleanedTranscriptRequest,
    teacher: User = Depends(require_role("teacher")),
    db: Session = Depends(get_db),
) -> Lecture:
    classroom = db.get(Classroom, classroom_id)
    if not classroom:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Classroom not found")
    if classroom.teacher_id != teacher.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")

    lecture = db.get(Lecture, lecture_id)
    if not lecture or lecture.classroom_id != classroom.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lecture not found")

    lecture.cleaned_transcript_text = payload.cleaned_transcript_text
    db.commit()
    db.refresh(lecture)
    return lecture


class UrduTranslateRequest(BaseModel):
    keep_technical_english: bool = False


class UrduTranscriptEditRequest(BaseModel):
    urdu_transcript_text: str


@app.post("/classrooms/{classroom_id}/lectures/{lecture_id}/urdu-transcript", response_model=LectureOut)
def generate_urdu_transcript(
    classroom_id: int,
    lecture_id: int,
    payload: UrduTranslateRequest,
    teacher: User = Depends(require_role("teacher")),
    db: Session = Depends(get_db),
) -> Lecture:
    classroom = db.get(Classroom, classroom_id)
    if not classroom or classroom.teacher_id != teacher.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")
    lecture = db.get(Lecture, lecture_id)
    if not lecture or lecture.classroom_id != classroom.id or not lecture.segments:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lecture or segments not found")
    try:
        lecture.urdu_transcript_text = notes_service.translate_transcript_to_urdu(
            lecture.segments, payload.keep_technical_english
        )
    except notes_service.AIServiceBusyError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))
    db.commit()
    db.refresh(lecture)
    return lecture


@app.patch("/classrooms/{classroom_id}/lectures/{lecture_id}/urdu-transcript", response_model=LectureOut)
def edit_urdu_transcript(
    classroom_id: int,
    lecture_id: int,
    payload: UrduTranscriptEditRequest,
    teacher: User = Depends(require_role("teacher")),
    db: Session = Depends(get_db),
) -> Lecture:
    classroom = db.get(Classroom, classroom_id)
    if not classroom or classroom.teacher_id != teacher.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")
    lecture = db.get(Lecture, lecture_id)
    if not lecture or lecture.classroom_id != classroom.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lecture not found")
    lecture.urdu_transcript_text = payload.urdu_transcript_text
    db.commit()
    db.refresh(lecture)
    return lecture


@app.get("/classrooms/{classroom_id}/search")
def search_classroom(
    classroom_id: int,
    q: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    classroom = db.get(Classroom, classroom_id)
    if not classroom:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Classroom not found")
    if not _has_classroom_access(db, current_user, classroom):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")

    term = f"%{q.strip()}%"
    query = db.query(Lecture).filter(Lecture.classroom_id == classroom.id)
    if current_user.role == "student":
        query = query.filter(Lecture.is_published.is_(True))

    results = []
    for lec in query.all():
        if (
            q.strip().lower() in lec.title.lower()
            or (lec.transcript_text and q.strip().lower() in lec.transcript_text.lower())
            or (lec.cleaned_transcript_text and q.strip().lower() in lec.cleaned_transcript_text.lower())
        ):
            results.append({"lecture_id": lec.id, "title": lec.title, "language": lec.language})
    return results


@app.get("/classrooms/{classroom_id}/announcements")
def list_classroom_announcements(
    classroom_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    classroom = db.get(Classroom, classroom_id)
    if not classroom:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Classroom not found")
    if not _has_classroom_access(db, current_user, classroom):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")

    query = db.query(Lecture).filter(Lecture.classroom_id == classroom.id)
    if current_user.role == "student":
        query = query.filter(Lecture.is_published.is_(True))

    items = []
    for lec in query.all():
        if lec.notes:
            data = json.loads(lec.notes[-1].content_json)
            for ann in data.get("announcements", []):
                items.append(
                    {
                        "lecture_id": lec.id,
                        "lecture_title": lec.title,
                        "type": ann["type"],
                        "text": ann["text"],
                        "segment_id": ann["segment_id"],
                    }
                )
    return items


class ChatRequest(BaseModel):
    question: str
    language: Literal["en", "ur", "ur-Latn", "ur-en"] = "en"


@app.post(
    "/classrooms/{classroom_id}/lectures/{lecture_id}/chat",
    response_model=notes_service.ChatAnswer,
)
def chat_with_lecture(
    classroom_id: int,
    lecture_id: int,
    payload: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> notes_service.ChatAnswer:
    classroom = db.get(Classroom, classroom_id)
    if not classroom:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Classroom not found")
    if not _has_classroom_access(db, current_user, classroom):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")

    lecture = db.get(Lecture, lecture_id)
    if not lecture or lecture.classroom_id != classroom.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lecture not found")
    if current_user.role == "student" and not lecture.is_published:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Lecture not published")
    if not lecture.segments:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No transcript segments available")

    valid_ids = {seg.id for seg in lecture.segments}
    try:
        ans = notes_service.call_llm_for_chat(lecture.segments, payload.question, payload.language)
    except notes_service.AIServiceBusyError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))
    ans.citations = [cid for cid in ans.citations if cid in valid_ids]
    return ans


@app.post(
    "/classrooms/{classroom_id}/lectures/{lecture_id}/study-pack",
    response_model=notes_service.StudyPack,
)
def generate_study_pack(
    classroom_id: int,
    lecture_id: int,
    payload: GenerateNotesRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> notes_service.StudyPack:
    classroom = db.get(Classroom, classroom_id)
    if not classroom:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Classroom not found")
    if not _has_classroom_access(db, current_user, classroom):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")

    lecture = db.get(Lecture, lecture_id)
    if not lecture or lecture.classroom_id != classroom.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lecture not found")
    if current_user.role == "student" and not lecture.is_published:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Lecture not published")
    if not lecture.segments:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No transcript segments available")

    valid_ids = {seg.id for seg in lecture.segments}
    try:
        pack = notes_service.call_llm_for_study_pack(lecture.segments, payload.language)
    except notes_service.AIServiceBusyError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))
    for item in [*pack.mcqs, *pack.flashcards, *pack.revision_questions]:
        if item.segment_id not in valid_ids:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Invalid segment citation: {item.segment_id}",
            )
    return pack


class AdminCreateUserRequest(BaseModel):
    email: str
    full_name: str
    password: str
    role: Literal["teacher", "student", "admin"] = "admin"


@app.post("/admin/users", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def admin_create_user(
    payload: AdminCreateUserRequest,
    _admin: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> User:
    if db.query(User).filter(User.email == payload.email).first():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email already registered")
    user = User(
        email=payload.email,
        full_name=payload.full_name,
        hashed_password=hash_password(payload.password),
        role=payload.role,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@app.get("/admin/users", response_model=list[UserOut])
def admin_list_users(
    _admin: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> list[User]:
    return db.query(User).all()


@app.get("/admin/classrooms", response_model=list[ClassroomOut])
def admin_list_classrooms(
    _admin: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> list[Classroom]:
    return db.query(Classroom).all()


class StudyFileOut(BaseModel):
    id: int
    filename: str
    file_type: str = "document"
    action: str = "notes"
    language: str = "en"
    status: str = "completed"
    progress_percent: int = 100
    error_message: str | None = None
    original_text: str | None = None
    translated_text: str | None = None

    model_config = {"from_attributes": True}


MY_FILE_EXTENSIONS = {".mp3", ".wav", ".m4a", ".webm", ".mp4", ".mov", ".mkv", ".pdf", ".docx", ".txt"}
MAX_MY_FILES_PER_USER = 50


def _extract_document_text(path: Path, ext: str) -> str:
    if ext == ".txt":
        return path.read_text(encoding="utf-8", errors="replace")
    if ext == ".pdf":
        from pypdf import PdfReader

        reader = PdfReader(str(path))
        return "\n".join(f"[Page {i + 1}] {p.extract_text() or ''}" for i, p in enumerate(reader.pages))
    if ext == ".docx":
        import docx

        doc = docx.Document(str(path))
        return "\n".join(p.text for p in doc.paragraphs if p.text.strip())
    return ""


@app.post("/my-files/upload", response_model=StudyFileOut, status_code=status.HTTP_201_CREATED)
async def upload_my_file(
    action: Literal["transcribe", "translate", "notes"] = Form("notes"),
    language: Literal["en", "ur", "ur-Latn"] = Form("en"),
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StudyFile:
    if db.query(StudyFile).filter(StudyFile.user_id == current_user.id).count() >= MAX_MY_FILES_PER_USER:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Per-user file limit reached")

    ext = Path(file.filename or "").suffix.lower()
    if ext not in MY_FILE_EXTENSIONS:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unsupported file type")

    data_bytes = await file.read()
    if len(data_bytes) > 50 * 1024 * 1024:
        raise HTTPException(status_code=status.HTTP_413_CONTENT_TOO_LARGE, detail="File too large")
    if ext == ".pdf" and not data_bytes.startswith(b"%PDF"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid PDF content")

    STUDY_UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    dest_path = STUDY_UPLOAD_DIR / f"{uuid.uuid4().hex}{ext}"
    dest_path.write_bytes(data_bytes)

    ftype = "audio" if ext in {".mp3", ".wav", ".m4a", ".webm"} else "video" if ext in {".mp4", ".mov", ".mkv"} else "document"
    orig_text = _extract_document_text(dest_path, ext) if ftype == "document" else None
    rec = StudyFile(
        user_id=current_user.id,
        filename=Path(file.filename or "file").name,
        file_path=str(dest_path),
        file_type=ftype,
        action=action,
        language=language,
        status="completed" if ftype == "document" else "pending",
        progress_percent=100 if ftype == "document" else 0,
        original_text=orig_text,
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return rec


@app.post("/study-files", response_model=StudyFileOut, status_code=status.HTTP_201_CREATED)
async def upload_study_file(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StudyFile:
    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_STUDY_EXTENSIONS:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unsupported file type")
    data_bytes = await file.read()
    if len(data_bytes) > MAX_STUDY_UPLOAD_BYTES:
        raise HTTPException(status_code=status.HTTP_413_CONTENT_TOO_LARGE, detail="File too large")

    STUDY_UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    dest_path = STUDY_UPLOAD_DIR / f"{uuid.uuid4().hex}{ext}"
    dest_path.write_bytes(data_bytes)

    rec = StudyFile(
        user_id=current_user.id,
        filename=Path(file.filename or "file").name,
        file_path=str(dest_path),
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return rec


@app.get("/study-files", response_model=list[StudyFileOut])
def list_study_files(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[StudyFile]:
    return db.query(StudyFile).filter(StudyFile.user_id == current_user.id).all()


@app.get("/study-files/{file_id}")
def download_study_file(
    file_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FileResponse:
    rec = db.get(StudyFile, file_id)
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found")
    if rec.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")
    return FileResponse(Path(rec.file_path), filename=rec.filename)


@app.delete("/study-files/{file_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_study_file(
    file_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    rec = db.get(StudyFile, file_id)
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found")
    if rec.user_id != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")
    Path(rec.file_path).unlink(missing_ok=True)
    db.delete(rec)
    db.commit()
