from enum import Enum
from starlette.config import Config
from string import ascii_letters, digits, punctuation

config = Config()

PASSWORD_MIN_LENGTH: int = config("PASSWORD_MIN_LENGTH", cast=int, default=6)
PASSWORD_MAX_LENGTH: int = config("PASSWORD_MAX_LENGTH", cast=int, default=32)
PASSWORD_CHARS = "".join([ascii_letters, digits, punctuation])


class ErrorCode(str, Enum):
    INVALID_CLIENT_ID = "INVALID CLIENT ID"
    INVALID_CODE = "INVALID CODE"
    INVALID_CLIENT_SECRET = "INVALID CLIENT SECRET"
    USER_DOES_NOT_EXIST = "USER DOES NOT EXIST"
    LOGIN_BAD_CREDENTIALS = "LOGIN BAD CREDENTIALS"
    LOGIN_USER_NOT_VERIFIED = "LOGIN_USER_NOT_VERIFIED"
    ROLE_DOES_NOT_EXIST = "ROLE DOES NOT EXIST"
    USER_DOES_NOT_HAVE_PERMISSION = "USER DOES NOT HAVE REQUIRED PERMISSION"
