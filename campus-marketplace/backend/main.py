import base64
import logging
import os
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from secrets import token_urlsafe
from smtplib import SMTPException
from typing import Literal, Optional

from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Request, Response
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from passlib.context import CryptContext
from PIL import Image, ImageOps, UnidentifiedImageError
from pydantic import AwareDatetime, BaseModel, EmailStr, Field, field_validator
from sqlalchemy import (
    ForeignKey,
    Integer,
    LargeBinary,
    String,
    UniqueConstraint,
    create_engine,
    delete,
    func,
    inspect,
    or_,
    select,
    text,
    update,
)
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import (
    DeclarativeBase,
    Mapped,
    Session,
    mapped_column,
    relationship,
    selectinload,
    sessionmaker,
)
from verification_mail import send_password_reset, send_verification

DATABASE_URL = os.getenv(
    "DATABASE_URL", f"sqlite:///{Path(__file__).parent / 'marketplace.db'}"
)
SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-change-this-secret-before-deploying")
engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False}
    if DATABASE_URL.startswith("sqlite")
    else {},
)
SessionLocal = sessionmaker(bind=engine)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20), default="customer")
    campus: Mapped[str] = mapped_column(String(100), default="LMU")
    graduation_year: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    business_name: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    bio: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    email_verified: Mapped[bool] = mapped_column(
        default=False, server_default=text("false")
    )
    verification_digest: Mapped[Optional[str]] = mapped_column(String(64))
    verification_sent_at: Mapped[Optional[datetime]]
    reset_digest: Mapped[Optional[str]] = mapped_column(String(64), unique=True)
    reset_sent_at: Mapped[Optional[datetime]]
    session_version: Mapped[int] = mapped_column(default=0, server_default="0")
    profile_hidden: Mapped[bool] = mapped_column(
        default=False, server_default=text("false")
    )
    avatar: Mapped[Optional["ProfileImage"]] = relationship(
        cascade="all, delete-orphan"
    )
    listings: Mapped[list["Listing"]] = relationship(
        back_populates="vendor", cascade="all, delete-orphan"
    )


class ProfileImage(Base):
    __tablename__ = "profile_images"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    content: Mapped[bytes] = mapped_column(LargeBinary, deferred=True)
    revision: Mapped[str] = mapped_column(String(64))


class Follow(Base):
    __tablename__ = "follows"
    follower_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    followed_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"), primary_key=True, index=True
    )


class Listing(Base):
    __tablename__ = "listings"
    id: Mapped[int] = mapped_column(primary_key=True)
    vendor_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    title: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(String(1000))
    category: Mapped[str] = mapped_column(String(60))
    price: Mapped[int] = mapped_column(Integer)
    location: Mapped[str] = mapped_column(String(120))
    image: Mapped[str] = mapped_column(String(500), default="")
    active: Mapped[bool] = mapped_column(default=True)
    duration_minutes: Mapped[int] = mapped_column(default=30, server_default="30")
    moderated: Mapped[bool] = mapped_column(default=False, server_default=text("false"))
    vendor: Mapped[User] = relationship(back_populates="listings")
    photo: Mapped[Optional["ListingPhoto"]] = relationship(cascade="all, delete-orphan")


class ListingPhoto(Base):
    __tablename__ = "listing_photos"
    listing_id: Mapped[int] = mapped_column(ForeignKey("listings.id"), primary_key=True)
    content: Mapped[bytes] = mapped_column(LargeBinary, deferred=True)
    revision: Mapped[str] = mapped_column(String(64))


