from pydantic import BaseModel, EmailStr, Field, field_validator


def _password_has_letter_and_digit(value: str) -> str:
    if not any(c.isalpha() for c in value) or not any(c.isdigit() for c in value):
        raise ValueError("Mật khẩu phải có ít nhất một chữ cái và một chữ số")
    return value


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class CreateEmployeeRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    display_name: str = Field(min_length=1, max_length=100)

    @field_validator("password")
    @classmethod
    def password_complexity(cls, v: str) -> str:
        return _password_has_letter_and_digit(v)


class CreateStaffRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    display_name: str = Field(min_length=1, max_length=100)
    role: str = "hlv"

    @field_validator("password")
    @classmethod
    def password_complexity(cls, v: str) -> str:
        return _password_has_letter_and_digit(v)

    @field_validator("role")
    @classmethod
    def staff_role_only(cls, v: str) -> str:
        if (v or "").strip().lower() != "hlv":
            raise ValueError("Chỉ có thể tạo tài khoản HLV")
        return "hlv"


class ConfirmPasswordRequest(BaseModel):
    password: str = Field(min_length=1, max_length=128)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=8, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)

    @field_validator("new_password")
    @classmethod
    def password_complexity(cls, v: str) -> str:
        return _password_has_letter_and_digit(v)


class VerifyEmailRequest(BaseModel):
    token: str


class UserResponse(BaseModel):
    id: str
    email: str | None
    display_name: str | None
    role: str
    email_verified: bool


class MessageResponse(BaseModel):
    message: str

