# Optimise les pages du site : images WebP adaptées à l'écran, dimensions, photo principale
# prioritaire, polices locales, fil d'Ariane et données structurées, dates du plan du site.
# Lancé automatiquement par outils/fiches.py. Peut être relancé sans risque :
#   python3 outils/optimiser.py
# Prérequis : pip install pillow
import datetime, hashlib, html, json, pathlib, re
from PIL import Image, ImageOps

ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE = "https://viberivieramaya.com"
LARGEURS = (480, 800, 1200)
WEBP = ROOT / "images" / "webp"
ETAT = ROOT / "outils" / "optimiser.json"  # empreintes : sait quelles photos et pages ont changé
etat = json.loads(ETAT.read_text(encoding="utf-8")) if ETAT.exists() else {"images": {}, "pages": {}}
esc = html.escape
_vu = {}

TAILLES = [  # (repère dans le HTML juste avant l'image, attribut sizes)
    ("xc-img", "(max-width: 600px) 38vw, (max-width: 960px) 50vw, 380px"),
    ("x-gallery", "(max-width: 860px) 50vw, 410px"),
    ("x-rel", "(max-width: 760px) 50vw, 265px"),
    ("xi", "(max-width: 600px) 100vw, 380px"),
    ("hero", "100vw"),
]


def variantes(src):
    """Crée les versions WebP d'une photo ; renvoie (srcset, largeur, hauteur)."""
    if src in _vu:
        return _vu[src]
    f = ROOT / src.lstrip("/")
    im = ImageOps.exif_transpose(Image.open(f)).convert("RGB")
    w, h = im.size
    rel = src.lstrip("/").removeprefix("images/").rsplit(".", 1)[0].replace("/", "-")
    empreinte = hashlib.md5(f.read_bytes()).hexdigest()
    neuf = etat["images"].get(src) != empreinte
    out = []
    for l in [x for x in LARGEURS if x < w * .9] + [min(w, 1400)]:
        g = WEBP / f"{rel}-{l}.webp"
        if neuf or not g.exists():
            g.parent.mkdir(parents=True, exist_ok=True)
            im.resize((l, round(h * l / w)), Image.LANCZOS).save(g, "WEBP", quality=72 if l < 800 else 60, method=6)
        # le ?v= change avec la photo : pas d'ancienne image gardée en cache
        out.append(f"/{g.relative_to(ROOT).as_posix()}?v={empreinte[:6]} {l}w")
    etat["images"][src] = empreinte
    _vu[src] = (", ".join(out), w, h)
    return _vu[src]


def optimiser_img(m, page):
    tag = m.group(0)
    src = re.search(r'\ssrc="([^"]+)"', tag)
    if not src or not re.fullmatch(r"/?[\w/.-]+\.(jpe?g|png)", src.group(1)):
        return tag
    chemin = "/" + src.group(1).lstrip("/")
    srcset, w, h = variantes(chemin)
    if 'class="hero-bg"' in tag:
        taille = "max(100vw, 150vh)"  # l'accueil est plein écran : la photo est recadrée en hauteur
    else:
        avant = page[max(0, m.start() - 6000):m.start()]
        taille = max(TAILLES, key=lambda t: avant.rfind(f'class="{t[0]}' if t[0] != "hero" else 'class="x-hero'))[1]
    tag = re.sub(r'\s(srcset|sizes|width|height)="[^"]*"', "", tag)
    return tag.replace(src.group(0), f' src="{chemin}" srcset="{srcset}" sizes="{taille}" width="{w}" height="{h}"', 1)


def ld(data):
    return '<script type="application/ld+json">' + json.dumps(data, ensure_ascii=False).replace("</", "<\\/") + "</script>"


def fil(etapes):
    """Fil d'Ariane visible + données structurées, à partir de [(nom, chemin), …]."""
    lis = "".join(f'<li><a href="{u}">{esc(n)}</a></li>' for n, u in etapes[:-1]) + f'<li aria-current="page">{esc(etapes[-1][0])}</li>'
    nav = f'<nav class="crumbs" aria-label="Fil d\'Ariane"><ol>{lis}</ol></nav>'
    data = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i, "name": n, "item": SITE + u} for i, (n, u) in enumerate(etapes, 1)]}
    return nav, ld(data)


def ajouter_fil(s, etapes):
    nav, data = fil(etapes)
    s = re.sub(r'<nav class="crumbs".*?</nav>\s*', "", s, flags=re.S)
    s = re.sub(r'\s*<script type="application/ld\+json">\{"@context": "https://schema.org", "@type": "BreadcrumbList".*?</script>', "", s, flags=re.S)
    s = re.sub(r'(<main>.*?)(<p class="kicker">)', lambda m: m.group(1) + nav + "\n      " + m.group(2), s, count=1, flags=re.S)
    return s.replace("</head>", f"  {data}\n</head>", 1)


