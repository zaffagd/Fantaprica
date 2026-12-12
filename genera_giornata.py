#!/usr/bin/env python3
"""genera_giornata.py

Script riutilizzabile per estrarre i dati della giornata dagli allegati Gmail
e generare il file HTML corrispondente per il campionato Fantaprica.

Uso:
    python genera_giornata.py --stagione 2025-2026 --giornata 13
"""

import argparse
import glob
import os
import re
import sys
from pathlib import Path

ITALIAN_MONTHS = {
    1: "Gennaio",
    2: "Febbraio",
    3: "Marzo",
    4: "Aprile",
    5: "Maggio",
    6: "Giugno",
    7: "Luglio",
    8: "Agosto",
    9: "Settembre",
    10: "Ottobre",
    11: "Novembre",
    12: "Dicembre",
}

CANONICAL_TEAMS = {
    "a.c. equinox": "A.C. Equinox",
    "ac equinox": "A.C. Equinox",
    "equinox": "A.C. Equinox",
    "a.c. lemonsoda": "A.C. Lemonsoda",
    "ac lemonsoda": "A.C. Lemonsoda",
    "lemonsoda": "A.C. Lemonsoda",
    "f.c. azulgrana": "F.C. Azulgrana",
    "fc azulgrana": "F.C. Azulgrana",
    "azulgrana": "F.C. Azulgrana",
    "f.c. fuss": "F.C. Fuss",
    "fc fuss": "F.C. Fuss",
    "fuss": "F.C. Fuss",
    "f.c. borgorosso": "F.C. Borgorosso",
    "fc borgorosso": "F.C. Borgorosso",
    "borgorosso": "F.C. Borgorosso",
    "f.c. gotto": "F.C. Gotto",
    "fc gotto": "F.C. Gotto",
    "gotto": "F.C. Gotto",
    "f.t. merengues": "F.T. Merengues",
    "ft merengues": "F.T. Merengues",
    "merengues": "F.T. Merengues",
    "f.t. meregues": "F.T. Merengues",
    "meregues": "F.T. Merengues",
    "nonloso": "Nonloso",
    "non lo so": "Nonloso",
    "s.s. serenissimi": "S.S. Serenissimi",
    "ss serenissimi": "S.S. Serenissimi",
    "serenissimi": "S.S. Serenissimi",
}

KNOWN_PLAYER_NAMES = {
    "SOULE' M.": "Soulè",
    "SOULE M.": "Soulè",
    "SOULE'": "Soulè",
    "SOULE": "Soulè",
    "BERNABE' A.": "Bernabè",
    "BERNABE A.": "Bernabè",
    "BERNABE'": "Bernabè",
    "BERNABE": "Bernabè",
    "DODO": "Dodò",
    "KONE' M.": "Konè M.",
    "KONE M.": "Konè M.",
    "KONE'": "Konè M.",
    "KONE": "Konè M.",
    "LAURIENTE' A.": "Laurientè",
    "LAURIENTE A.": "Laurientè",
    "LAURIENTE'": "Laurientè",
    "LAURIENTE": "Laurientè",
    "IMMOBILE C.": "Immobile",
    "PELLEGRINO M.": "Pellegrino M.",
    "DAVID J.": "David J.",
    "FERGUSON E.": "Ferguson E.",
    "FERGUSON L.": "Ferguson L.",
    "PAZ N.": "Paz N.",
    "THURAM K.": "Thuram K.",
    "THURAM M.": "Thuram M.",
    "ESPOSITO S.": "Esposito S.",
    "ESPOSITO F.": "Esposito F.",
    "BASTONI A.": "Bastoni A.",
    "RRAHMANI A.": "Rrahmani A.",
    "MANCINI G.": "Mancini G.",
    "ZAPATA D.": "Zapata D.",
    "ADAMS C.": "Adams C.",
    "MILINKOVIC V.": "Milinkovic V.",
    "FOFANA Y.": "Fofana Y.",
    "RAMON J.": "Ramon J.",
    "RICCI S.": "Ricci S.",
    "SUCIC P.": "Sucic P.",
    "CASTRO S.": "Castro",
    "DI LORENZO G.": "Di Lorenzo",
    "DI GREGORIO M.": "Di Gregorio",
    "CARLOS AUGUSTO": "Carlos Augusto",
    "LOFTUS-CHEEK R.": "Loftus-Cheek",
    "DE KETELAERE C.": "De Ketelaere",
    "DE GEA D.": "De Gea",
    "DE BRUYNE K.": "De Bruyne",
    "DE WINTER K.": "De Winter",
    "NORTON-CUFFY B.": "Norton-Cuffy",
    "NUNO TAVARES": "Nuno Tavares",
    "DA CUNHA L.": "Da Cunha",
}


