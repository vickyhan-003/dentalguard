from datetime import date, datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator

class RegisterIn(BaseModel):
    username: str = Field(min_length=1,max_length=80)
    password: str = Field(min_length=6,max_length=128)
    display_name: str = ""

    @field_validator('password')
    @classmethod
    def password_format(cls, value):
        import re
        if not re.fullmatch(r'[A-Za-z0-9]+', value) or not re.search(r'[A-Za-z]', value) or not re.search(r'[0-9]', value):
            raise ValueError('密码须包含英文字母和数字，至少 6 位')
        return value

class LoginIn(BaseModel):
    username: str
    password: str

class AdminAccountCreate(RegisterIn):
    is_admin: bool = False

class AdminAccountUpdate(BaseModel):
    is_active: bool | None = None
    is_admin: bool | None = None

class AdminPasswordIn(BaseModel):
    password: str = Field(min_length=6,max_length=128)
    _password_format=field_validator('password')(RegisterIn.password_format.__func__)

class ConversationTurn(BaseModel):
    role: Literal['user','assistant']
    content: str = Field(max_length=5000)

class AgentQuestion(BaseModel):
    question: str = Field(min_length=2,max_length=500)
    dog_id: int | None = None
    screening_id: int | None = None
    symptoms: list[str] = Field(default_factory=list,max_length=20)
    duration_days: int | None = Field(default=None,ge=0,le=3650)
    appetite: str = Field(default='未说明',max_length=30)
    history: list[ConversationTurn] = Field(default_factory=list,max_length=12)
    conversation_id: str | None = Field(default=None,max_length=64,pattern=r'^[A-Za-z0-9-]+$')

class FollowupIn(BaseModel):
    diagnosis: Literal['gingivitis','periodontal','fracture','mass','other']
    procedure: Literal['none','cleaning','extraction','surgery'] = 'none'
    vet_notes: str = Field(default='',max_length=3000)

class ReportObservationIn(BaseModel):
    symptom: Literal['visible_mass','facial_swelling','cannot_eat_or_drink','oral_pain','bleeding']


class DogCreate(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    birth_date: date | None = None
    breed: str = ""
    sex: str = "unknown"
    neuter_status: str = "unknown"
    weight_kg: float | None = Field(default=None, gt=0, le=150)
    medical_notes: str = ""
    dental_history: str = ""
    last_cleaning_date: date | None = None
    research_consent: bool = False


class DogOut(DogCreate):
    id: int
    is_demo: bool = False
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class QuestionnaireIn(BaseModel):
    halitosis: bool = False
    bleeding: bool = False
    drooling: bool = False
    food_difficulty: bool = False
    unilateral_chewing: bool = False
    oral_pain: bool = False
    facial_swelling: bool = False
    visible_mass: bool = False
    traumatic_fracture: bool = False
    cannot_eat_or_drink: bool = False
    breathing_abnormal: bool = False
    food_shifting: bool = False
    rotten_breath: bool = False
    appetite_decrease: bool = False
    weight_loss: bool = False
    loose_teeth: bool = False
    visible_deposits: bool = False
    gum_redness: Literal['unknown','not_noticed','local','expanded'] = 'unknown'
    deposit_extent: Literal['unknown','not_noticed','mild','obvious'] = 'unknown'
    duration_days: int | None = Field(default=None, ge=0, le=3650)


FindingType = Literal["yellow_brown_deposit", "gingival_redness", "visible_bleeding", "suspected_fracture", "suspected_mass_or_ulcer", "missing_or_misaligned_tooth", "other_visible_change"]


class VisibleFinding(BaseModel):
    type: FindingType
    location: str
    severity: Literal["mild", "moderate", "severe"]
    confidence: Literal["low", "medium", "high"]
    evidence: str


class VisionResult(BaseModel):
    image_quality: dict
    visible_findings: list[VisibleFinding]
    limitations: list[str]


class ReminderIn(BaseModel):
    due_date: date
    type: Literal['reshoot','recheck','care'] = "reshoot"
    title: str = Field(default='复查记录',min_length=1,max_length=160)
    notes: str = Field(default='',max_length=1500)

class ReminderUpdate(BaseModel):
    due_date: date | None = None
    status: Literal['pending','completed','cancelled'] | None = None

class CareLogIn(BaseModel):
    date: date
    method: Literal['sniff','toothpaste','short_brush','alternative','rest']
    notes: str = Field(default='',max_length=1000)

class VisitPreparationIn(BaseModel):
    chief_complaint: str = Field(default='',max_length=1500)
    onset_date: date | None = None
    progression: str = Field(default='',max_length=500)
    appetite: str = Field(default='',max_length=500)
    medications: str = Field(default='',max_length=1500)
    weight_change: str = Field(default='',max_length=500)
    water_change: str = Field(default='',max_length=500)
    questions: list[str] = Field(default_factory=list,max_length=3)

    @field_validator('questions')
    @classmethod
    def question_lengths(cls, values):
        if any(len(q)>500 for q in values): raise ValueError('每个问题最多 500 字')
        return values

