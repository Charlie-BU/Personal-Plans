"""Select proactive reminders from a verified Personal-Plans agenda."""

import datetime as dt
import hashlib
import json
import sys

from model import PlanError, encode, instant, require, temporal, zone

OPEN = {"pending", "in_progress", "blocked"}
IMPORTANT = {"important_urgent", "important_not_urgent"}


def select(agenda, timezone, channel, *, evening=False, feedback_ids=(),
           acknowledged=(), lead_days=1, overdue_days=7):
    require(agenda.get("status") == "ok" and agenda.get("complete") is True,
            "A complete verified agenda is required")
    require(type(lead_days) is int and 0 <= lead_days <= 30
            and type(overdue_days) is int and 1 <= overdue_days <= 30,
            "Invalid follow-up window")
    now = instant(agenda["as_of"])
    today = now.astimezone(zone(timezone)).date()
    first = today - dt.timedelta(days=overdue_days)
    last = today + dt.timedelta(days=lead_days)
    require(agenda["from"] <= first.isoformat() and agenda["to"] >= last.isoformat(),
            "Agenda does not cover the follow-up window")
    require(isinstance(channel, str) and bool(channel.strip()), "Channel required")
    feedback_ids = set(feedback_ids)
    acknowledged = set(acknowledged)
    items = []
    for record in agenda["items"]:
        if record["status"] not in OPEN:
            continue
        due = record.get("due_at")
        deadline = temporal(due, record["timezone"], True)
        due_day = deadline.astimezone(zone(timezone)).date() if deadline else None
        kind = None
        anchor = today.isoformat()
        if deadline and first <= due_day <= today and now > deadline:
            kind = "overdue"
        elif evening and record["id"] not in feedback_ids:
            schedule = (record.get("schedule") or {}).get("start")
            window = (record.get("time_window") or {}).get("date")
            scheduled_at = temporal(schedule or window, record["timezone"])
            scheduled_day = scheduled_at.astimezone(zone(timezone)).date() if scheduled_at else None
            if today in {due_day, scheduled_day}:
                kind = "missing_progress"
        if not kind and (deadline and now <= deadline and today <= due_day <= last
                         and record["priority"]["quadrant"] in IMPORTANT):
            kind = "upcoming"
        if kind in {"overdue", "upcoming"}:
            anchor = due if len(due) == 10 else deadline.astimezone(dt.timezone.utc).isoformat()
        if kind:
            key = hashlib.sha256(encode([record["id"], kind, anchor, channel])).hexdigest()
            if key not in acknowledged:
                items.append({"record_id": record["id"], "kind": kind, "key": key})
    return {"snapshot": agenda["snapshot"], "items": items}


if __name__ == "__main__":
    try:
        print(json.dumps(select(**json.load(sys.stdin)), ensure_ascii=False))
    except (PlanError, ValueError, TypeError, KeyError) as error:
        sys.exit(str(error))
