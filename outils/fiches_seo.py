# Titres et descriptions affichés dans Google.
import re

MARQUE = " | Vibe Riviera Maya"
NOMS_PROPRES = ("Tulum", "Cobá", "Akumal", "Chichén", "Yalkú", "Isla")

FINS = {
    "fr": (" Départ de Playa del Carmen.", " Départ de Playa del Carmen, réservation sur WhatsApp."),
    "en": (" From Playa del Carmen.", " From Playa del Carmen, book on WhatsApp."),
    "es": (" Desde Playa del Carmen.", " Desde Playa del Carmen, reserva por WhatsApp."),
}


def titre_seo(nom, sub):
    """Titre Google : nom + ce que c'est, en 60 caractères environ."""
    debut = sub if sub.startswith(NOMS_PROPRES) else sub[:1].lower() + sub[1:]
    for t in (f"{nom} : {debut}{MARQUE}", f"{nom} : {debut}", f"{nom} depuis Playa del Carmen{MARQUE}", f"{nom} depuis Playa del Carmen"):
        if len(t) <= 62:
            return t
    return nom + MARQUE


def desc_seo(texte, lang="fr"):
    """Description Google propre à chaque fiche, en 155 caractères environ."""
    fin, long = FINS[lang]
    court = ""
    for ph in re.split(r"(?<=[.!?]) ", texte):
        if len(court) + len(ph) > 125:
            break
        court = f"{court} {ph}".strip()
    if len(court) < 60:
        court = texte[:125].rsplit(" ", 1)[0].rstrip(" ,;:") + "…"
    return court + (long if len(court) < 100 else fin)
