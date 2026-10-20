from datetime import date, datetime
from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .database import Base


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    display_name: Mapped[str] = mapped_column(String(80))
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class AuthSession(Base):
    __tablename__ = "auth_sessions"
    token: Mapped[str] = mapped_column(String(96), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class Dog(Base):
    __tablename__ = "dogs"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    name: Mapped[str] = mapped_column(String(80))
    birth_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    breed: Mapped[str] = mapped_column(String(80), default="")
    sex: Mapped[str] = mapped_column(String(20), default="unknown")
    neuter_status: Mapped[str] = mapped_column(String(20), default="unknown")
    weight_kg: Mapped[float | None] = mapped_column(Float, nullable=True)
    medical_notes: Mapped[str] = mapped_column(Text, default="")
    dental_history: Mapped[str] = mapped_column(Text, default="")
    last_cleaning_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    research_consent: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    screenings: Mapped[list["Screening"]] = relationship(cascade="all, delete-orphan")


class Screening(Base):
    __tablename__ = "screenings"
    id: Mapped[int] = mapped_column(primary_key=True)
    dog_id: Mapped[int] = mapped_column(ForeignKey("dogs.id"))
    status: Mapped[str] = mapped_column(String(30), default="draft")
    risk_level: Mapped[str] = mapped_column(String(20), default="gray")
    recommended_action: Mapped[str] = mapped_column(Text, default="")
    model_provider: Mapped[str] = mapped_column(String(80), default="mock")
    model_version: Mapped[str] = mapped_column(String(80), default="mock-v1")
    rule_version: Mapped[str] = mapped_column(String(30), default="2026.10")
    limitations_json: Mapped[str] = mapped_column(Text, default="[]")
    followup_json: Mapped[str] = mapped_column(Text, default="{}")
    visit_json: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    images: Mapped[list["Image"]] = relationship(cascade="all, delete-orphan")
    questionnaire: Mapped["Questionnaire | None"] = relationship(cascade="all, delete-orphan")
    findings: Mapped[list["Finding"]] = relationship(cascade="all, delete-orphan")
    rules: Mapped[list["TriggeredRule"]] = relationship(cascade="all, delete-orphan")


class Image(Base):
    __tablename__ = "images"
    id: Mapped[int] = mapped_column(primary_key=True)
    screening_id: Mapped[int] = mapped_column(ForeignKey("screenings.id"))
    view: Mapped[str] = mapped_column(String(20))
    original_path: Mapped[str] = mapped_column(Text)
    thumbnail_path: Mapped[str] = mapped_column(Text)
    sha256: Mapped[str] = mapped_column(String(64))
    width: Mapped[int] = mapped_column(Integer)
    height: Mapped[int] = mapped_column(Integer)
    blur_score: Mapped[float] = mapped_column(Float)
    brightness_score: Mapped[float] = mapped_column(Float)
    quality_status: Mapped[str] = mapped_column(String(30))
    issues: Mapped[str] = mapped_column(Text, default="")


class Questionnaire(Base):
    __tablename__ = "questionnaires"
    screening_id: Mapped[int] = mapped_column(ForeignKey("screenings.id"), primary_key=True)
    halitosis: Mapped[bool] = mapped_column(Boolean, default=False)
    bleeding: Mapped[bool] = mapped_column(Boolean, default=False)
    drooling: Mapped[bool] = mapped_column(Boolean, default=False)
    food_difficulty: Mapped[bool] = mapped_column(Boolean, default=False)
    unilateral_chewing: Mapped[bool] = mapped_column(Boolean, default=False)
    oral_pain: Mapped[bool] = mapped_column(Boolean, default=False)
    facial_swelling: Mapped[bool] = mapped_column(Boolean, default=False)
    visible_mass: Mapped[bool] = mapped_column(Boolean, default=False)
    traumatic_fracture: Mapped[bool] = mapped_column(Boolean, default=False)
    cannot_eat_or_drink: Mapped[bool] = mapped_column(Boolean, default=False)
    breathing_abnormal: Mapped[bool] = mapped_column(Boolean, default=False)
    food_shifting: Mapped[bool] = mapped_column(Boolean, default=False)
    rotten_breath: Mapped[bool] = mapped_column(Boolean, default=False)
    appetite_decrease: Mapped[bool] = mapped_column(Boolean, default=False)
    weight_loss: Mapped[bool] = mapped_column(Boolean, default=False)
    loose_teeth: Mapped[bool] = mapped_column(Boolean, default=False)
    visible_deposits: Mapped[bool] = mapped_column(Boolean, default=False)
    gum_redness: Mapped[str] = mapped_column(String(30), default='unknown')
    deposit_extent: Mapped[str] = mapped_column(String(30), default='unknown')
    duration_days: Mapped[int | None] = mapped_column(Integer, nullable=True)


class Finding(Base):
    __tablename__ = "findings"
    id: Mapped[int] = mapped_column(primary_key=True)
    screening_id: Mapped[int] = mapped_column(ForeignKey("screenings.id"))
    image_id: Mapped[int | None] = mapped_column(ForeignKey("images.id"), nullable=True)
    type: Mapped[str] = mapped_column(String(60))
    location: Mapped[str] = mapped_column(String(120))
    severity: Mapped[str] = mapped_column(String(20))
    confidence: Mapped[str] = mapped_column(String(20))
    evidence: Mapped[str] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(20), default="ai")


class TriggeredRule(Base):
    __tablename__ = "triggered_rules"
    id: Mapped[int] = mapped_column(primary_key=True)
    screening_id: Mapped[int] = mapped_column(ForeignKey("screenings.id"))
    rule_code: Mapped[str] = mapped_column(String(50))
    priority: Mapped[int] = mapped_column(Integer)
    reason: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class Reminder(Base):
    __tablename__ = "reminders"
    id: Mapped[int] = mapped_column(primary_key=True)
    dog_id: Mapped[int] = mapped_column(ForeignKey("dogs.id"))
    due_date: Mapped[date] = mapped_column(Date)
    type: Mapped[str] = mapped_column(String(30), default="reshoot")
    status: Mapped[str] = mapped_column(String(20), default="pending")
    title: Mapped[str] = mapped_column(String(160), default="复查记录")
    notes: Mapped[str] = mapped_column(Text, default="")

class CareLog(Base):
    __tablename__ = 'care_logs'
    id: Mapped[int] = mapped_column(primary_key=True)
    dog_id: Mapped[int] = mapped_column(ForeignKey('dogs.id'))
    date: Mapped[date] = mapped_column(Date)
    method: Mapped[str] = mapped_column(String(30))
    notes: Mapped[str] = mapped_column(Text, default='')

