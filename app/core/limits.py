"""Size limits for what people send. Owner: Person 1 (shared).

Why (BE-001): a value longer than its VARCHAR column, or a password longer than bcrypt's 72 bytes, used to fail
inside the database or bcrypt with a 500. With these types it is a 422 that names the field. TEXT columns get
limits too, so one request can't store megabytes. Use the types below in request schemas instead of a bare str.
"""

from typing import Annotated, Literal

from pydantic import AfterValidator, Field

MAX_PASSWORD_BYTES = 72  # bcrypt ignores (bcrypt 5: refuses) anything longer


def _fits_bcrypt(password: str) -> str:
    if len(password.encode()) > MAX_PASSWORD_BYTES:
        raise ValueError(f"must be at most {MAX_PASSWORD_BYTES} bytes (fewer characters in Arabic or with emoji)")
    return password


# A password being set: 8+ characters, at most 72 bytes.
NewPassword = Annotated[str, Field(min_length=8, max_length=MAX_PASSWORD_BYTES), AfterValidator(_fits_bcrypt)]
# A password being checked (login, current password): only the upper bound, so old short passwords still work.
Password = Annotated[str, Field(min_length=1, max_length=MAX_PASSWORD_BYTES), AfterValidator(_fits_bcrypt)]

# The interface languages a user can pick (users.language is VARCHAR(8)).
Language = Literal["en", "ar"]

Url = Annotated[str, Field(max_length=2048)]
ShortText = Annotated[str, Field(max_length=300)]  # an address, a one-line description
Text = Annotated[str, Field(max_length=2000)]  # a review, a note, a city description
LongText = Annotated[str, Field(max_length=20000)]  # a place's verified info
