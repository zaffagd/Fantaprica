import argparse
import base64
import re
import time
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]

BASE_QUERY = "(from:dertrillo@tin.it OR from:alessandro.brilli@cicognani.it) has:attachment"
BASE_OUTPUT_DIR = Path("allegati_gmail")
CREDENTIALS_FILE = Path("credentials.json")
TOKEN_FILE = Path("token.json")


def get_gmail_service():
    creds = None
    if TOKEN_FILE.exists():
        creds = Credentials.from_authorized_user_file(str(TOKEN_FILE), SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not CREDENTIALS_FILE.exists():
                raise FileNotFoundError(
                    f"File '{CREDENTIALS_FILE}' non trovato. Scaricalo da Google Cloud Console."
                )
            flow = InstalledAppFlow.from_client_secrets_file(str(CREDENTIALS_FILE), SCOPES)
            creds = flow.run_local_server(port=0)
        TOKEN_FILE.write_text(creds.to_json(), encoding="utf-8")
    return build("gmail", "v1", credentials=creds)


def sanitize_filename(name: str) -> str:
    return re.sub(r'[\\/*?:"<>|]', "_", name).strip()


def build_query(after: str | None, before: str | None, extra_query: str | None) -> str:
    parts = [BASE_QUERY]
    if after:
        parts.append(f"after:{after.replace('-', '/')}")
    if before:
        parts.append(f"before:{before.replace('-', '/')}")
    if extra_query:
        parts.append(extra_query.strip())
    return " ".join(parts)


def save_attachments_from_parts(
    service, msg_id: str, parts: list, target_dir: Path, prefix: str
) -> int:
    saved_count = 0
    for part in parts:
        filename = part.get("filename")
        body = part.get("body", {})
        attachment_id = body.get("attachmentId")
        data = body.get("data")

        if filename and filename != "_Certification_.htm" and (attachment_id or data):
            safe_name = sanitize_filename(filename)
            out_path = target_dir / f"{prefix}_{safe_name}"
            if out_path.exists():
                print(f"Già presente, salto: {out_path}")
            else:
                if attachment_id:
                    for attempt in range(4):
                        try:
                            att = (
                                service.users()
                                .messages()
                                .attachments()
                                .get(userId="me", messageId=msg_id, id=attachment_id)
                                .execute()
                            )
                            break
                        except HttpError as err:
                            if err.resp.status in (403, 429) and attempt < 3:
                                wait_s = 25 * (attempt + 1)
                                print(f"Rate limit Gmail, attendo {wait_s}s...")
                                time.sleep(wait_s)
                            else:
                                raise
                    file_bytes = base64.urlsafe_b64decode(att["data"])
                    time.sleep(0.25)
                else:
                    file_bytes = base64.urlsafe_b64decode(data)

                out_path.write_bytes(file_bytes)
                print(f"Salvato: {out_path}")
                saved_count += 1

        if part.get("parts"):
            saved_count += save_attachments_from_parts(
                service, msg_id, part["parts"], target_dir, prefix
            )
    return saved_count


def parse_args():
    parser = argparse.ArgumentParser(
        description="Scarica allegati da Gmail per intervallo temporale in cartelle dedicate."
    )
    parser.add_argument(
        "--stagione",
        required=True,
        help="Nome della sottocartella di stagione (es. 2025-2026)",
    )
    parser.add_argument(
        "--dopo",
        help="Data inizio inclusiva nel formato YYYY/MM/DD (es. 2025/08/01)",
    )
    parser.add_argument(
        "--prima",
        help="Data fine esclusiva nel formato YYYY/MM/DD (es. 2026/06/01)",
    )
    parser.add_argument(
        "--query",
        help="Filtro aggiuntivo opzionale in sintassi Gmail (es. Campionato oppure Mundialito)",
    )
    return parser.parse_args()


def main():
    args = parse_args()
    season_folder = sanitize_filename(args.stagione)
    target_dir = BASE_OUTPUT_DIR / season_folder
    target_dir.mkdir(parents=True, exist_ok=True)

    query = build_query(args.dopo, args.prima, args.query)
    service = get_gmail_service()

    messages = []
    page_token = None
    while True:
        resp = (
            service.users()
            .messages()
            .list(userId="me", q=query, pageToken=page_token)
            .execute()
        )
        messages.extend(resp.get("messages", []))
        page_token = resp.get("nextPageToken")
        if not page_token:
            break

    print(f"Cartella destinazione: {target_dir}")
    print(f"Query applicata: [{query}]")
    print(f"Messaggi trovati: {len(messages)}")

    total_saved = 0
    for item in messages:
        msg_id = item["id"]
        for attempt in range(4):
            try:
                msg = service.users().messages().get(userId="me", id=msg_id, format="full").execute()
                break
            except HttpError as err:
                if err.resp.status in (403, 429) and attempt < 3:
                    wait_s = 25 * (attempt + 1)
                    print(f"Rate limit Gmail (messaggio), attendo {wait_s}s...")
                    time.sleep(wait_s)
                else:
                    raise
        internal_date = msg.get("internalDate", msg_id)
        prefix = str(internal_date)[:10]
        payload = msg.get("payload", {})
        parts = payload.get("parts", [])
        if parts:
            total_saved += save_attachments_from_parts(service, msg_id, parts, target_dir, prefix)

    print(f"Completato. Nuovi allegati salvati in '{target_dir}': {total_saved}")


if __name__ == "__main__":
    main()