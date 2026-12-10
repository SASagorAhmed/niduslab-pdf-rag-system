"""Anonymous, browser-scoped storage for verified UI conversations."""

import json
from contextlib import contextmanager
from datetime import timezone
from typing import Annotated
from uuid import UUID, uuid4

import pymysql
from fastapi import HTTPException, Query, Request, Response
from pydantic import StringConstraints

from app.history_db import connect
from app.conversation_context import ContextTurn, WINDOW_SIZE
from app.history_pdf import conversation_pdf
from app.main import AskRequest, StrictModel, log
from app.security import allowed_cors_origins, cookie_samesite

COOKIE = "__Host-nidus-device"
DEVICE_HEADER = "X-Nidus-Device"
COOKIE_SECONDS = 365 * 24 * 60 * 60


class Title(StrictModel):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]


@contextmanager
def session(*, readonly=False):
    try:
        with connect(readonly=readonly) as cursor:
            yield cursor
    except (pymysql.MySQLError, OSError, ValueError, KeyError) as exc:
        log.warning("Chat history database unavailable (%s)", type(exc).__name__)
        raise HTTPException(503, "Chat history is temporarily unavailable.") from None


def owner(cursor, request, *, lock=False):
    device = device_id(request)
    if device:
        cursor.execute("SELECT id FROM anonymous_users WHERE device_id=%s" + (" FOR UPDATE" if lock else ""), (device,))
        return cursor.fetchone()
    return None


def _valid_uuid4(raw):
    if not isinstance(raw, str) or not raw:
        return None
    try:
        parsed = UUID(raw)
    except ValueError:
        return None
    return raw if parsed.version == 4 and str(parsed) == raw else None


def device_id(request):
    return (
        _valid_uuid4(request.cookies.get(COOKIE, ""))
        or _valid_uuid4(request.headers.get(DEVICE_HEADER, "").strip())
    )


def owned_conversation(cursor, request, conversation, *, lock=False):
    cursor.execute(
        """SELECT c.id, c.title, c.created_at, c.updated_at FROM conversations c
           JOIN anonymous_users u ON c.anonymous_user_id=u.id
           WHERE c.id=%s AND u.device_id=%s""" + (" FOR UPDATE" if lock else ""),
        (conversation, device_id(request)),
    )
    row = cursor.fetchone()
    if not row:
        raise HTTPException(404, "Conversation not found.")
    return row


def timestamp(value):
    return value.replace(tzinfo=timezone.utc).isoformat()


def dated_chat(row):
    return {**row, **{key: timestamp(row[key]) for key in ("created_at", "updated_at")}}


def load_sources_bulk(cursor, message_ids):
    if not message_ids:
        return {}
    placeholders = ",".join(["%s"] * len(message_ids))
    cursor.execute(
        f"SELECT message_id, section, page, type, label FROM message_sources WHERE message_id IN ({placeholders}) ORDER BY id",
        tuple(message_ids),
    )
    grouped = {mid: [] for mid in message_ids}
    for row in cursor.fetchall():
        mid = row.pop("message_id")
        grouped[mid].append(row)
    return grouped


def load_figures_bulk(cursor, message_ids):
    if not message_ids:
        return {}
    placeholders = ",".join(["%s"] * len(message_ids))
    cursor.execute(
        f"""SELECT message_id, figure_number, caption, pdf_page, asset_reference
            FROM message_figures WHERE message_id IN ({placeholders}) ORDER BY id""",
        tuple(message_ids),
    )
    grouped = {mid: [] for mid in message_ids}
    for row in cursor.fetchall():
        mid = row.pop("message_id")
        grouped[mid].append(row)
    return grouped


def load_conversation(request, conversation):
    with session(readonly=True) as cursor:
        chat = owned_conversation(cursor, request, conversation)
        cursor.execute(
            """SELECT id, turn_id, role, content, answer_details, created_at FROM messages
               WHERE conversation_id=%s ORDER BY id""",
            (conversation,),
        )
        rows = cursor.fetchall()
        assistant_ids = [row["id"] for row in rows if row["role"] == "assistant"]
        sources_by_msg = load_sources_bulk(cursor, assistant_ids)
        figures_by_msg = load_figures_bulk(cursor, assistant_ids)
        turns = {}
        for row in rows:
            turn_id = row["turn_id"]
            if row["role"] == "user":
                turns[turn_id] = {"id": turn_id, "question": row["content"], "created_at": timestamp(row["created_at"])}
            else:
                turns[turn_id]["answer"] = {
                    **json.loads(row["answer_details"]),
                    "answer": row["content"],
                    "sources": sources_by_msg.get(row["id"], []),
                    "figures": figures_by_msg.get(row["id"], []),
                }
                turns[turn_id]["answered_at"] = timestamp(row["created_at"])
    return {**dated_chat(chat), "turns": list(turns.values())}