def normalize_team_name(raw_name: str) -> str:
    cleaned = raw_name.strip().lower()
    cleaned = re.sub(r"\s+", " ", cleaned)
    for k, v in CANONICAL_TEAMS.items():
        if k in cleaned:
            return v
    return raw_name.strip()


def build_historical_names_dict(campionato_dir: Path) -> dict:
    names_dict = {}
    if not campionato_dir.exists():
        return names_dict

    for html_file in sorted(campionato_dir.glob("giornata-*.html")):
        try:
            content = html_file.read_text(encoding="utf-8")
        except Exception:
            continue
        chips = re.findall(
            r'<span class="player-chip[^"]*">\s*([^<]+?)\s*<span class="player-score">',
            content,
        )
        for chip in chips:
            chip_clean = chip.strip()
            # Chiavi normalizzate per matching robusto
            norm_key = re.sub(
                r"[^a-z0-9]",
                "",
                chip_clean.lower()
                .replace("è", "e")
                .replace("é", "e")
                .replace("ò", "o")
                .replace("à", "a")
                .replace("ù", "u")
                .replace("ì", "i"),
            )
            names_dict[norm_key] = chip_clean
    return names_dict


def normalize_player_name(raw_name: str, historical_dict: dict) -> str:
    clean = re.sub(r"\[CAP\]", "", raw_name).strip()

    # 1. Controllo dizionario esatto
    if clean in KNOWN_PLAYER_NAMES:
        return KNOWN_PLAYER_NAMES[clean]

    # 2. Controllo storico partite precedenti
    norm_full = re.sub(r"[^a-z0-9]", "", clean.lower())
    if norm_full in historical_dict:
        return historical_dict[norm_full]

    # Senza eventuale iniziale finale es. "DI GREGORIO M." -> "DI GREGORIO"
    no_init = re.sub(r"\s+[A-Z]\.?$", "", clean)
    norm_no_init = re.sub(r"[^a-z0-9]", "", no_init.lower())
    if norm_no_init in historical_dict:
        return historical_dict[norm_no_init]

    # 3. Fallback formattazione standard
    # Mantieni l'iniziale se presente (es. "COGNOME X.")
    parts = clean.split()
    if len(parts) > 1 and len(parts[-1].rstrip(".")) == 1:
        surname = " ".join(parts[:-1]).title()
        initial = parts[-1].rstrip(".").upper() + "."
        return f"{surname} {initial}"
    return clean.title()


def find_files_for_giornata(allegati_dir: Path, giornata: int) -> tuple[Path, Path, Path]:
    if not allegati_dir.exists():
        raise FileNotFoundError(f"Cartella allegati non trovata: {allegati_dir}")

    all_files = list(allegati_dir.iterdir())

    ris_pattern = re.compile(rf"Ris\.?0*{giornata}[\^.\s]*[gG]*[\.,]+Cam\.", re.IGNORECASE)
    cl_pattern = re.compile(rf"Cl\.?0*{giornata}[\^.\s]*[gG]*[\.,]+Cam\.", re.IGNORECASE)
    det_pattern = re.compile(rf"Dettaglio\s*0*{giornata}[\^.\s]*[gG]+[\.,]+Cam\.", re.IGNORECASE)

    ris_files = [f for f in all_files if ris_pattern.search(f.name) and f.suffix.lower() in (".html", ".htm")]
    cl_files = [f for f in all_files if cl_pattern.search(f.name) and f.suffix.lower() in (".html", ".htm")]
    det_files = [f for f in all_files if det_pattern.search(f.name) and f.suffix.lower() in (".html", ".htm")]
    if not det_files:
        det_fallback = re.compile(rf"Dettaglio\s*0*{giornata}[\^.\s]*[gG]+[\.,]+", re.IGNORECASE)
        det_files = [
            f for f in all_files
            if det_fallback.search(f.name) and "mun" not in f.name.lower() and f.suffix.lower() in (".html", ".htm")
        ]
        if not det_files and giornata > 9:
            det_files = [
                f for f in all_files
                if det_fallback.search(f.name) and f.suffix.lower() in (".html", ".htm")
            ]

    if not ris_files:
        raise FileNotFoundError(f"File Risultati per la giornata {giornata} non trovato in {allegati_dir}")
    if not cl_files:
        raise FileNotFoundError(f"File Classifica per la giornata {giornata} non trovato in {allegati_dir}")
    if not det_files:
        raise FileNotFoundError(f"File Dettaglio per la giornata {giornata} non trovato in {allegati_dir}")

    return ris_files[0], cl_files[0], det_files[0]