class Availability(Base):
    __tablename__ = "availability"
    __table_args__ = (UniqueConstraint("vendor_id", "starts_at"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    vendor_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    starts_at: Mapped[datetime]
    enabled: Mapped[bool] = mapped_column(default=True)
    reserved: Mapped[bool] = mapped_column(default=False)
    shared: Mapped[bool] = mapped_column(default=False, server_default=text("false"))
    services: Mapped[list["AvailabilityService"]] = relationship(
        cascade="all, delete-orphan"
    )


class AvailabilityService(Base):
    __tablename__ = "availability_services"
    slot_id: Mapped[int] = mapped_column(
        ForeignKey("availability.id"), primary_key=True
    )
    listing_id: Mapped[int] = mapped_column(ForeignKey("listings.id"), primary_key=True)


class Booking(Base):
    __tablename__ = "bookings"
    id: Mapped[int] = mapped_column(primary_key=True)
    slot_id: Mapped[int] = mapped_column(ForeignKey("availability.id"))
    vendor_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    # Keep appointment history when vendors edit or remove services.
    service: Mapped[str] = mapped_column(String(120))
    listing_id: Mapped[Optional[int]]
    duration_minutes: Mapped[int] = mapped_column(default=30, server_default="30")
    review_hidden: Mapped[bool] = mapped_column(
        default=False, server_default=text("false")
    )
    reminder_queued: Mapped[bool] = mapped_column(
        default=False, server_default=text("false")
    )
    starts_at: Mapped[datetime]
    status: Mapped[str] = mapped_column(String(20), default="requested")
    rating: Mapped[Optional[int]] = mapped_column(Integer)
    review: Mapped[Optional[str]] = mapped_column(String(500))


class Notification(Base):
    __tablename__ = "notifications"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    message: Mapped[str] = mapped_column(String(300))
    created_at: Mapped[datetime]
    read: Mapped[bool] = mapped_column(default=False)


class EmailJob(Base):
    __tablename__ = "email_jobs"
    id: Mapped[int] = mapped_column(primary_key=True)
    address: Mapped[str] = mapped_column(String(255))
    subject: Mapped[str] = mapped_column(String(160))
    message: Mapped[str] = mapped_column(String(1000))
    next_attempt: Mapped[datetime] = mapped_column(index=True)
    attempts: Mapped[int] = mapped_column(default=0)
    booking_id: Mapped[Optional[int]]
    reminder_for: Mapped[Optional[datetime]]


class ContentReport(Base):
    __tablename__ = "content_reports"
    __table_args__ = (UniqueConstraint("reporter_id", "kind", "target_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    reporter_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    kind: Mapped[str] = mapped_column(String(20))
    target_id: Mapped[int]
    reason: Mapped[str] = mapped_column(String(500))
    description: Mapped[str] = mapped_column(String(400))
    status: Mapped[str] = mapped_column(String(20), default="pending")


# Add fields to existing prototype databases without rewriting their records.
ADDITIONS = {
    "users": {
        "graduation_year": "INTEGER",
        "email_verified": "BOOLEAN NOT NULL DEFAULT FALSE",
        "verification_digest": "VARCHAR(64)",
        "verification_sent_at": "TIMESTAMP",
        "reset_digest": "VARCHAR(64)",
        "reset_sent_at": "TIMESTAMP",
        "session_version": "INTEGER NOT NULL DEFAULT 0",
        "profile_hidden": "BOOLEAN NOT NULL DEFAULT FALSE",
    },
    "listings": {
        "duration_minutes": "INTEGER NOT NULL DEFAULT 30",
        "moderated": "BOOLEAN NOT NULL DEFAULT FALSE",
    },
    "availability": {"shared": "BOOLEAN NOT NULL DEFAULT TRUE"},
    "bookings": {
        "listing_id": "INTEGER",
        "duration_minutes": "INTEGER NOT NULL DEFAULT 30",
        "review_hidden": "BOOLEAN NOT NULL DEFAULT FALSE",
        "reminder_queued": "BOOLEAN NOT NULL DEFAULT FALSE",
    },
}
with engine.begin() as connection:
    schema = inspect(connection)
    for table, fields in ADDITIONS.items():
        if schema.has_table(table):
            columns = {column["name"] for column in schema.get_columns(table)}
            for field, definition in fields.items():
                if field not in columns:
                    connection.execute(
                        text(f"ALTER TABLE {table} ADD COLUMN {field} {definition}")
                    )
Base.metadata.create_all(engine)
app = FastAPI(title="Campus Marketplace API", version="0.9.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv(
        "FRONTEND_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
    ).split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
security = HTTPBearer(auto_error=False)
pwd = CryptContext(schemes=["bcrypt"], deprecated="auto")
SESSION_COOKIE = "campus_session"
REMEMBER_AGE = 7 * 24 * 60 * 60
SESSION_AGE = 8 * 60 * 60
logger = logging.getLogger(__name__)
AUTH_FORMS = {
    "/auth/register",
    "/auth/login",
    "/auth/password-reset/request",
    "/auth/password-reset/complete",
}


def is_auth_form(request: Request) -> bool:
    return (
        request.url.path.removeprefix(request.scope.get("root_path", "")) in AUTH_FORMS
    )


@app.middleware("http")
async def protect_cookie_requests(request: Request, call_next):
    uses_session = SESSION_COOKIE in request.cookies or is_auth_form(request)
    if (
        uses_session
        and request.method not in {"GET", "HEAD", "OPTIONS"}
        and request.headers.get("sec-fetch-site") in {"same-site", "cross-site"}
    ):
        return JSONResponse(
            {"detail": "Submit this request from m4rk3t"}, status_code=403
        )
    return await call_next(request)


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    path = request.url.path.removeprefix(request.scope.get("root_path", ""))
    listing_write = request.method in {"POST", "PUT"} and (
        path == "/listings" or path.startswith("/listings/")
    )
    if (
        not is_auth_form(request)
        and not listing_write
        and path not in {"/auth/verify-email", "/me/profile-image"}
    ):
        return await request_validation_exception_handler(request, exc)
    # FastAPI's default validation response can echo submitted credentials or photos.
    detail = [{"loc": error["loc"], "msg": error["msg"]} for error in exc.errors()]
    return JSONResponse({"detail": detail}, status_code=422)


def db_session():
    with SessionLocal() as db:
        yield db


def current_user(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    db: Session = Depends(db_session),
):
    session = (
        credentials.credentials if credentials else request.cookies.get(SESSION_COOKIE)
    )
    if not session:
        raise HTTPException(401, "Please log in")
    try:
        data = jwt.decode(session, SECRET_KEY, algorithms=["HS256"])
        user = db.get(User, int(data["sub"]))
    except (JWTError, ValueError, KeyError):
        raise HTTPException(401, "Invalid session")
    if not user:
        raise HTTPException(401, "Account not found")
    if data.get("version", 0) != user.session_version:
        raise HTTPException(401, "Session expired. Log in again.")
    return user


def optional_user(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    db: Session = Depends(db_session),
):
    try:
        return current_user(request, credentials, db)
    except HTTPException as error:
        if error.status_code != 401:
            raise
        return None


class Login(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1)
    remember: bool = False


class NewPassword(BaseModel):
    password: str = Field(min_length=8, max_length=72)

    @field_validator("password")
    @classmethod
    def bcrypt_password(cls, value: str) -> str:
        if len(value.encode("utf-8")) > 72 or "\x00" in value:
            raise ValueError("Use at most 72 UTF-8 bytes and no null characters")
        return value


class Register(Login, NewPassword):
    password: str = Field(min_length=8, max_length=72)
    name: str = Field(min_length=2, max_length=100)
    role: str = "customer"
    campus: str = "LMU"
    graduation_year: Optional[int] = Field(default=None, ge=1900, le=2200)
    business_name: Optional[str] = Field(default=None, max_length=120)


class ListingIn(BaseModel):
    title: str = Field(min_length=3, max_length=120)
    description: str = Field(min_length=5, max_length=1000)
    category: str
    price: int = Field(ge=0, le=1000000)
    location: str = Field(min_length=2, max_length=120)
    image: str = ""
    photo: Optional[str] = Field(default=None, max_length=2_796_204)
    active: bool = True
    duration_minutes: int = Field(default=30, ge=10, le=480)


class ListingVisibility(BaseModel):
    active: bool


class ProfileIn(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    business_name: str = Field(default="", max_length=120)
    bio: str = Field(max_length=500)


class BusinessIn(BaseModel):
    business_name: str = Field(min_length=2, max_length=120)


def user_out(u, public=False):
    data = {
        "id": u.id,
        "name": u.name,
        "email": u.email,
        "role": u.role,
        "campus": u.campus,
        "graduation_year": u.graduation_year,
        "business_name": u.business_name,
        "bio": u.bio,
    }
    data["avatar_url"] = (
        f"/api/users/{u.id}/profile-image?v={u.avatar.revision}" if u.avatar else None
    )
    if public:
        del data["email"]
    else:
        data["email_verified"] = u.email_verified
        data["can_moderate"] = can_moderate(u)
    return data


def listing_out(listing):
    image = (
        f"/api/listings/{listing.id}/photo?v={listing.photo.revision}"
        if listing.photo
        else listing.image
    )
    return {
        "id": listing.id,
        "vendor_id": listing.vendor_id,
        "vendor_name": listing.vendor.business_name or listing.vendor.name,
        "owner_name": listing.vendor.name,
        "campus": listing.vendor.campus,
        "title": listing.title,
        "description": listing.description,
        "category": listing.category,
        "price": listing.price,
        "location": listing.location,
        "image": image,
        "has_uploaded_photo": listing.photo is not None,
        "active": listing.active,
        "duration_minutes": listing.duration_minutes,
        "moderated": listing.moderated,
    }


def secure_cookie(request: Request) -> bool:
    return request.url.scheme == "https" or os.getenv("COOKIE_SECURE") == "1"


def start_session(response: Response, request: Request, user: User, remember: bool):
    age = REMEMBER_AGE if remember else SESSION_AGE
    expires = datetime.now(timezone.utc) + timedelta(seconds=age)
    session = jwt.encode(
        {"sub": str(user.id), "exp": expires, "version": user.session_version},
        SECRET_KEY,
        algorithm="HS256",
    )
    response.set_cookie(
        SESSION_COOKIE,
        session,
        max_age=age if remember else None,
        httponly=True,
        secure=secure_cookie(request),
        samesite="lax",
    )
    response.headers["Cache-Control"] = "no-store"
    return {"user": user_out(user)}


@app.get("/health")
def health(db: Session = Depends(db_session)):
    db.execute(text("SELECT 1"))
    return {"status": "ok"}


@app.post("/auth/register", status_code=201)
def register(
    body: Register,
    request: Request,
    response: Response,
    db: Session = Depends(db_session),
):
    if body.role not in ("customer", "vendor"):
        raise HTTPException(400, "Invalid role")
    if body.campus != "LMU":
        raise HTTPException(
            400, "Expanding to other campuses soon. Signup is open at LMU."
        )
    if body.email.rsplit("@", 1)[1].lower() != "lion.lmu.edu":
        raise HTTPException(400, "Use your LMU student email ending in @lion.lmu.edu")
    if db.scalar(select(User).where(User.email == body.email.lower())):
        raise HTTPException(409, "Email already registered")
    u = User(
        name=body.name,
        email=body.email.lower(),
        password_hash=pwd.hash(body.password),
        role=body.role,
        campus=body.campus,
        graduation_year=body.graduation_year,
        business_name=body.business_name if body.role == "vendor" else None,
    )
    db.add(u)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        if db.scalar(select(User).where(User.email == body.email.lower())):
            raise HTTPException(409, "Email already registered")
        raise
    db.refresh(u)
    try:
        issue_verification(u, db)
        sent = True
    except HTTPException:
        sent = False
    return {
        **start_session(response, request, u, body.remember),
        "verification_sent": sent,
    }


@app.post("/auth/login")
def login(
    body: Login, request: Request, response: Response, db: Session = Depends(db_session)
):
    u = db.scalar(select(User).where(User.email == body.email.lower()))
    if (
        not u
        or "\x00" in body.password
        or not pwd.verify(body.password, u.password_hash)
    ):
        raise HTTPException(401, "Incorrect email or password")
    return start_session(response, request, u, body.remember)


class VerifyEmail(BaseModel):
    token: str = Field(min_length=43, max_length=43, pattern=r"^[A-Za-z0-9_-]+$")


def issue_verification(user: User, db: Session):
    now = utc_now()
    token = token_urlsafe(32)
    digest = sha256(token.encode()).hexdigest()
    result = db.execute(
        update(User)
        .where(
            User.id == user.id,
            User.email_verified.is_(False),
            or_(
                User.verification_sent_at.is_(None),
                User.verification_sent_at <= now - timedelta(minutes=1),
            ),
        )
        .values(verification_digest=digest, verification_sent_at=now)
    )
    if not result.rowcount:
        raise HTTPException(
            429, "Please wait one minute before requesting another link"
        )
    db.commit()
    try:
        send_verification(user.email, token)
    except (SMTPException, OSError, ValueError, KeyError) as error:
        logger.warning("Verification email delivery failed (%s)", type(error).__name__)
        raise HTTPException(
            503, "Verification email is unavailable. Wait a minute and try again."
        )


@app.post("/me/verification-email", status_code=204)
def resend_verification(
    user: User = Depends(current_user), db: Session = Depends(db_session)
):
    if not user.email_verified:
        issue_verification(user, db)


@app.post("/auth/verify-email")
def verify_email(
    body: VerifyEmail,
    user: User = Depends(current_user),
    db: Session = Depends(db_session),
):
    digest = sha256(body.token.encode()).hexdigest()
    result = db.execute(
        update(User)
        .where(
            User.id == user.id,
            User.email_verified.is_(False),
            User.verification_digest == digest,
            User.verification_sent_at > utc_now() - timedelta(minutes=30),
        )
        .values(email_verified=True, verification_digest=None)
    )
    if not result.rowcount:
        raise HTTPException(
            400,
            "This link is invalid or expired. Use the account it was sent to or request a new link.",
        )
    db.commit()
    return user_out(user)


class ResetRequest(BaseModel):
    email: EmailStr


class ResetPassword(VerifyEmail, NewPassword):
    pass


def deliver_password_reset(address: str, token: str):
    try:
        send_password_reset(address, token)
    except (SMTPException, OSError, ValueError, KeyError) as error:
        logger.warning(
            "Password reset email delivery failed (%s)", type(error).__name__
        )


@app.post("/auth/password-reset/request", status_code=202)
def request_password_reset(
    body: ResetRequest, background: BackgroundTasks, db: Session = Depends(db_session)
):
    now = utc_now()
    token = token_urlsafe(32)
    address = body.email.lower()
    result = db.execute(
        update(User)
        .where(
            User.email == address,
            User.email_verified.is_(True),
            or_(
                User.reset_sent_at.is_(None),
                User.reset_sent_at <= now - timedelta(minutes=1),
            ),
        )
        .values(reset_digest=sha256(token.encode()).hexdigest(), reset_sent_at=now)
    )
    db.commit()
    if result.rowcount:
        background.add_task(deliver_password_reset, address, token)
    return {
        "message": "If that address belongs to a verified account, check your inbox for a reset link."
    }


@app.post("/auth/password-reset/complete", status_code=204)
def complete_password_reset(
    body: ResetPassword,
    request: Request,
    response: Response,
    db: Session = Depends(db_session),
):
    digest = sha256(body.token.encode()).hexdigest()
    user = db.scalar(
        select(User).where(
            User.reset_digest == digest,
            User.reset_sent_at > utc_now() - timedelta(minutes=30),
        )
    )
    if not user:
        raise HTTPException(400, "This reset link is invalid or expired")
    result = db.execute(
        update(User)
        .where(User.id == user.id, User.reset_digest == digest)
        .values(
            password_hash=pwd.hash(body.password),
            reset_digest=None,
            session_version=User.session_version + 1,
        )
    )
    if not result.rowcount:
        raise HTTPException(400, "This reset link is invalid or expired")
    db.commit()
    response.delete_cookie(
        SESSION_COOKIE, httponly=True, secure=secure_cookie(request), samesite="lax"
    )


def require_verified_email(user: User):
    if not user.email_verified:
        raise HTTPException(403, "Verify your school email in My m4rk3t first")


@app.post("/auth/logout", status_code=204)
def logout(request: Request, response: Response):
    response.delete_cookie(
        SESSION_COOKIE, httponly=True, secure=secure_cookie(request), samesite="lax"
    )


@app.get("/me")
def me(response: Response, u: User = Depends(current_user)):
    response.headers["Cache-Control"] = "no-store"
    return user_out(u)


@app.patch("/me/profile")
def profile(
    body: ProfileIn, u: User = Depends(current_user), db: Session = Depends(db_session)
):
    if u.role == "vendor" and len(body.business_name.strip()) < 2:
        raise HTTPException(400, "Business name must contain at least two characters")
    u.name = body.name
    u.business_name = body.business_name if u.role == "vendor" else None
    u.bio = body.bio
    db.commit()
    return user_out(u)


@app.post("/me/business")
def create_business(
    body: BusinessIn,
    user: User = Depends(current_user),
    db: Session = Depends(db_session),
):
    name = body.business_name.strip()
    if len(name) < 2:
        raise HTTPException(400, "Business name must contain at least two characters")
    # Only the first request can create the business. Retries return the existing account.
    db.execute(
        update(User)
        .where(User.id == user.id, User.role == "customer")
        .values(role="vendor", business_name=name)
    )
    db.commit()
    return user_out(user)


class ProfileImageIn(BaseModel):
    image: str = Field(max_length=2_796_204)


def encode_photo(image: str, max_edge: int):
    try:
        raw = base64.b64decode(image, validate=True)
        if len(raw) > 2 * 1024 * 1024:
            raise HTTPException(413, "Choose a photo under 2 MB")
        with Image.open(BytesIO(raw), formats=["JPEG", "PNG", "WEBP"]) as photo:
            if photo.width * photo.height > 16_000_000 or getattr(
                photo, "is_animated", False
            ):
                raise HTTPException(400, "Choose a still photo under 16 megapixels")
            photo = ImageOps.exif_transpose(photo)
            photo.thumbnail((max_edge, max_edge))
            output = BytesIO()
            photo.convert("RGB").save(output, format="JPEG", quality=86)
        content = output.getvalue()
    except (UnidentifiedImageError, Image.DecompressionBombError, ValueError, OSError):
        raise HTTPException(400, "Choose a valid JPEG, PNG, or WebP photo")
    return content, sha256(content).hexdigest()


@app.put("/me/profile-image")
def upload_profile_image(
    body: ProfileImageIn,
    user: User = Depends(current_user),
    db: Session = Depends(db_session),
):
    content, revision = encode_photo(body.image, 512)
    if user.avatar:
        user.avatar.content = content
        user.avatar.revision = revision
    else:
        user.avatar = ProfileImage(content=content, revision=revision)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Your photo changed. Try uploading again.")
    return user_out(user)


@app.delete("/me/profile-image")
def remove_profile_image(
    user: User = Depends(current_user), db: Session = Depends(db_session)
):
    user.avatar = None
    db.commit()
    return user_out(user)


@app.get("/users/{user_id}/profile-image")
def get_profile_image(user_id: int, db: Session = Depends(db_session)):
    photo = db.get(ProfileImage, user_id)
    if not photo or db.get(User, user_id).profile_hidden:
        raise HTTPException(404, "Profile photo not found")
    return Response(
        photo.content,
        media_type="image/jpeg",
        headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"},
    )


@app.get("/users")
def search_users(search: str = "", campus: str = "", db: Session = Depends(db_session)):
    term = search.strip().lower()
    if not term:
        return []
    query = (
        select(User)
        .options(selectinload(User.avatar))
        .where(
            User.profile_hidden.is_(False),
            or_(
                func.lower(User.name).contains(term, autoescape=True),
                func.lower(User.business_name).contains(term, autoescape=True),
            ),
        )
    )
    if campus:
        query = query.where(User.campus == campus)
    return [
        user_out(user, public=True)
        for user in db.scalars(query.order_by(User.name, User.id))
    ]


def visible_profile(db: Session, user_id: int):
    user = db.get(User, user_id)
    if not user or user.profile_hidden:
        raise HTTPException(404, "Profile not found")
    return user


@app.get("/users/{user_id}")
def public_profile(user_id: int, db: Session = Depends(db_session)):
    return user_out(visible_profile(db, user_id), public=True)


def follow_summary(db: Session, user_id: int, viewer: Optional[User]):
    followers = db.scalar(
        select(func.count())
        .select_from(Follow)
        .join(User, User.id == Follow.follower_id)
        .where(Follow.followed_id == user_id, User.profile_hidden.is_(False))
    )
    following = db.scalar(
        select(func.count())
        .select_from(Follow)
        .join(User, User.id == Follow.followed_id)
        .where(Follow.follower_id == user_id, User.profile_hidden.is_(False))
    )
    return {
        "followers": followers,
        "following": following,
        "followed_by_you": viewer is not None
        and db.get(Follow, (viewer.id, user_id)) is not None,
    }


@app.get("/users/{user_id}/follow")
def get_follow_summary(
    user_id: int,
    response: Response,
    viewer: Optional[User] = Depends(optional_user),
    db: Session = Depends(db_session),
):
    if viewer is None or viewer.id != user_id:
        visible_profile(db, user_id)
    response.headers["Cache-Control"] = "no-store"
    return follow_summary(db, user_id, viewer)


@app.put("/users/{user_id}/follow")
def follow_user(
    user_id: int,
    viewer: User = Depends(current_user),
    db: Session = Depends(db_session),
):
    if viewer.id == user_id:
        raise HTTPException(400, "You cannot follow your own account")
    if viewer.profile_hidden:
        raise HTTPException(403, "Your profile is hidden")
    visible_profile(db, user_id)
    db.add(Follow(follower_id=viewer.id, followed_id=user_id))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        if db.get(Follow, (viewer.id, user_id)) is None:
            raise
    return follow_summary(db, user_id, viewer)


@app.delete("/users/{user_id}/follow")
def unfollow_user(
    user_id: int,
    viewer: User = Depends(current_user),
    db: Session = Depends(db_session),
):
    visible_profile(db, user_id)
    db.execute(
        delete(Follow).where(
            Follow.follower_id == viewer.id, Follow.followed_id == user_id
        )
    )
    db.commit()
    return follow_summary(db, user_id, viewer)


@app.get("/listings")
def listings(
    response: Response,
    search: str = "",
    category: str = "",
    campus: str = "",
    db: Session = Depends(db_session),
):
    response.headers["Cache-Control"] = "no-store"
    q = (
        select(Listing)
        .options(selectinload(Listing.photo))
        .join(User)
        .where(
            Listing.active.is_(True),
            Listing.moderated.is_(False),
            User.profile_hidden.is_(False),
        )
    )
    if search:
        term = search.strip().lower()
        q = q.where(
            or_(
                *(
                    func.lower(column).contains(term, autoescape=True)
                    for column in (
                        Listing.title,
                        Listing.description,
                        Listing.category,
                        User.business_name,
                        User.name,
                    )
                )
            )
        )
    if category:
        q = q.where(Listing.category == category)
    if campus:
        q = q.where(User.campus == campus)
    return [
        listing_out(listing)
        for listing in db.scalars(q.order_by(Listing.id.desc())).all()
    ]


@app.get("/my/listings")
def my_listings(u: User = Depends(current_user), db: Session = Depends(db_session)):
    return [
        listing_out(listing)
        for listing in db.scalars(
            select(Listing)
            .options(selectinload(Listing.photo))
            .where(Listing.vendor_id == u.id)
            .order_by(Listing.id.desc())
        ).all()
    ]


@app.get("/listings/{listing_id}/photo")
def listing_photo(
    listing_id: int,
    viewer: Optional[User] = Depends(optional_user),
    db: Session = Depends(db_session),
):
    listing = db.get(Listing, listing_id)
    if not listing or not listing.photo:
        raise HTTPException(404, "Photo not found")
    if viewer is None or viewer.id != listing.vendor_id:
        visible_listing(db, listing_id)
    return Response(
        listing.photo.content,
        media_type="image/jpeg",
        headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"},
    )


def require_public_vendor(user: User):
    require_verified_email(user)
    if user.profile_hidden:
        raise HTTPException(403, "Your profile is hidden from Discover")


def require_listing_photo(has_photo: bool):
    if not has_photo:
        raise HTTPException(400, "Upload a service photo before publishing")


def set_listing_photo(listing: Listing, image: str):
    content, revision = encode_photo(image, 1200)
    if listing.photo:
        listing.photo.content = content
        listing.photo.revision = revision
    else:
        listing.photo = ListingPhoto(content=content, revision=revision)


@app.post("/listings", status_code=201)
def create_listing(
    body: ListingIn, u: User = Depends(current_user), db: Session = Depends(db_session)
):
    if u.role != "vendor":
        raise HTTPException(403, "Vendor account required")
    if body.active:
        require_public_vendor(u)
        require_listing_photo(bool(body.photo))
    listing = Listing(vendor_id=u.id, **body.model_dump(exclude={"photo"}))
    if body.photo:
        set_listing_photo(listing, body.photo)
    db.add(listing)
    db.commit()
    return listing_out(listing)


@app.put("/listings/{listing_id}")
def update_listing(
    listing_id: int,
    body: ListingIn,
    u: User = Depends(current_user),
    db: Session = Depends(db_session),
):
    listing = db.get(Listing, listing_id)
    if not listing:
        raise HTTPException(404, "Listing not found")
    if listing.vendor_id != u.id:
        raise HTTPException(403, "Not your listing")
    active = body.active if "active" in body.model_fields_set else listing.active
    if active and not listing.active:
        require_public_vendor(u)
        require_listing_photo(bool(body.photo or listing.photo))
    if active and listing.moderated:
        raise HTTPException(403, "This service was hidden by moderation")
    if body.photo:
        set_listing_photo(listing, body.photo)
    for key, value in body.model_dump(exclude_unset=True, exclude={"photo"}).items():
        setattr(listing, key, value)
    db.commit()
    return listing_out(listing)


@app.delete("/listings/{listing_id}", status_code=204)
def delete_listing(
    listing_id: int, u: User = Depends(current_user), db: Session = Depends(db_session)
):
    listing = db.get(Listing, listing_id)
    if not listing:
        raise HTTPException(404, "Listing not found")
    if listing.vendor_id != u.id:
        raise HTTPException(403, "Not your listing")
    lock_schedules(db, u.id)
    db.execute(
        delete(AvailabilityService).where(AvailabilityService.listing_id == listing_id)
    )
    db.delete(listing)
    db.commit()


@app.patch("/listings/{listing_id}/visibility")
def change_listing_visibility(
    listing_id: int,
    body: ListingVisibility,
    user: User = Depends(current_user),
    db: Session = Depends(db_session),
):
    listing = db.get(Listing, listing_id)
    if not listing:
        raise HTTPException(404, "Listing not found")
    if listing.vendor_id != user.id:
        raise HTTPException(403, "Not your listing")
    if body.active:
        require_public_vendor(user)
        if listing.moderated:
            raise HTTPException(403, "This service was hidden by moderation")
        require_listing_photo(listing.photo is not None)
    listing.active = body.active
    db.commit()
    return listing_out(listing)


@app.get("/vendors/{vendor_id}")
def vendor(vendor_id: int, db: Session = Depends(db_session)):
    u = db.get(User, vendor_id)
    if not u or u.role != "vendor" or u.profile_hidden:
        raise HTTPException(404, "Vendor not found")
    return {
        "vendor": user_out(u, public=True),
        "listings": [
            listing_out(listing)
            for listing in u.listings
            if listing.active and not listing.moderated
        ],
    }


class AvailabilityIn(BaseModel):
    listing_id: Optional[int] = Field(default=None, gt=0)
    starts_at: AwareDatetime


class BookingIn(BaseModel):
    listing_id: int = Field(gt=0)
    slot_id: int = Field(gt=0)


class RescheduleIn(BaseModel):
    slot_id: int = Field(gt=0)


class BookingStatus(BaseModel):
    status: Literal["confirmed", "declined", "cancelled", "completed"]


class ReviewIn(BaseModel):
    rating: int = Field(ge=1, le=5)
    comment: str = Field(default="", max_length=500)


def utc_now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def utc_string(value: datetime):
    return value.replace(tzinfo=timezone.utc).isoformat()


def availability_out(slot):
    return {
        "id": slot.id,
        "starts_at": utc_string(slot.starts_at),
        "reserved": slot.reserved,
        "shared": slot.shared,
        "listing_ids": [item.listing_id for item in slot.services],
    }


def booking_out(booking, other_name):
    return {
        "id": booking.id,
        "service": booking.service,
        "starts_at": utc_string(booking.starts_at),
        "ends_at": utc_string(booking_end(booking)),
        "listing_id": booking.listing_id,
        "status": booking.status,
        "other_name": other_name,
        "rating": booking.rating,
    }


def notify(db: Session, user_id: int, message: str):
    db.add(Notification(user_id=user_id, message=message, created_at=utc_now()))


def appointment_email(db, recipient, booking, subject, reminder=False):
    if not recipient.email_verified:
        return
    starts = utc_string(booking.starts_at)
    ends = utc_string(booking_end(booking))
    db.add(
        EmailJob(
            address=recipient.email,
            subject=f"m4rk3t: {subject}",
            message=f"{booking.service}\nStarts: {starts} UTC\nEnds: {ends} UTC\nOpen My m4rk3t for details.",
            next_attempt=utc_now(),
            booking_id=booking.id if reminder else None,
            reminder_for=booking.starts_at if reminder else None,
        )
    )


def end_time(start, minutes):
    return start + timedelta(minutes=minutes)


def booking_end(booking):
    return end_time(booking.starts_at, booking.duration_minutes)


def lock_schedules(db: Session, *ids: int):
    # A write lock serializes schedule changes across SQLite and PostgreSQL.
    for user_id in sorted(set(ids)):
        db.execute(
            update(User)
            .where(User.id == user_id)
            .values(session_version=User.session_version)
            .execution_options(synchronize_session=False)
        )


def scheduled(db, user_ids, start, end, exclude=None):
    query = select(Booking).where(
        or_(Booking.vendor_id.in_(user_ids), Booking.customer_id.in_(user_ids)),
        Booking.status.in_(("requested", "confirmed")),
        Booking.starts_at < end,
        Booking.starts_at > start - timedelta(minutes=480),
    )
    if exclude is not None:
        query = query.where(Booking.id != exclude)
    return list(db.scalars(query))


def visible_listing(db, listing_id):
    listing = db.get(Listing, listing_id, populate_existing=True)
    if (
        not listing
        or not listing.active
        or listing.moderated
        or listing.vendor.profile_hidden
    ):
        raise HTTPException(404, "Service not available")
    return listing


def slot_offers(slot, listing_id):
    return slot.shared or any(
        service.listing_id == listing_id for service in slot.services
    )


def bookable_slots(db, listing, duration, exclude=None):
    slots = list(
        db.scalars(
            select(Availability)
            .where(
                Availability.vendor_id == listing.vendor_id,
                Availability.enabled.is_(True),
                Availability.reserved.is_(False),
                Availability.starts_at > utc_now(),
                or_(
                    Availability.shared.is_(True),
                    Availability.services.any(
                        AvailabilityService.listing_id == listing.id
                    ),
                ),
            )
            .order_by(Availability.starts_at)
        )
    )
    if not slots:
        return []
    bookings = scheduled(
        db,
        [listing.vendor_id],
        slots[0].starts_at,
        end_time(slots[-1].starts_at, duration),
        exclude,
    )
    return [
        {
            **availability_out(slot),
            "ends_at": utc_string(end_time(slot.starts_at, duration)),
        }
        for slot in slots
        if not any(
            booking.starts_at < end_time(slot.starts_at, duration)
            and booking_end(booking) > slot.starts_at
            for booking in bookings
        )
    ]


@app.get("/listings/{listing_id}/availability")
def listing_availability(listing_id: int, db: Session = Depends(db_session)):
    listing = visible_listing(db, listing_id)
    return bookable_slots(db, listing, listing.duration_minutes)


@app.get("/bookings/{booking_id}/availability")
def reschedule_availability(
    booking_id: int,
    user: User = Depends(current_user),
    db: Session = Depends(db_session),
):
    booking = db.get(Booking, booking_id)
    if not booking or booking.customer_id != user.id or not booking.listing_id:
        raise HTTPException(404, "Appointment not found")
    listing = visible_listing(db, booking.listing_id)
    return bookable_slots(db, listing, booking.duration_minutes, exclude=booking.id)


@app.get("/my/availability")
def my_availability(
    user: User = Depends(current_user), db: Session = Depends(db_session)
):
    slots = db.scalars(
        select(Availability)
        .where(
            Availability.vendor_id == user.id,
            Availability.enabled.is_(True),
            Availability.starts_at > utc_now(),
        )
        .order_by(Availability.starts_at)
    )
    return [availability_out(slot) for slot in slots]


@app.post("/my/availability", status_code=201)
def add_availability(
    body: AvailabilityIn,
    user: User = Depends(current_user),
    db: Session = Depends(db_session),
):
    if user.role != "vendor":
        raise HTTPException(403, "Vendor account required")
    starts_at = body.starts_at.astimezone(timezone.utc).replace(
        tzinfo=None, second=0, microsecond=0
    )
    if starts_at <= utc_now():
        raise HTTPException(400, "Choose a future time")
    lock_schedules(db, user.id)
    choices = list(db.scalars(select(Listing.id).where(Listing.vendor_id == user.id)))
    listing_id = body.listing_id
    if listing_id is None and len(choices) == 1:
        listing_id = choices[0]
    if listing_id not in choices:
        raise HTTPException(400, "Choose one of your services")
    slot = db.scalar(
        select(Availability).where(
            Availability.vendor_id == user.id,
            Availability.starts_at == starts_at,
        )
    )
    if slot is None:
        slot = Availability(vendor_id=user.id, starts_at=starts_at)
        db.add(slot)
    elif slot.enabled and slot_offers(slot, listing_id):
        raise HTTPException(409, "This service already offers that time")
    slot.enabled = True
    slot.services.append(AvailabilityService(listing_id=listing_id))
    db.commit()
    return availability_out(slot)


@app.delete("/my/availability/{slot_id}", status_code=204)
def remove_availability(
    slot_id: int,
    listing_id: Optional[int] = None,
    user: User = Depends(current_user),
    db: Session = Depends(db_session),
):
    lock_schedules(db, user.id)
    slot = db.get(Availability, slot_id)
    if not slot or slot.vendor_id != user.id or not slot.enabled or slot.reserved:
        raise HTTPException(409, "This time is reserved or no longer available")
    if listing_id is None:
        slot.services.clear()
        slot.shared = False
    else:
        choice = next(
            (item for item in slot.services if item.listing_id == listing_id), None
        )
        if choice is None:
            raise HTTPException(404, "Service time not found")
        slot.services.remove(choice)
    if not slot.services and not slot.shared:
        slot.enabled = False
    db.commit()


def claim_slot(db, listing, slot_id, customer_id, minutes, exclude=None):
    slot = db.get(Availability, slot_id)
    if (
        not slot
        or slot.vendor_id != listing.vendor_id
        or not slot.enabled
        or slot.reserved
        or slot.starts_at <= utc_now()
        or not slot_offers(slot, listing.id)
    ):
        raise HTTPException(409, "That time is no longer available for this service")
    end = end_time(slot.starts_at, minutes)
    if any(
        booking_end(booking) > slot.starts_at
        for booking in scheduled(
            db, [listing.vendor_id, customer_id], slot.starts_at, end, exclude
        )
    ):
        raise HTTPException(409, "That appointment would overlap an existing booking")
    slot.reserved = True
    return slot


@app.get("/my/bookings")
def my_bookings(
    as_vendor: bool = False,
    user: User = Depends(current_user),
    db: Session = Depends(db_session),
):
    owner = Booking.vendor_id if as_vendor else Booking.customer_id
    other = Booking.customer_id if as_vendor else Booking.vendor_id
    rows = db.execute(
        select(Booking, User)
        .join(User, User.id == other)
        .where(
            owner == user.id,
        )
        .order_by(Booking.starts_at.desc(), Booking.id.desc())
    )
    return [
        booking_out(
            booking, person.name if as_vendor else person.business_name or person.name
        )
        for booking, person in rows
    ]


@app.post("/bookings", status_code=201)
def request_booking(
    body: BookingIn,
    user: User = Depends(current_user),
    db: Session = Depends(db_session),
):
    require_verified_email(user)
    listing = visible_listing(db, body.listing_id)
    if listing.vendor_id == user.id:
        raise HTTPException(400, "Choose a service from another vendor")
    lock_schedules(db, listing.vendor_id, user.id)
    listing = visible_listing(db, body.listing_id)
    slot = claim_slot(db, listing, body.slot_id, user.id, listing.duration_minutes)
    booking = Booking(
        slot_id=slot.id,
        vendor_id=listing.vendor_id,
        customer_id=user.id,
        service=listing.title,
        listing_id=listing.id,
        starts_at=slot.starts_at,
        duration_minutes=listing.duration_minutes,
    )
    db.add(booking)
    notify(db, listing.vendor_id, f"New appointment request for {listing.title}.")
    appointment_email(db, listing.vendor, booking, "New appointment request")
    db.commit()
    return booking_out(booking, listing.vendor.business_name or listing.vendor.name)


@app.patch("/bookings/{booking_id}/reschedule")
def reschedule_booking(
    booking_id: int,
    body: RescheduleIn,
    user: User = Depends(current_user),
    db: Session = Depends(db_session),
):
    booking = db.get(Booking, booking_id)
    if not booking or booking.customer_id != user.id:
        raise HTTPException(404, "Appointment not found")
    lock_schedules(db, booking.vendor_id, user.id)
    db.refresh(booking)
    if (
        not booking.listing_id
        or booking.status not in ("requested", "confirmed")
        or booking.starts_at <= utc_now()
    ):
        raise HTTPException(409, "This appointment cannot be rescheduled")
    listing = visible_listing(db, booking.listing_id)
    slot = claim_slot(
        db, listing, body.slot_id, user.id, booking.duration_minutes, exclude=booking.id
    )
    db.get(Availability, booking.slot_id).reserved = False
    booking.slot_id = slot.id
    booking.starts_at = slot.starts_at
    booking.status = "requested"
    booking.reminder_queued = False
    notify(
        db,
        booking.vendor_id,
        f"New time requested for {booking.service}. Please confirm it.",
    )
    appointment_email(
        db, db.get(User, booking.vendor_id), booking, "Reschedule requested"
    )
    db.commit()
    return booking_out(booking, listing.vendor.business_name or listing.vendor.name)


@app.patch("/bookings/{booking_id}")
def change_booking(
    booking_id: int,
    body: BookingStatus,
    user: User = Depends(current_user),
    db: Session = Depends(db_session),
):
    booking = db.get(Booking, booking_id)
    if not booking or user.id not in (booking.vendor_id, booking.customer_id):
        raise HTTPException(404, "Appointment not found")
    lock_schedules(db, booking.vendor_id, booking.customer_id)
    db.refresh(booking)
    as_vendor = user.id == booking.vendor_id
    past = booking.starts_at <= utc_now()
    allowed = set()
    if booking.status == "requested":
        allowed = {"declined"} if as_vendor else {"cancelled"}
        if as_vendor and not past:
            allowed.add("confirmed")
    if booking.status == "confirmed":
        if not past:
            allowed = {"cancelled"}
        elif as_vendor and booking_end(booking) <= utc_now():
            allowed = {"completed"}
    if body.status not in allowed:
        raise HTTPException(409, "This appointment cannot be changed to that status")
    result = db.execute(
        update(Booking)
        .where(
            Booking.id == booking_id,
            Booking.status == booking.status,
        )
        .values(status=body.status)
    )
    if not result.rowcount:
        raise HTTPException(409, "The appointment changed. Refresh and try again.")
    if body.status in {"declined", "cancelled"}:
        db.execute(
            update(Availability)
            .where(Availability.id == booking.slot_id)
            .values(reserved=False)
        )
    other_id = booking.customer_id if as_vendor else booking.vendor_id
    notify(db, other_id, f"Your appointment for {booking.service} was {body.status}.")
    if body.status in ("confirmed", "declined", "cancelled"):
        for recipient_id in (booking.vendor_id, booking.customer_id):
            appointment_email(
                db, db.get(User, recipient_id), booking, f"Appointment {body.status}"
            )
    db.commit()
    return {"status": booking.status}


@app.post("/bookings/{booking_id}/review", status_code=201)
def review_booking(
    booking_id: int,
    body: ReviewIn,
    user: User = Depends(current_user),
    db: Session = Depends(db_session),
):
    booking = db.get(Booking, booking_id)
    if not booking or booking.customer_id != user.id:
        raise HTTPException(404, "Appointment not found")
    result = db.execute(
        update(Booking)
        .where(
            Booking.id == booking_id,
            Booking.status == "completed",
            Booking.rating.is_(None),
        )
        .values(rating=body.rating, review=body.comment.strip())
    )
    if not result.rowcount:
        raise HTTPException(
            409, "Only completed appointments can be reviewed, once per appointment"
        )
    notify(db, booking.vendor_id, f"You received a review for {booking.service}.")
    db.commit()
    return {"rating": body.rating}


@app.get("/vendors/{vendor_id}/reviews")
def vendor_reviews(vendor_id: int, db: Session = Depends(db_session)):
    vendor = db.get(User, vendor_id)
    if not vendor or vendor.role != "vendor" or vendor.profile_hidden:
        raise HTTPException(404, "Vendor not found")
    rows = db.execute(
        select(Booking, User.name)
        .join(User, User.id == Booking.customer_id)
        .where(
            Booking.vendor_id == vendor_id,
            Booking.rating.is_not(None),
            Booking.review_hidden.is_(False),
        )
        .order_by(Booking.id.desc())
    )
    return [
        {
            "id": booking.id,
            "name": name,
            "rating": booking.rating,
            "comment": booking.review,
            "service": booking.service,
        }
        for booking, name in rows
    ]


@app.get("/my/notifications")
def my_notifications(
    user: User = Depends(current_user), db: Session = Depends(db_session)
):
    rows = db.scalars(
        select(Notification)
        .where(
            Notification.user_id == user.id,
        )
        .order_by(Notification.id.desc())
    )
    return [
        {
            "id": row.id,
            "message": row.message,
            "created_at": utc_string(row.created_at),
            "read": row.read,
        }
        for row in rows
    ]


@app.patch("/my/notifications/{notification_id}", status_code=204)
def read_notification(
    notification_id: int,
    user: User = Depends(current_user),
    db: Session = Depends(db_session),
):
    result = db.execute(
        update(Notification)
        .where(
            Notification.id == notification_id,
            Notification.user_id == user.id,
        )
        .values(read=True)
    )
    if not result.rowcount:
        raise HTTPException(404, "Notification not found")
    db.commit()


class ReportIn(BaseModel):
    kind: Literal["listing", "profile", "review"]
    target_id: int = Field(gt=0)
    reason: str = Field(min_length=5, max_length=500)


class ReportDecision(BaseModel):
    action: Literal["dismiss", "hide"]


def can_moderate(user: User) -> bool:
    moderators = {
        email.strip().lower() for email in os.getenv("MODERATOR_EMAILS", "").split(",")
    }
    return user.email_verified and user.email in moderators


def moderator(user: User = Depends(current_user)):
    if not can_moderate(user):
        raise HTTPException(403, "Moderator access required")
    return user


def report_target(db, kind, target_id):
    model = {"listing": Listing, "profile": User, "review": Booking}[kind]
    return db.get(model, target_id)


@app.post("/reports", status_code=201)
def report_content(
    body: ReportIn,
    user: User = Depends(current_user),
    db: Session = Depends(db_session),
):
    require_verified_email(user)
    reason = body.reason.strip()
    if len(reason) < 5:
        raise HTTPException(400, "Describe the issue in at least five characters")
    target = report_target(db, body.kind, body.target_id)
    if body.kind == "listing":
        target = visible_listing(db, body.target_id)
        description = target.title
    elif body.kind == "profile" and target and not target.profile_hidden:
        description = target.business_name or target.name
    elif (
        body.kind == "review" and target and target.rating and not target.review_hidden
    ):
        description = f"{target.rating}/5 for {target.service}: {target.review or ''}"[
            :400
        ]
    else:
        raise HTTPException(404, "Content not found")
    db.add(
        ContentReport(
            reporter_id=user.id,
            kind=body.kind,
            target_id=body.target_id,
            reason=reason,
            description=description,
        )
    )
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "You already reported this content")
    return {"message": "Report sent"}


@app.get("/moderation/reports")
def moderation_queue(
    user: User = Depends(moderator), db: Session = Depends(db_session)
):
    return [
        {
            "id": row.id,
            "kind": row.kind,
            "description": row.description,
            "reason": row.reason,
            "target_id": row.target_id,
        }
        for row in db.scalars(
            select(ContentReport)
            .where(
                ContentReport.status == "pending",
            )
            .order_by(ContentReport.id)
            .limit(100)
        )
    ]


@app.patch("/moderation/reports/{report_id}", status_code=204)
def resolve_report(
    report_id: int,
    body: ReportDecision,
    user: User = Depends(moderator),
    db: Session = Depends(db_session),
):
    report = db.get(ContentReport, report_id)
    if not report:
        raise HTTPException(404, "Report not found")
    result = db.execute(
        update(ContentReport)
        .where(
            ContentReport.id == report_id,
            ContentReport.status == "pending",
        )
        .values(status="hidden" if body.action == "hide" else "dismissed")
    )
    if not result.rowcount:
        raise HTTPException(409, "This report was already resolved")
    if body.action == "hide":
        target = report_target(db, report.kind, report.target_id)
        if target is not None:
            if report.kind == "listing":
                target.moderated = True
                target.active = False
            elif report.kind == "profile":
                target.profile_hidden = True
            else:
                target.review_hidden = True
    db.commit()