POLICES = ('<link rel="preload" href="/fonts/jost-latin.woff2" as="font" type="font/woff2" crossorigin>'
           '<link rel="preload" href="/fonts/cormorant-latin.woff2" as="font" type="font/woff2" crossorigin>')
PIED = ('<span class="footer-links"><a href="/excursions/">Toutes les excursions</a> · <a href="/blog/">Blog</a> · '
        '<a href="/#contact">Réserver</a></span>')


def optimiser(s, version):
    # polices : fichiers du site au lieu de Google Fonts
    s = re.sub(r'\s*<link rel="preconnect" href="https://fonts\.[^>]*>', "", s)
    s = re.sub(r'<link href="https://fonts\.googleapis\.com[^>]*>', POLICES, s)
    if POLICES not in s:
        s = re.sub(r'(<link rel="stylesheet")', lambda m: POLICES + "\n  " + m.group(1), s, count=1)
    s = re.sub(r'href="/?style\.css[^"]*"', f'href="/style.css?v={version}"', s)
    # scripts : le ?v= change avec le fichier, pour que les visiteurs reçoivent toujours la bonne version
    s = re.sub(r'src="/?(script|chatbot|fx)\.js[^"]*"', lambda m: f'src="/{m[1]}.js?v={hashlib.md5((ROOT / (m[1] + ".js")).read_bytes()).hexdigest()[:8]}"', s)
    # photo principale : vraie image prioritaire au lieu d'un fond CSS
    s = re.sub(r'<div class="x-hero" style="background-image:url\(([^)]+)\)" role="img" aria-label="([^"]*)"></div>',
               r'<div class="x-hero"><img src="\1" alt="\2" fetchpriority="high"></div>', s)
    s = re.sub(r"<img\b[^>]*>", lambda m: optimiser_img(m, s), s)
    if "footer-links" not in s:
        s = s.replace('<div class="container footer-inner">', f'<div class="container footer-inner">{PIED}', 1)
    return s.replace('src="//js.hs-scripts.com', 'src="https://js.hs-scripts.com')


def main():
    version = hashlib.md5((ROOT / "style.css").read_bytes()).hexdigest()[:8]
    aujourd = datetime.date.today().isoformat()
    dates = {}
    pages = [ROOT / "index.html", ROOT / "404.html", *ROOT.glob("excursions/**/index.html"), *ROOT.glob("blog/**/index.html")]
    for f in sorted(pages):
        s = f.read_text(encoding="utf-8")
        rel = "/" + f.relative_to(ROOT).as_posix().removesuffix("index.html")
        if rel == "/excursions/":
            s = ajouter_fil(s, [("Accueil", "/"), ("Excursions", rel)])
        elif rel == "/blog/":
            s = ajouter_fil(s, [("Accueil", "/"), ("Blog", rel)])
        elif rel.startswith("/blog/"):
            titre = html.unescape(re.sub("<[^>]+>", "", re.search(r"<h1[^>]*>(.*?)</h1>", s, re.S).group(1))).strip()
            s = ajouter_fil(s, [("Accueil", "/"), ("Blog", "/blog/"), (titre, rel)])
        s = optimiser(s, version)
        f.write_text(s, encoding="utf-8")
        # date de dernière modification : ne change que si le contenu de la page change
        contenu = re.sub(r"\?v=\w+", "", s)
        e = hashlib.md5(contenu.encode()).hexdigest()
        if etat["pages"].get(rel, [None])[0] != e:
            etat["pages"][rel] = [e, aujourd]
        dates[rel] = etat["pages"][rel][1]
    # plan du site : dates exactes
    sm = ROOT / "sitemap.xml"
    t = re.sub(r"\s*<lastmod>.*?</lastmod>", "", sm.read_text(encoding="utf-8"))
    t = re.sub(r"(<loc>" + re.escape(SITE) + r"([^<]*)</loc>)(?!</image)",
               lambda m: m.group(1) + (f"\n    <lastmod>{dates[m.group(2)]}</lastmod>" if m.group(2) in dates else ""), t)
    sm.write_text(t, encoding="utf-8")
    # nettoyage des WebP qui ne servent plus
    utiles = {p.split("?")[0].strip() for v in _vu.values() for p in v[0].split(", ")}
    for g in WEBP.glob("*.webp"):
        if "/" + g.relative_to(ROOT).as_posix() not in utiles:
            g.unlink()
    etat["images"] = {k: v for k, v in sorted(etat["images"].items()) if k in _vu}
    ETAT.write_text(json.dumps(etat, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(pages)} pages optimisées, {len(_vu)} photos en WebP")


if __name__ == "__main__":
    main()