def load_answer(cursor, message):
    sources = load_sources(cursor, message["id"])
    cursor.execute(
        """SELECT figure_number, caption, pdf_page, asset_reference
           FROM message_figures WHERE message_id=%s ORDER BY id""",
        (message["id"],),
    )
    return {
        **json.loads(message["answer_details"]), "answer": message["content"],
        "sources": sources, "figures": cursor.fetchall(),
    }


def load_sources(cursor, message_id):
    cursor.execute(
        "SELECT section, page, type, label FROM message_sources WHERE message_id=%s ORDER BY id",
        (message_id,),
    )
    return cursor.fetchall()


def recent_context(cursor, conversation, before_id):
    cursor.execute(
        """SELECT u.content AS question, a.content AS assistant, a.id, a.answer_details
           FROM messages u JOIN messages a
             ON a.conversation_id=u.conversation_id AND a.turn_id=u.turn_id AND a.role='assistant'
           WHERE u.conversation_id=%s AND u.role='user' AND a.id<%s
           ORDER BY u.id DESC LIMIT %s""",
        (conversation, before_id, WINDOW_SIZE),
    )
    rows = list(reversed(cursor.fetchall()))
    sources_by_msg = load_sources_bulk(cursor, [row["id"] for row in rows])
    results = []
    for row in rows:
        details = json.loads(row["answer_details"])
        results.append(ContextTurn(
            question=row["question"], sources=tuple(sources_by_msg.get(row["id"], [])),
            clarification=details.get("clarification"),
            search_interpretation=details.get("search_interpretation"),
            insufficient=details.get("insufficient", False),
            assistant="\n".join(filter(None, (details.get("conversational_reply"), row["assistant"]))),
        ))
    return tuple(results)


