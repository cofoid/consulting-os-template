#!/usr/bin/env python3
"""Fetch a single Gmail message body to stdout.

Bound to {email}@{org}.com via hardened-workspace MCP Keychain credentials.
Companion to sync_inbox.py — bodies are not cached, fetched on demand.

Usage:
    agents/scripts/.venv/bin/python3 agents/scripts/get_inbox_message.py <message_id>
    agents/scripts/.venv/bin/python3 agents/scripts/get_inbox_message.py <message_id> --json
"""
import argparse
import base64
import json
import sys

import keyring
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

KEYCHAIN_SERVICE = "hardened-google-workspace-mcp"
KEYCHAIN_ACCOUNT = "{email}@{org}.com"


def load_credentials():
    creds_json = keyring.get_password(KEYCHAIN_SERVICE, KEYCHAIN_ACCOUNT)
    if not creds_json:
        print(
            f"Error: No credentials found in Keychain for {KEYCHAIN_ACCOUNT}.",
            file=sys.stderr,
        )
        sys.exit(1)
    d = json.loads(creds_json)
    return Credentials(
        token=d["token"],
        refresh_token=d["refresh_token"],
        token_uri=d.get("token_uri", "https://oauth2.googleapis.com/token"),
        client_id=d["client_id"],
        client_secret=d["client_secret"],
        scopes=d.get("scopes", []),
    )


def decode_part(data):
    if not data:
        return ""
    return base64.urlsafe_b64decode(data.encode("utf-8")).decode(
        "utf-8", errors="replace"
    )


def extract_body(payload):
    """Walk MIME tree, prefer text/plain, fall back to text/html."""
    text_plain = None
    text_html = None

    def walk(part):
        nonlocal text_plain, text_html
        mime = part.get("mimeType", "")
        body = part.get("body", {}) or {}
        data = body.get("data")
        if mime == "text/plain" and data and text_plain is None:
            text_plain = decode_part(data)
        elif mime == "text/html" and data and text_html is None:
            text_html = decode_part(data)
        for child in part.get("parts", []) or []:
            walk(child)

    walk(payload or {})
    return text_plain or text_html or ""


def main():
    parser = argparse.ArgumentParser(description="Fetch a Gmail message body")
    parser.add_argument("message_id")
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit a JSON object with headers + body instead of plain body text",
    )
    args = parser.parse_args()

    creds = load_credentials()
    service = build("gmail", "v1", credentials=creds)

    resp = (
        service.users()
        .messages()
        .get(userId="me", id=args.message_id, format="full")
        .execute()
    )

    headers = {
        h["name"]: h["value"]
        for h in resp.get("payload", {}).get("headers", [])
    }
    body = extract_body(resp.get("payload", {}))

    if args.json:
        out = {
            "id": args.message_id,
            "thread_id": resp.get("threadId", ""),
            "from": headers.get("From", ""),
            "to": headers.get("To", ""),
            "cc": headers.get("Cc", ""),
            "subject": headers.get("Subject", ""),
            "date": headers.get("Date", ""),
            "labels": resp.get("labelIds", []),
            "snippet": resp.get("snippet", ""),
            "body": body,
        }
        print(json.dumps(out, indent=2))
    else:
        print(f"From: {headers.get('From', '')}")
        print(f"To: {headers.get('To', '')}")
        if headers.get("Cc"):
            print(f"Cc: {headers['Cc']}")
        print(f"Subject: {headers.get('Subject', '')}")
        print(f"Date: {headers.get('Date', '')}")
        print()
        print(body)


if __name__ == "__main__":
    main()