def extract_date_from_file(file_path: Path) -> str:
    m = re.search(r"(\d{2})-(\d{2})-(\d{2})[^/\\]*\.html?$", file_path.name, re.IGNORECASE)
    if not m:
        return "Data non disponibile"
    day, month, year = int(m.group(1)), int(m.group(2)), int(m.group(3))
    month_name = ITALIAN_MONTHS.get(month, "")
    return f"{day} {month_name} 20{year}"


def parse_risultati(ris_path: Path) -> list[dict]:
    content = ris_path.read_text(encoding="latin-1")
    matches = []

    rows = re.findall(r"<tr[^>]*>(.*?)</tr>", content, re.IGNORECASE | re.DOTALL)
    for r in rows:
        tds = re.findall(r"<td[^>]*>(.*?)</td>", r, re.IGNORECASE | re.DOTALL)
        if len(tds) >= 5:
            clean_tds = [" ".join(re.sub(r"<[^>]+>", "", td).split()) for td in tds]
            home_raw, away_raw, res_raw, tot_raw, sign_raw = clean_tds[:5]

            # Controlla che siano nomi validi di squadra
            home_team = normalize_team_name(home_raw)
            away_team = normalize_team_name(away_raw)
            if not home_team or not away_team or not re.search(r"\d+-\d+", res_raw):
                continue

            # Formattazione punteggi con spazi "X - Y"
            res_formatted = re.sub(r"\s*-\s*", " - ", res_raw)
            tot_formatted = re.sub(r"\s*-\s*", " - ", tot_raw)

            winner = None
            if sign_raw == "1":
                winner = "home"
            elif sign_raw == "2":
                winner = "away"

            matches.append(
                {
                    "home": home_team,
                    "away": away_team,
                    "result": res_formatted,
                    "total": tot_formatted,
                    "sign": sign_raw,
                    "winner": winner,
                }
            )

    return matches


def parse_classifica(cl_path: Path) -> list[dict]:
    content = cl_path.read_text(encoding="latin-1")
    standings = []

    rows = re.findall(r"<tr[^>]*>(.*?)</tr>", content, re.IGNORECASE | re.DOTALL)
    for r in rows:
        tds = re.findall(r"<td[^>]*>(.*?)</td>", r, re.IGNORECASE | re.DOTALL)
        if len(tds) >= 10:
            clean_tds = [" ".join(re.sub(r"<[^>]+>", "", td).split()) for td in tds]
            team_raw = clean_tds[0]
            if "SQUADRA" in team_raw.upper():
                continue

            team_name = normalize_team_name(team_raw)
            punti = clean_tds[1]
            score = clean_tds[2]
            gio = clean_tds[3]
            vin = clean_tds[4]
            nul = clean_tds[5]
            per = clean_tds[6]
            diff_reti = clean_tds[9]

            # Gestione del prefisso "+" per differenze reti positive
            try:
                dr_val = int(diff_reti)
                dr_str = f"+{dr_val}" if dr_val > 0 else str(dr_val)
            except ValueError:
                dr_str = diff_reti

            standings.append(
                {
                    "team": team_name,
                    "pt": punti,
                    "score": score,
                    "g": gio,
                    "v": vin,
                    "n": nul,
                    "p": per,
                    "dr": dr_str,
                }
            )

    # Assegna posizione progressiva
    for idx, s in enumerate(standings, start=1):
        s["pos"] = idx

    return standings


