def truncate_with_notice(text: str, max_len: int) -> str:
    if max_len <= 0:
        return ""
    notice = "…[truncado]"
    if len(text) <= max_len:
        return text
    if max_len <= len(notice):
        return notice[:max_len]
    return text[: max_len - len(notice)] + notice
