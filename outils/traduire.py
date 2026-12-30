# Crée les versions anglaise (/en/) et espagnole (/es/) du site à partir des pages françaises.
# Lancé automatiquement par outils/fiches.py. Les traductions sont dans outils/langues/<langue>.json
# ({"texte français": "traduction"}). Un texte sans traduction reste en français et est signalé à la fin.
import hashlib, html, json, pathlib, re, sys
from urllib.parse import quote

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "outils"))
from excursions import X
import textes

SITE = "https://viberivieramaya.com"
LANGUES = {"en": "English", "es": "Español"}
NOMS = {"fr": "Français", **LANGUES}
LOCALE = {"fr": "fr_FR", "en": "en_US", "es": "es_MX"}

# Phrases répétées avec un morceau variable : (modèle français, modèle anglais, modèle espagnol).
# {} est traduit à son tour ; {n} est un nombre recopié.
MODELES = [
    ("⏱ {}", "⏱ {}", "⏱ {}"),
    ("← Toutes les activités : {}", "← All activities: {}", "← Todas las actividades: {}"),
    ("{} | Vibe Riviera Maya", "{} | Vibe Riviera Maya", "{} | Vibe Riviera Maya"),
    ("{} · Vibe Riviera Maya", "{} · Vibe Riviera Maya", "{} · Vibe Riviera Maya"),
    ("{} : excursions et activités", "{}: tours and activities", "{}: excursiones y actividades"),
    ("Excursions : {}", "Tours: {}", "Excursiones: {}"),
    ("{} : {n} excursions au départ de Playa del Carmen. {}. Réservation sur WhatsApp.",
     "{}: {n} tours from Playa del Carmen. {}. Book on WhatsApp.", "{}: {n} excursiones desde Playa del Carmen. {}. Reserva por WhatsApp."),
    ("{} : {n} excursions au départ de Playa del Carmen. {}.",
     "{}: {n} tours from Playa del Carmen. {}.", "{}: {n} excursiones desde Playa del Carmen. {}."),
    ("{n} activités", "{n} activities", "{n} actividades"),
    ("{} depuis Playa del Carmen", "{} from Playa del Carmen", "{} desde Playa del Carmen"),
    ("{}, au départ de Playa del Carmen et de la Riviera Maya.", "{}, departing from Playa del Carmen and the Riviera Maya.",
     "{}, con salida desde Playa del Carmen y la Riviera Maya."),
    ("{}. Prix et réservation sur WhatsApp.", "{}. Prices and booking on WhatsApp.", "{}. Precios y reservas por WhatsApp."),
    ("{}. Prix sur demande, réservation sur WhatsApp.", "{}. Price on request, booking on WhatsApp.", "{}. Precio a consultar, reservas por WhatsApp."),
    ("{} : à payer sur place, en argent liquide.", "{}: payable on site, in cash.", "{}: se paga en el lugar, en efectivo."),
    ("Bonjour Vibe Riviera Maya ! Je souhaite réserver l'excursion « {} ». Date : … · Personnes : …",
     "Hello Vibe Riviera Maya! I would like to book the tour “{}”. Date: … · People: …",
     "¡Hola Vibe Riviera Maya! Me gustaría reservar la excursión «{}». Fecha: … · Personas: …"),
    ("Bonjour Vibe Riviera Maya ! J'aimerais des conseils pour une excursion à {}. Date : … · Personnes : …",
     "Hello Vibe Riviera Maya! I would like some advice about tours: {}. Date: … · People: …",
     "¡Hola Vibe Riviera Maya! Me gustaría recibir consejos sobre excursiones: {}. Fecha: … · Personas: …"),
    ("Environ {n} h", "About {n} h", "Unas {n} h"),
]
COMPILES = [(re.compile("^" + re.escape(fr).replace(r"\{\}", "(.+?)").replace(r"\{n\}", r"(\d+)") + "$"), fr, en, es) for fr, en, es in MODELES]


class Traducteur:
    def __init__(self, lang):
        self.lang = lang
        f = ROOT / "outils" / "langues" / f"{lang}.json"
        self.mots = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
        self.manquants = {}
        self.page = ""
        from fiches_seo import desc_seo
        self.desc_seo = desc_seo
        self.descs = {desc_seo(d["desc"]): d["desc"] for d in X.values()}

    def chercher(self, x):
        if x in self.mots:
            return self.mots[x]
        if x in self.descs:  # description Google : recoupée dans la langue de la page
            t = self.chercher(self.descs[x])
            return t and self.desc_seo(t, self.lang)
        for rx, _, en, es in COMPILES:
            m = rx.match(x)
            if not m:
                continue
            bouts = [g if g.isdigit() else self.chercher(g) for g in m.groups()]
            if None in bouts:
                continue
            i = iter(bouts)
            return re.sub(r"\{n?\}", lambda _: next(i), en if self.lang == "en" else es)
        m = re.match(r"^(.+?) : (.+)$", x)  # titre « Nom : description »
        if m:
            a, b = self.chercher(m[1]), self.chercher(m[2]) or self.chercher(m[2][:1].upper() + m[2][1:])
            if a and b:
                return f"{a}: {b if self.lang == 'en' else b[:1].upper() + b[1:]}"
        return None

    def __call__(self, x):
        t = self.chercher(x)
        if t is None:
            self.manquants.setdefault(x, self.page)
            return x
        return t