def get_player_tag(stats: dict, pag_str: str, sco_str: str) -> tuple[str | None, str | None]:
    try:
        pag = 6.0 if pag_str == "s.v." else float(pag_str)
    except ValueError:
        pag = 6.0

    try:
        sco = 6.0 if sco_str == "s.v." else float(sco_str)
    except ValueError:
        sco = 6.0

    parts = []
    fat = int(stats["FAT"]) if stats["FAT"] != "-" else 0
    ass = int(stats["ASS"]) if stats["ASS"] != "-" else 0
    sub = int(stats["SUB"]) if stats["SUB"] != "-" else 0
    aut = int(stats["AUT"]) if stats["AUT"] != "-" else 0
    sba = int(stats["SBA"]) if stats["SBA"] != "-" else 0
    par_rig = int(stats["PAR_RIG"]) if stats["PAR_RIG"] != "-" else 0
    amm = stats["AMM"] == "Si"
    esp = stats["ESP"] == "Si"

    # Gol
    if fat == 1:
        parts.append("+3 Gol")
    elif fat == 2:
        parts.append("+6 Gol (2)")
    elif fat == 3:
        parts.append("+9 Gol (3)")

    # Assist
    if ass == 1:
        parts.append("+1 Ass" if parts else "+1 Assist")
    elif ass == 2:
        parts.append("+2 Assist")
    elif ass >= 3:
        parts.append(f"+{ass} Assist")

    # Rigori parati
    if par_rig >= 1:
        parts.append("+3 Rig. par." if not parts else "+3 Rig.par.")

    # Autogol
    if aut == 1:
        parts.append("-2 Autogol")
    elif aut >= 2:
        parts.append(f"-{aut * 2} Autogol ({aut})")

    # Rigori sbagliati
    if sba >= 1:
        parts.append("-3 Rig. sb.")

    # Gol subiti portiere
    if sub == 1:
        parts.append("-1 Gol subito")
    elif sub > 1:
        parts.append(f"-{sub} Gol subiti")

    # Ammonizioni / Espulsioni
    if amm:
        parts.append("-0.5 Amm.")
    if esp:
        parts.append("-1 Esp.")

    if not parts:
        return None, None

    tag_text = " ".join(parts)
    net_diff = sco - pag

    if net_diff > 0:
        chip_cls = "player-chip bonus"
        tag_cls = "bonus-tag"
    else:
        chip_cls = "player-chip malus"
        tag_cls = "malus-tag"

    return chip_cls, f'<span class="{tag_cls}">{tag_text}</span>'


def parse_dettaglio(det_path: Path, historical_dict: dict) -> dict:
    content = det_path.read_text(encoding="latin-1")
    td_pattern = re.compile(r"<td\b[^>]*>(.*?)</td>", re.IGNORECASE | re.DOTALL)
    font_color_pattern = re.compile(r"color=['\"]([^'\"]+)['\"]", re.IGNORECASE)

    team_splits = re.split(
        r"<font[^>]*><b>([^<]+?)(?:<br><br>|\s*)<font\s+size=[\"']?2[\"']?\s*>Punteggio squadra:\s*([\d\.]+)",
        content,
        flags=re.IGNORECASE | re.DOTALL,
    )

    teams_data = {}
    for i in range(1, len(team_splits), 3):
        raw_tname = " ".join(team_splits[i].split())
        score = team_splits[i + 1].strip()
        section_html = team_splits[i + 2]

        tname = normalize_team_name(raw_tname)
        rows = re.findall(r"<tr\b[^>]*>(.*?)</tr>", section_html, re.IGNORECASE | re.DOTALL)
        roles_players = {"P": [], "D": [], "C": [], "A": []}

        for r in rows:
            cells = td_pattern.findall(r)
            if len(cells) == 15:
                role_m = re.search(r">\s*([PDCAR])\s*<", cells[0])
                if not role_m:
                    continue
                role = role_m.group(1)

                color_m = font_color_pattern.search(cells[1])
                color = color_m.group(1).upper() if color_m else ""

                # #0F7D1D identifica i giocatori a voto effettivo
                if color != "#0F7D1D":
                    continue

                name_m = re.search(r"-\s*([^<]+)", cells[1])
                raw_player = " ".join(name_m.group(1).split()) if name_m else ""
                raw_player = re.sub(r"^\[(?:CAP|VCP)\]\s*", "", raw_player, flags=re.IGNORECASE)

                def clean_cell(cl):
                    return re.sub(r"<[^>]+>", "", cl).strip()

                pag = clean_cell(cells[2])
                sco = clean_cell(cells[3])
                stats = {
                    k: clean_cell(cells[idx])
                    for idx, k in enumerate(
                        [
                            "ROLE",
                            "NAME",
                            "PAG",
                            "SCO",
                            "FAT",
                            "SUB",
                            "VIT",
                            "PAR",
                            "AUT",
                            "SEG",
                            "SBA",
                            "PAR_RIG",
                            "ASS",
                            "AMM",
                            "ESP",
                        ]
                    )
                }

                clean_player_name = normalize_player_name(raw_player, historical_dict)

                roles_players[role].append(
                    {
                        "raw_name": raw_player,
                        "clean_name": clean_player_name,
                        "pag": pag,
                        "sco": sco,
                        "stats": stats,
                    }
                )

        teams_data[tname] = {"score": score, "roles": roles_players}

    return teams_data