def attach_history(application, answer_question):
    @application.middleware("http")
    async def history_response(request, call_next):
        if not request.url.path.startswith("/ui/history"):
            return await call_next(request)
        if request.method != "OPTIONS":
            sec_fetch_site = request.headers.get("sec-fetch-site")
            origin = (request.headers.get("origin") or "").rstrip("/")
            if sec_fetch_site not in (None, "same-origin", "none"):
                if not origin or origin not in allowed_cors_origins():
                    return Response(status_code=403, headers={"Cache-Control": "no-store"})
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        return response

    @application.get("/ui/history")
    def list_conversations(request: Request, response: Response, q: str = Query("", max_length=255)):
        with session() as cursor:
            user = owner(cursor, request)
            device = device_id(request)
            if user is None:
                device = device or str(uuid4())
                cursor.execute("INSERT IGNORE INTO anonymous_users (device_id) VALUES (%s)", (device,))
                cursor.execute("SELECT id FROM anonymous_users WHERE device_id=%s", (device,))
                user = cursor.fetchone()
            else:
                cursor.execute("UPDATE anonymous_users SET last_seen_at=UTC_TIMESTAMP(6) WHERE id=%s", (user["id"],))
            cursor.execute(
                """SELECT c.id, c.title, c.created_at, c.updated_at FROM conversations c WHERE c.anonymous_user_id=%s
                   AND (%s='' OR INSTR(c.title,%s)>0 OR EXISTS (
                       SELECT 1 FROM messages m WHERE m.conversation_id=c.id
                       AND m.role='user' AND INSTR(m.content,%s)>0
                   )) ORDER BY c.updated_at DESC, c.id DESC""",
                (user["id"], q, q, q),
            )
            rows = cursor.fetchall()
        response.set_cookie(
            COOKIE, device, max_age=COOKIE_SECONDS, secure=True, httponly=True, samesite=cookie_samesite()
        )
        response.headers[DEVICE_HEADER] = device
        return [dated_chat(row) for row in rows]

    @application.delete("/ui/history", status_code=204)
    def clear_history(request: Request):
        with session() as cursor:
            user = owner(cursor, request, lock=True)
            if user is None:
                raise HTTPException(401, "Initialize chat history first.")
            cursor.execute("DELETE FROM conversations WHERE anonymous_user_id=%s", (user["id"],))

    @application.put("/ui/history/{conversation_id}", status_code=204)
    def create_conversation(conversation_id: UUID, request: Request):
        conversation = str(conversation_id)
        with session() as cursor:
            user = owner(cursor, request, lock=True)
            if user is None:
                raise HTTPException(401, "Initialize chat history first.")
            cursor.execute(
                """INSERT INTO conversations (id, anonymous_user_id, title) VALUES (%s, %s, %s)
                   ON DUPLICATE KEY UPDATE id=id""",
                (conversation, user["id"], "New conversation"),
            )
            owned_conversation(cursor, request, conversation)

    @application.get("/ui/history/{conversation_id}")
    def restore(conversation_id: UUID, request: Request):
        return load_conversation(request, str(conversation_id))

    @application.get("/ui/history/{conversation_id}/export.pdf")
    def export_pdf(conversation_id: UUID, request: Request):
        chat = load_conversation(request, str(conversation_id))
        try:
            content = conversation_pdf(chat)
        except (RuntimeError, ValueError) as exc:
            log.warning("Chat PDF could not be generated (%s)", type(exc).__name__)
            raise HTTPException(500, "The conversation PDF could not be generated.") from None
        return Response(content, media_type="application/pdf", headers={
            "Content-Disposition": f'attachment; filename="niduslab-{conversation_id}.pdf"',
        })

    @application.patch("/ui/history/{conversation_id}", status_code=204)
    def rename(conversation_id: UUID, body: Title, request: Request):
        conversation = str(conversation_id)
        with session() as cursor:
            owned_conversation(cursor, request, conversation, lock=True)
            cursor.execute(
                "UPDATE conversations SET title=%s, updated_at=UTC_TIMESTAMP(6) WHERE id=%s",
                (body.title, conversation),
            )

    @application.delete("/ui/history/{conversation_id}", status_code=204)
    def delete(conversation_id: UUID, request: Request):
        conversation = str(conversation_id)
        with session() as cursor:
            owned_conversation(cursor, request, conversation, lock=True)
            cursor.execute("DELETE FROM conversations WHERE id=%s", (conversation,))

    @application.put("/ui/history/{conversation_id}/turns/{turn_id}")
    def send(conversation_id: UUID, turn_id: UUID, body: AskRequest, request: Request):
        conversation, turn = str(conversation_id), str(turn_id)
        with session() as cursor:
            current = owned_conversation(cursor, request, conversation, lock=True)
            cursor.execute(
                """SELECT id, role, content, answer_details FROM messages
                   WHERE conversation_id=%s AND turn_id=%s ORDER BY id""",
                (conversation, turn),
            )
            previous = cursor.fetchall()
            if previous and previous[0]["content"] != body.question:
                raise HTTPException(409, "This turn already has a different question.")
            if len(previous) == 2:
                return load_answer(cursor, previous[1])
            message_id = previous[0]["id"] if previous else None
            if not previous:
                cursor.execute("SELECT id FROM messages WHERE conversation_id=%s LIMIT 1", (conversation,))
                first = cursor.fetchone() is None
                cursor.execute(
                    "INSERT INTO messages (conversation_id, turn_id, role, content) VALUES (%s,%s,'user',%s)",
                    (conversation, turn, body.question),
                )
                message_id = cursor.lastrowid
                title = body.question[:255] if first and current["title"] == "New conversation" else current["title"]
                cursor.execute(
                    "UPDATE conversations SET title=%s, updated_at=UTC_TIMESTAMP(6) WHERE id=%s",
                    (title, conversation),
                )
            history = recent_context(cursor, conversation, message_id)

        answer, figures = answer_question(body, request, history)
        result = answer.model_dump()
        content, sources = result.pop("answer"), result.pop("sources")
        with session() as cursor:
            owned_conversation(cursor, request, conversation, lock=True)
            cursor.execute(
                """SELECT id, content, answer_details FROM messages
                   WHERE conversation_id=%s AND turn_id=%s AND role='assistant'""",
                (conversation, turn),
            )
            existing = cursor.fetchone()
            if existing:
                return load_answer(cursor, existing)
            cursor.execute(
                """INSERT INTO messages (conversation_id, turn_id, role, content, answer_details)
                   VALUES (%s,%s,'assistant',%s,%s)""",
                (conversation, turn, content, json.dumps(result, ensure_ascii=False)),
            )
            message = cursor.lastrowid
            if sources:
                cursor.executemany(
                    """INSERT INTO message_sources (message_id, section, page, type, label)
                       VALUES (%(message_id)s,%(section)s,%(page)s,%(type)s,%(label)s)""",
                    [{**source, "message_id": message} for source in sources],
                )
            if figures:
                cursor.executemany(
                    """INSERT INTO message_figures (message_id, figure_number, caption, pdf_page, asset_reference)
                       VALUES (%(message_id)s,%(figure_number)s,%(caption)s,%(pdf_page)s,%(asset_reference)s)""",
                    [{**figure, "message_id": message} for figure in figures],
                )
            cursor.execute("UPDATE conversations SET updated_at=UTC_TIMESTAMP(6) WHERE id=%s", (conversation,))
        return {**result, "answer": content, "sources": sources, "figures": figures}
