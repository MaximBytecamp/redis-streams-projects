def short_id(entry_id: str | None) -> str:
    if not entry_id:
        return "none"
    return "..." + entry_id[-8:]