def season_metadata(stagione: str) -> tuple[int, str]:
    """Restituisce (numero_edizione, label_slash) per la stagione."""
    start_year = int(stagione.split("-")[0])
    edition = start_year - 1994
    return edition, stagione.replace("-", "/")


def render_html(
    stagione: str,
    giornata: int,
    data_giornata: str,
    matches: list[dict],
    standings: list[dict],
    teams_data: dict,
) -> str:
    edition, season_label = season_metadata(stagione)
    lines = []
    lines.append("<!DOCTYPE html>")
    lines.append('<html lang="it">')
    lines.append("<head>")
    lines.append('  <meta charset="UTF-8" />')
    lines.append('  <meta name="viewport" content="width=device-width, initial-scale=1.0" />')
    lines.append(f"  <title>{giornata}ª Giornata & Classifica - {edition}° Campionato {season_label} - Fantaprica</title>")
    lines.append('  <link rel="stylesheet" href="../../../assets/style.css" />')
    lines.append("</head>")
    lines.append('<body class="subpage">')
    lines.append("")
    lines.append('<main class="main">')
    lines.append('<div class="page-header">')
    lines.append("      <div>")
    lines.append(f'        <h1 class="season-title">⚽ {giornata}ª Giornata</h1>')
    lines.append(f"        <p>Stagione {season_label} • {data_giornata}</p>")
    lines.append("      </div>")
    lines.append(f'      <span class="card-tag">{edition}° Campionato</span>')
    lines.append("    </div>")
    lines.append("")
    lines.append('        <div class="grid-main">')
    lines.append("            ")
    lines.append("            <!-- RISULTATI -->")
    lines.append("            <div>")
    lines.append('                <h2 class="section-title" style="margin-top:0;">Risultati Incontri</h2>')
    lines.append('                <div class="matches-stack">')

    for idx, m in enumerate(matches):
        if idx > 0:
            lines.append("")
        home_cls = "team home winner" if m["winner"] == "home" else "team home"
        away_cls = "team away winner" if m["winner"] == "away" else "team away"
        lines.append('                    <div class="match-card">')
        lines.append(f'                        <div class="{home_cls}">{m["home"]}</div>')
        lines.append("                        <div>")
        lines.append(f'                            <div class="match-score">{m["result"]}</div>')
        lines.append(f'                            <div class="match-details">{m["total"]}</div>')
        lines.append("                        </div>")
        lines.append(f'                        <div class="{away_cls}">{m["away"]}</div>')
        lines.append("                    </div>")

    lines.append("                </div>")
    lines.append("            </div>")
    lines.append("")
    lines.append("            <!-- CLASSIFICA -->")
    lines.append("            <div>")
    lines.append(f'                <h2 class="section-title" style="margin-top:0;">Classifica dopo {giornata}ª Giornata</h2>')
    lines.append('                <div class="table-wrapper">')
    lines.append("                    <table>")
    lines.append("                        <thead>")
    lines.append("                            <tr>")
    lines.append("                                <th>Pos</th>")
    lines.append('                                <th class="team-col">Squadra</th>')
    lines.append("                                <th>PT</th>")
    lines.append("                                <th>Score</th>")
    lines.append("                                <th>G</th>")
    lines.append("                                <th>V</th>")
    lines.append("                                <th>N</th>")
    lines.append("                                <th>P</th>")
    lines.append("                                <th>DR</th>")
    lines.append("                            </tr>")
    lines.append("                        </thead>")
    lines.append("                        <tbody>")

    for s in standings:
        lines.append("                            <tr>")
        lines.append(f'                                <td>{s["pos"]}</td>')
        lines.append(f'                                <td class="team-col">{s["team"]}</td>')
        lines.append(f'                                <td><strong>{s["pt"]}</strong></td>')
        lines.append(f'                                <td>{s["score"]}</td>')
        lines.append(f'                                <td>{s["g"]}</td>')
        lines.append(f'                                <td>{s["v"]}</td>')
        lines.append(f'                                <td>{s["n"]}</td>')
        lines.append(f'                                <td>{s["p"]}</td>')
        lines.append(f'                                <td>{s["dr"]}</td>')
        lines.append("                            </tr>")

    lines.append("                        </tbody>")
    lines.append("                    </table>")
    lines.append("                </div>")
    lines.append("            </div>")
    lines.append("")
    lines.append("        </div>")
    lines.append("")
    lines.append("        <!-- SCONTRI DIRETTI E FORMAZIONI CON VOTI E BONUS/MALUS -->")
    lines.append('        <div class="matchup-container">')
    lines.append('            <h2 class="section-title">⚔️ Scontri Diretti e Formazioni Titolari</h2>')
    lines.append('            <p style="font-size: 0.9rem; color: #666; margin-bottom: 1.5rem;">Confronto diretto tra le squadre con voti e dettaglio di bonus/malus dei singoli giocatori:</p>')

    def render_team_pane(tname, tdata):
        pane_lines = []
        pane_lines.append('                    <div class="team-lineup-pane">')
        pane_lines.append(f'                        <div class="pane-title"><span>{tname}</span> <span>Tot: {tdata["score"]}</span></div>')
        pane_lines.append('                        <div class="lineup-roles">')
        for r_key, r_tag in [("P", "Por"), ("D", "Dif"), ("C", "Cen"), ("A", "Att")]:
            plist = tdata["roles"].get(r_key, [])
            chips_str = []
            for p in plist:
                chip_cls, tag_html = get_player_tag(p["stats"], p["pag"], p["sco"])
                if chip_cls:
                    chips_str.append(f'<span class="{chip_cls}">{p["clean_name"]} <span class="player-score">{p["sco"]}</span> {tag_html}</span>')
                else:
                    chips_str.append(f'<span class="player-chip">{p["clean_name"]} <span class="player-score">{p["sco"]}</span></span>')
            chips_joined = " ".join(chips_str)
            pane_lines.append(f'                            <div class="role-group"><span class="role-tag">{r_tag}</span> {chips_joined}</div>')
        pane_lines.append("                        </div>")
        pane_lines.append("                    </div>")
        return pane_lines

    def short_name(name):
        return name.replace("F.C. ", "").replace("A.C. ", "").replace("S.S. ", "").replace("F.T. ", "")

    for idx, m in enumerate(matches, start=1):
        lines.append("")
        home_short = short_name(m["home"])
        away_short = short_name(m["away"])
        lines.append(f"            <!-- SCONTRO {idx}: {home_short} vs {away_short} -->")
        lines.append('            <div class="matchup-box">')
        lines.append('                <div class="matchup-header">')
        lines.append(f'                    <span>{m["home"]} - {m["away"]}</span>')
        lines.append(f'                    <span>{m["result"]} (Tot. {m["total"]})</span>')
        lines.append("                </div>")
        lines.append('                <div class="matchup-grid">')
        lines.append(f"                    <!-- {home_short} -->")
        lines.extend(render_team_pane(m["home"], teams_data[m["home"]]))
        lines.append(f"                    <!-- {away_short} -->")
        lines.extend(render_team_pane(m["away"], teams_data[m["away"]]))
        lines.append("                </div>")
        lines.append("            </div>")

    lines.append("")
    lines.append("        </div>")
    lines.append("  </main>")
    lines.append("<script>")
    lines.append("  (function () {")
    lines.append("    var lastH = 0;")
    lines.append("    function notifyHeight() {")
    lines.append('      var main = document.querySelector("main.main");')
    lines.append("      var h = Math.ceil(")
    lines.append("        Math.max(")
    lines.append("          document.body.scrollHeight,")
    lines.append("          main ? main.scrollHeight + 32 : 0")
    lines.append("        )")
    lines.append("      );")
    lines.append("      if (h > 100 && h !== lastH) {")
    lines.append("        lastH = h;")
    lines.append('        window.parent.postMessage({ type: "resize-day-frame", height: h }, "*");')
    lines.append("      }")
    lines.append("    }")
    lines.append('    if ("ResizeObserver" in window) {')
    lines.append("      new ResizeObserver(notifyHeight).observe(document.body);")
    lines.append("    }")
    lines.append('    window.addEventListener("DOMContentLoaded", notifyHeight);')
    lines.append('    window.addEventListener("load", function () {')
    lines.append("      notifyHeight();")
    lines.append("      setTimeout(notifyHeight, 120);")
    lines.append("      setTimeout(notifyHeight, 400);")
    lines.append("    });")
    lines.append('    window.addEventListener("resize", notifyHeight);')
    lines.append("  })();")
    lines.append("</script>")
    lines.append("</body>")
    lines.append("</html>")
    lines.append("")

    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(
        description="Genera il file HTML di giornata per il campionato Fantaprica."
    )
    parser.add_argument("--stagione", required=True, help="Stagione (es. 2025-2026)")
    parser.add_argument("--giornata", type=int, required=True, help="Numero giornata (1-28)")
    parser.add_argument("--output", help="Percorso del file HTML di output")
    parser.add_argument("--force", action="store_true", help="Sovrascrive se già esistente")
    parser.add_argument("--dry-run", action="store_true", help="Esegue il parsing senza scrivere")

    args = parser.parse_args()

    project_root = Path(__file__).resolve().parent
    allegati_dir = project_root / "allegati_gmail" / args.stagione
    campionato_dir = project_root / "stagioni" / args.stagione / "campionato"

    if args.output:
        out_path = Path(args.output)
    else:
        out_path = campionato_dir / f"giornata-{args.giornata:02d}.html"

    print(f"=== Generazione Giornata {args.giornata} (Stagione {args.stagione}) ===")

    # 1. Individua i file
    ris_file, cl_file, det_file = find_files_for_giornata(allegati_dir, args.giornata)
    print(f"File Risultati : {ris_file.name}")
    print(f"File Classifica: {cl_file.name}")
    print(f"File Dettaglio : {det_file.name}")

    data_giornata = extract_date_from_file(ris_file)
    print(f"Data rilevata  : {data_giornata}")

    # 2. Carica dizionario storico dei nomi
    historical_dict = build_historical_names_dict(campionato_dir)

    # 3. Parsing dei file
    matches = parse_risultati(ris_file)
    print(f"Partite lette  : {len(matches)}")

    standings = parse_classifica(cl_file)
    print(f"Squadre class. : {len(standings)}")

    teams_data = parse_dettaglio(det_file, historical_dict)
    print(f"Dettaglio sq.  : {len(teams_data)} formazioni elaborate")

    # 4. Rendering HTML
    html_content = render_html(args.stagione, args.giornata, data_giornata, matches, standings, teams_data)

    if args.dry_run:
        print("[Dry-run] Generazione completata con successo (nessun file scritto).")
        return

    # 5. Scrittura su file
    if out_path.exists() and not args.force:
        print(f"Attenzione: il file '{out_path}' esiste già. Usa --force per sovrascrivere.")
        confirm = input("Vuoi sovrascriverlo? [s/N]: ").strip().lower()
        if confirm not in ("s", "si", "y", "yes"):
            print("Operazione annullata.")
            return

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(html_content, encoding="utf-8")
    print(f"File creato con successo: {out_path}")
    print(f"Totale righe: {len(html_content.splitlines())}")


if __name__ == "__main__":
    main()
