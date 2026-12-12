#!/usr/bin/env python3
"""scarica_fantacalcio.py

Automazione con Playwright per leghe.fantacalcio.it usando Chrome/Edge installati
localmente e un profilo persistente (.pw_profile/) per mantenere la sessione
autenticata senza salvare password nel codice.

Modalita' d'uso:
    1. Primo accesso ed esplorazione (apre il browser visibile, registra le
       risposte JSON interne mentre effettui il login e navighi nella lega):
           python scarica_fantacalcio.py --esplora

    2. Apertura diretta di una pagina della lega con sessione gia' salvata:
           python scarica_fantacalcio.py --url "https://leghe.fantacalcio.it/NOME_LEGA/calendario"
"""

import argparse
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

BASE_DIR = Path(__file__).resolve().parent
PROFILE_DIR = BASE_DIR / ".pw_profile"
CAPTURE_DIR = BASE_DIR / "fantacalcio_capture"
DEFAULT_URL = "https://leghe.fantacalcio.it/"


def launch_context(playwright, headless: bool):
    """Avvia un contesto browser persistente usando Chrome o Edge di sistema."""
    PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    last_error = None
    for channel in ("chrome", "msedge"):
        try:
            return playwright.chromium.launch_persistent_context(
                user_data_dir=str(PROFILE_DIR),
                channel=channel,
                headless=headless,
                viewport={"width": 1440, "height": 900},
                ignore_default_args=["--enable-automation"],
            )
        except Exception as exc:
            last_error = exc
    raise RuntimeError(
        "Impossibile avviare Chrome o Edge tramite Playwright."
    ) from last_error


def safe_filename(url: str, index: int) -> str:
    """Genera un nome file leggibile e univoco per una risposta JSON."""
    parsed = urlparse(url)
    path_part = re.sub(r"[^a-zA-Z0-9_-]+", "_", parsed.path.strip("/")) or "root"
    path_part = path_part[:60]
    url_hash = hashlib.sha1(url.encode("utf-8")).hexdigest()[:8]
    return f"{index:03d}_{path_part}_{url_hash}.json"


def summarize_json(data) -> str:
    """Restituisce una breve descrizione della struttura JSON catturata."""
    if isinstance(data, dict):
        keys = list(data.keys())[:8]
        extra = "..." if len(data) > 8 else ""
        return f"dict({len(data)}): {keys}{extra}"
    if isinstance(data, list):
        return f"list({len(data)})"
    return type(data).__name__


def attach_json_recorder(page, captured: list):
    """Registra tutte le risposte JSON provenienti da fantacalcio.it."""
    CAPTURE_DIR.mkdir(parents=True, exist_ok=True)

    def handle_response(response):
        url = response.url
        if "fantacalcio.it" not in url:
            return
        content_type = (response.headers.get("content-type") or "").lower()
        if "json" not in content_type:
            return
        try:
            data = response.json()
        except Exception:
            return

        idx = len(captured) + 1
        filename = safe_filename(url, idx)
        out_path = CAPTURE_DIR / filename
        out_path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        entry = {
            "index": idx,
            "status": response.status,
            "url": url,
            "file": filename,
            "shape": summarize_json(data),
        }
        captured.append(entry)
        print(f"[JSON #{idx:03d}] {response.status} {url} -> {entry['shape']}")

    page.on("response", handle_response)


def save_summary(captured: list):
    """Salva l'indice delle risposte JSON catturate."""
    if not captured:
        return
    summary_path = CAPTURE_DIR / "summary.json"
    summary_path.write_text(
        json.dumps(captured, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"\nSalvate {len(captured)} risposte JSON in: {CAPTURE_DIR}")
    print(f"Riepilogo: {summary_path}")


def run(url: str, explore: bool, headless: bool, cdp_port: int | None):
    """Esegue la sessione Playwright e salva le risposte JSON intercettate."""
    captured = []
    with sync_playwright() as p:
        browser = None
        if cdp_port is not None:
            browser = p.chromium.connect_over_cdp(f"http://127.0.0.1:{cdp_port}")
            context = browser.contexts[0]
        else:
            context = launch_context(p, headless=headless)

        page = context.pages[0] if context.pages else context.new_page()
        for existing_page in context.pages:
            attach_json_recorder(existing_page, captured)
        context.on("page", lambda new_page: attach_json_recorder(new_page, captured))

        if cdp_port is None or url != DEFAULT_URL:
            print(f"Apertura {url} ...")
            page.goto(url, wait_until="domcontentloaded")

        if explore:
            print(
                "\nModalita' esplorazione attiva:\n"
                "1. Se richiesto, effettua il login nel browser aperto.\n"
                "2. Apri la tua lega e visita le sezioni che vuoi automatizzare\n"
                "   (es. Calendario/Risultati di una giornata, Classifica, Rose).\n"
                "3. Quando hai finito, torna qui e premi Invio.\n"
            )
            try:
                input("Premi Invio per terminare e salvare il riepilogo... ")
            except (EOFError, KeyboardInterrupt):
                pass
        else:
            page.wait_for_load_state("networkidle", timeout=20000)

        save_summary(captured)
        if browser is not None:
            browser.close()
        else:
            context.close()


def main():
    parser = argparse.ArgumentParser(
        description="Automazione Playwright per leghe.fantacalcio.it"
    )
    parser.add_argument(
        "--url",
        default=DEFAULT_URL,
        help=f"URL iniziale da aprire (default: {DEFAULT_URL})",
    )
    parser.add_argument(
        "--esplora",
        action="store_true",
        help="Mantiene il browser aperto per login manuale e cattura chiamate JSON.",
    )
    parser.add_argument(
        "--headless",
        action="store_true",
        help="Esegue il browser senza finestra visibile (solo con sessione gia' attiva).",
    )
    parser.add_argument(
        "--cdp",
        type=int,
        default=None,
        help="Porta di debug remoto Chrome (es. 9222) per collegarsi a un browser gia' avviato.",
    )
    args = parser.parse_args()

    if args.esplora and args.headless:
        parser.error("--esplora richiede la finestra visibile (non usare --headless).")

    run(
        url=args.url,
        explore=args.esplora,
        headless=args.headless,
        cdp_port=args.cdp,
    )


if __name__ == "__main__":
    main()