def alternes(rel):
    """Balises hreflang : disent à Google que ce sont les mêmes pages en trois langues."""
    liens = [("fr", rel)] + [(l, f"/{l}{rel}") for l in LANGUES] + [("x-default", rel)]
    return "".join(f'<link rel="alternate" hreflang="{l}" href="{SITE}{u}">' for l, u in liens)


def selecteur(rel, lang):
    liens = "".join(
        f'<a href="{"" if l == "fr" else "/" + l}{rel}" lang="{l}" hreflang="{l}"{" aria-current=" + chr(34) + "true" + chr(34) if l == lang else ""} aria-label="{NOMS[l]}">{l.upper()}</a>'
        for l in NOMS)
    return f'<div class="langs" role="group" aria-label="{ {"fr": "Langue", "en": "Language", "es": "Idioma"}[lang] }">{liens}</div>'


def habiller(s, rel, lang):
    """Ajoute le sélecteur de langue et les balises hreflang (sans doublon si relancé)."""
    s = re.sub(r'\s*<link rel="alternate" hreflang=.*?(?=\n)', "", s)
    s = re.sub(r'<div class="langs".*?</div>', "", s, flags=re.S)
    s = re.sub(r'(<link rel="canonical"[^>]*>)', lambda m: m.group(1) + "\n  " + alternes(rel), s, count=1)
    sel = selecteur(rel, lang)
    if '<button class="menu-btn"' in s:
        return s.replace('<button class="menu-btn"', sel + '<button class="menu-btn"', 1)
    return re.sub(r'(<a href="[^"]*" class="btn btn-outline x-all">)', lambda m: sel + m.group(1), s, count=1)


def main():
    pages = [ROOT / "index.html", *sorted(ROOT.glob("excursions/**/index.html")), *sorted(ROOT.glob("blog/**/index.html"))]
    trad = {l: Traducteur(l) for l in LANGUES}
    for f in pages:
        rel = "/" + f.relative_to(ROOT).as_posix().removesuffix("index.html")
        fr = habiller(f.read_text(encoding="utf-8"), rel, "fr")
        f.write_text(fr, encoding="utf-8")
        nu = re.sub(r'<div class="langs".*?</div>', "", fr, flags=re.S)
        for l, tr in trad.items():
            tr.page = rel
            s = textes.traduire(nu, tr)
            # liens internes vers la même langue (les images et fichiers restent partagés)
            s = re.sub(r'(\s(?:href|data-url)=")(' + re.escape(SITE) + r')?/(?=["#?]|excursions/[^".]*"|blog/[^".]*")',
                       lambda m: f"{m.group(1)}{m.group(2) or ''}/{l}/", s)
            s = re.sub(r'(<meta property="og:url" content=")' + re.escape(SITE), lambda m: f"{m.group(1)}{SITE}/{l}", s)
            s = re.sub(r'("(?:url|item|mainEntityOfPage)": ")' + re.escape(SITE) + r'(/(?:excursions/[^".]*|blog/[^".]*)?")', lambda m: f"{m.group(1)}{SITE}/{l}{m.group(2)}", s)
            s = s.replace('"inLanguage": "fr"', f'"inLanguage": "{l}"')
            s = s.replace('<html lang="fr">', f'<html lang="{l}">', 1).replace('content="fr_FR"', f'content="{LOCALE[l]}"', 1)
            s = habiller(s, rel, l)
            # textes du formulaire et de l'assistante
            v = hashlib.md5((ROOT / f"textes.{l}.js").read_bytes()).hexdigest()[:8]
            s = re.sub(r'<script defer src="/script\.js', lambda m: f'<script defer src="/textes.{l}.js?v={v}"></script>\n  ' + m.group(0), s, count=1)
            if rel == "/excursions/":
                js = json.loads((ROOT / f"textes.{l}.js").read_text(encoding="utf-8").split("window.VRM_TEXTES = ", 1)[1].rstrip().rstrip(";"))
                for x in ("Lien copié : collez-le dans WhatsApp", "Copiez ce lien :"):
                    s = s.replace(f'"{x}"', json.dumps(js[x], ensure_ascii=False))
            if l == "en":
                s = re.sub(r"(\d)\s(\d{3}) MXN", r"\1,\2 MXN", s)
            out = ROOT / l / f.relative_to(ROOT)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(s, encoding="utf-8")
    # pages retirées du site français : retirées aussi des traductions
    for l in LANGUES:
        for g in (ROOT / l).glob("**/index.html"):
            if not (ROOT / g.relative_to(ROOT / l)).exists():
                g.unlink()
    plan_du_site()
    for l, tr in trad.items():
        print(f"{l} : {len(pages)} pages, {len(tr.manquants)} textes à traduire")
        for x, p in tr.manquants.items():
            print(f"   {p}  {x}")
    return trad


def plan_du_site():
    sm = ROOT / "sitemap.xml"
    t = sm.read_text(encoding="utf-8")
    t = re.sub(r"\s*<url>\s*<loc>" + re.escape(SITE) + r"/(?:en|es)/.*?</url>", "", t, flags=re.S)
    blocs = re.findall(r"<url>.*?</url>", t, re.S)
    plus = "".join("\n  " + b.replace(f"<loc>{SITE}/", f"<loc>{SITE}/{l}/", 1) for l in LANGUES for b in blocs)
    sm.write_text(t.replace("\n</urlset>", plus + "\n</urlset>"), encoding="utf-8")


if __name__ == "__main__":
    main()
