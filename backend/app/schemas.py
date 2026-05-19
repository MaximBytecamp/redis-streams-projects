from pydantic import BaseModel


class CommandResult(BaseModel):
    ok: bool = True
    message: str
