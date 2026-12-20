"""Authorisation shared by catalogue, file delivery and translation."""
from .api import public_fields


def owns(row, who):
    if not who:
        return False
    owner = row.get("owner_id")
    # The original Studio key only owns the unclaimed legacy collection.
    return (owner == who.get("id") if owner is not None
            else who.get("id") is None and who.get("role") == "teacher")


def public(row):
    return row.get("status") == "READY" and row.get("score_access") == "PUBLIC"


def can_manage(row, who):
    return owns(row, who) or bool(who and who.get("role") == "admin" and public(row))


def can_see(row, who):
    return public(row) or owns(row, who)


def present(row, who):
    data = public_fields(row, can_manage(row, who))
    if not owns(row, who) and row.get("video_access") != "PUBLIC":
        data = {k:v for k,v in data.items() if not k.startswith("video_")}
        data["video_verified"] = False
    return data


def participant(entry, who):
    return bool(who and who.get("id") is not None and (
        (who.get("role") == "student" and entry.get("student_id") == who["id"]) or
        (who.get("role") == "teacher" and entry.get("teacher_id") == who["id"])))
