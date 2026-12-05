from uuid import UUID

from fastapi import HTTPException


def get_user(token: str) -> str:
    if not token or not token.startswith("standalone:"):
        raise HTTPException(status_code=401, detail="Локальный профиль не найден.")
    try:
        profile_id = UUID(token.split(":", 1)[1])
    except (ValueError, AttributeError):
        raise HTTPException(status_code=401, detail="Недействительный локальный профиль.")
    return f"standalone:{profile_id}"