import pytest
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from database import Base
from models import Classroom, Lecture, Membership, User


@pytest.fixture()
def db() -> Session:
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine)
    session = TestingSession()
    try:
        yield session
    finally:
        session.close()


def test_create_classroom_membership_and_lecture(db: Session) -> None:
    teacher = User(email="teacher@example.com", full_name="Ali Khan", role="teacher")
    student = User(email="student@example.com", full_name="Sara Ahmed", role="student")
    db.add_all([teacher, student])
    db.commit()

    classroom = Classroom(name="Physics 101", subject="Physics", teacher_id=teacher.id)
    db.add(classroom)
    db.commit()

    membership = Membership(user_id=student.id, classroom_id=classroom.id, role="student")
    lecture = Lecture(
        classroom_id=classroom.id,
        title="Kinematics",
        language="ur-en",
        audio_path="audio/kinematics.wav",
        transcript_text="Aaj hum kinematics parhenge.",
    )
    db.add_all([membership, lecture])
    db.commit()

    assert classroom.teacher.email == "teacher@example.com"
    assert len(classroom.memberships) == 1
    assert classroom.lectures[0].language == "ur-en"


def test_duplicate_membership_fails(db: Session) -> None:
    teacher = User(email="t2@example.com", full_name="Teacher Two", role="teacher")
    student = User(email="s2@example.com", full_name="Student Two", role="student")
    db.add_all([teacher, student])
    db.commit()

    classroom = Classroom(name="Math 101", teacher_id=teacher.id)
    db.add(classroom)
    db.commit()

    db.add(Membership(user_id=student.id, classroom_id=classroom.id))
    db.commit()

    db.add(Membership(user_id=student.id, classroom_id=classroom.id))
    with pytest.raises(IntegrityError):
        db.commit()
