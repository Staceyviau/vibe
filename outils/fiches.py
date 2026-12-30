# Régénère les fiches /excursions/<slug>/, les pages destinations (/excursions/tulum/…)
# et le catalogue de l'accueil, à partir de outils/excursions.py et des sources
# outils/sources/<slug>.html (prix, jours, taxes, inclusions). Usage : python3 outils/fiches.py
import html, re, sys, shutil, pathlib
from urllib.parse import quote

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "outils"))
from excursions import X, CATS, APPORTER, DESTINATIONS
from fiches_seo import MARQUE, titre_seo, desc_seo
import optimiser, traduire

esc = html.escape
WA = "529841306938"
SITE = "https://viberivieramaya.com"
PRINC = {}  # destination principale de chaque activité
for dk, D in DESTINATIONS.items():
    for a in D["act"]:
        PRINC.setdefault(a, dk)


def grab(s, pat, default=""):
    m = re.search(pat, s, re.S)
    return m.group(1) if m else default


def price_of(card):
    """(texte « dès … », valeur numérique) du premier prix de la carte."""
    m = re.search(r'<span class="price( na)?"([^>]*)>.*?<b( class="mxn")?>([^<]*)</b></span>', card)
    if not m or m.group(1):
        return '<b>Prix sur demande</b>', 10**9
    val = int(re.sub(r"\D", "", m.group(4)) or 10**9)
    return f'<span class="price"{m.group(2)}><em>dès</em> <b class="mxn">{m.group(4)}</b></span>', val


def gallery_html(items):
    return '<div class="x-gallery">' + "".join(f'<img src="{src}" alt="{esc(alt)}" loading="lazy">' for src, alt in items) + "</div>"


def apporter(kinds):
    app = [a for k in ("eau", "site", "quad") if k in kinds for a in APPORTER[k]] + APPORTER["toujours"]
    return "".join(f"<li>{esc(a)}</li>" for a in app)


def note_html(taxe):
    note = [f"{taxe} : à payer sur place, en argent liquide."] if taxe else []
    note.append("L'horaire de départ et le point de rencontre vous sont confirmés au moment de la réservation. Une question ? Écrivez-nous sur WhatsApp.")
    return "".join(f"<p>{esc(n)}</p>" for n in note)


def set_head(s, titre, desc):
    s = re.sub(r"<title>.*?</title>", lambda m: f"<title>{esc(titre)}</title>", s)
    s = re.sub(r'(<meta property="og:title" content=")[^"]*', lambda m: m.group(1) + esc(titre.removesuffix(MARQUE)), s)
    return re.sub(r'(<meta name="description" content=")[^"]*', lambda m: m.group(1) + esc(desc), s)


def set_main(s, main):
    s = re.sub(r"<main>.*</main>", lambda m: f"<main>{main}</main>", s, flags=re.S)
    return s.replace('href="/#tarifs"', 'href="/#excursions"')


def card_html(href, img, cat, name, sub, meta, price, extra="", ident=""):
    return f"""          <a class="xc" href="{href}" data-cat="{cat}"{f' id="{ident}"' if ident else ''}>
            <span class="xc-img"><img src="{img}" alt="{esc(name)}" loading="lazy" decoding="async"></span>
            <span class="xc-body">
              <span class="xc-cat">{esc(CATS[cat])}</span>
              <span class="xc-name">{esc(name)}</span>
              <span class="xc-sub">{esc(sub)}</span>
              <span class="xc-meta"><span>{meta}</span><span class="xc-price">{price}</span></span>
              <span class="xc-go">Voir →</span>{extra}
            </span>
          </a>"""


# ---- 1. Lecture des données de chaque activité ----
P = {}
for slug, d in X.items():
    s = (ROOT / "outils" / "sources" / f"{slug}.html").read_text(encoding="utf-8")
    main = grab(s, r"<main>(.*)</main>")
    name_html = grab(main, r"<h1>(.*?)</h1>")
    name = html.unescape(name_html)
    hero = grab(main, r'(<div class="x-hero[^"]*".*?</div>)')
    if "x-hero-brand" in hero or d.get("hero"):
        hero = f'<div class="x-hero" style="background-image:url({d["img"]})" role="img" aria-label="{esc(name)}"></div>'
    gallery = grab(main, r'(<div class="x-gallery">.*?</div>)')
    if d.get("gal"):
        gallery = gallery_html(d["gal"])
    card = grab(main, r'(<div class="x-card">.*?</div>\s*</div>)')
    facts = grab(main, r'(<dl class="x-facts">.*?</dl>)')
    facts = re.sub(r"<div><dt>Durée</dt>.*?</div>", "", facts)
    facts = facts.replace('<dl class="x-facts">', f'<dl class="x-facts"><div><dt>Durée</dt><dd>{esc(d["dur"])}</dd></div>', 1)
    incl = grab(main, r'(<section class="x-block"><h2>Ce qui est inclus</h2>.*?</section>)')
    taxe = html.unescape(grab(facts, r"<dt>Taxe</dt><dd>(.*?)</dd>"))
    jours = html.unescape(re.sub("<[^>]+>", "", grab(facts, r"<dt>Jours</dt><dd>(.*?)</dd>")))
    incl_items = [html.unescape(re.sub("<[^>]+>", "", x)) for x in re.findall(r"<li>(.*?)</li>", incl)]
    policy = html.unescape(grab(incl, r'<p class="x-policy">(.*?)</p>'))
    price, val = price_of(card)
    sub_html = grab(main, r'<p class="x-sub">(.*?)</p>')
    P[slug] = dict(s=s, name=name, name_html=name_html, sub=html.unescape(sub_html), sub_html=sub_html,
                   hero=hero, gallery=gallery, card=card, facts=facts, incl=incl, taxe=taxe, jours=jours,
                   incl_items="|".join(incl_items), policy=policy, price=price, val=val,
                   prices=grab(card, r'(<div class="pr-prices">.*?</div>)'), resa=f"/?tour={quote(name)}#contact")


def pkg(slug):
    """Données cachées lues par l'assistante du site."""
    p = P[slug]
    return (f'<span class="xc-pkg" data-url="/excursions/{slug}/" data-tour="{esc(p["name"])}" data-sub="{esc(p["sub"])}" '
            f'data-dur="{esc(X[slug]["dur"])}" data-days="{esc(p["jours"])}" data-tax="{esc(p["taxe"])}" '
            f'data-incl="{esc(p["incl_items"])}" data-policy="{esc(p["policy"])}">{p["prices"]}</span>')


# ---- 2. Fiche de chaque activité ----
for slug, d in X.items():
    p = P[slug]
    dk = PRINC.get(slug)
    if dk:
        sibs = [a for a in DESTINATIONS[dk]["act"] if a != slug][:3]
        back = f'<a href="/excursions/{dk}/">← Toutes les activités : {esc(DESTINATIONS[dk]["name"])}</a>'
    else:
        sibs = [k for k, v in X.items() if v["cat"] == d["cat"] and k != slug and k not in PRINC][:3]
        back = '<a href="/#excursions">← Toutes nos excursions</a>'
    kicker = esc(CATS[d["cat"]])
    rel = "".join(f'<a class="x-rel" href="/excursions/{k}/"><img src="{X[k]["img"]}" alt="" loading="lazy"><span>{esc(P[k]["name"])}</span></a>' for k in sibs)
    prog = "".join(f"<li>{esc(x)}</li>" for x in d["prog"])
    wa = f"https://wa.me/{WA}?text=" + quote(f"Bonjour Vibe Riviera Maya ! Je souhaite réserver l'excursion « {p['name']} ». Date : … · Personnes : …")
    main = f"""
    {p["hero"]}
    <article class="container x-main">
      <p class="kicker">{kicker}</p>
      <h1>{p["name_html"]}</h1>
      <p class="x-sub">{p["sub_html"]}</p>
      <p class="x-dur"><span>⏱ {esc(d["dur"])}</span></p>
      <p class="x-intro">{esc(d["desc"])}</p>
      {p["gallery"]}
      {p["card"]}
      {p["facts"]}
      <section class="x-block"><h2>Au programme</h2><ol class="x-prog">{prog}</ol></section>
      {p["incl"]}
      {f'<section class="x-block"><h2>Notre guide</h2><div class="blog-links"><a href="{d["blog"][0]}"><strong>{esc(d["blog"][1])}</strong><span>Lire l&#39;article sur le blog</span></a></div></section>' if d.get("blog") else ""}
      <section class="x-block"><h2>À prévoir</h2><ul class="x-incl">{apporter(d["t"].split())}</ul></section>
      <section class="x-block"><h2>Bon à savoir</h2>{note_html(p["taxe"])}</section>
      <section class="x-block x-cta"><h2>Prêt à partir ?</h2><p>Envoyez-nous votre date et le nombre de personnes, on s'occupe du reste.</p><div class="x-actions"><a class="btn btn-dark" href="{p["resa"]}">Réserver cette excursion</a><a class="btn btn-wa-solid" href="{wa}" target="_blank" rel="noopener">Réserver sur WhatsApp</a></div></section>
      {"<section class='x-block'><h2>Vous aimerez aussi</h2><div class='x-rels'>" + rel + "</div></section>" if rel else ""}
      <p class="x-back">{back}</p>
    </article>
    <div class="x-sticky"><div class="x-sticky-price">{p["price"]}</div><a class="btn btn-dark" href="{p["resa"]}">Réserver</a></div>
  """
    s = set_head(set_main(p["s"], main), titre_seo(p["name"], p["sub"]), desc_seo(d["desc"]))
    etapes = [("Accueil", "/"), ("Excursions", "/excursions/")]
    if dk:
        etapes.append((DESTINATIONS[dk]["name"], f"/excursions/{dk}/"))
    s = optimiser.ajouter_fil(s, etapes + [(p["name"], f"/excursions/{slug}/")])
    (ROOT / "excursions" / slug / "index.html").write_text(s, encoding="utf-8")

# ---- 3. Pages destinations ----
for dk, D in DESTINATIONS.items():
    acts = D["act"]
    first = acts[0]
    best = min(acts, key=lambda a: P[a]["val"])
    cards = "\n".join(card_html(f"/excursions/{a}/", X[a]["img"], X[a]["cat"], P[a]["name"], P[a]["sub"],
                                f"⏱ {esc(X[a]['dur'])}", P[a]["price"], ident=a) for a in acts)
    wa = f"https://wa.me/{WA}?text=" + quote(f"Bonjour Vibe Riviera Maya ! J'aimerais des conseils pour une excursion à {D['name']}. Date : … · Personnes : …")
    main = f"""
    <div class="x-hero" style="background-image:url({D["img"]})" role="img" aria-label="{esc(D["name"])}"></div>
    <article class="container x-main x-hub">
      <p class="kicker">{esc(CATS[D["cat"]])}</p>
      <h1>{esc(D["name"])}</h1>
      <p class="x-sub">{esc(D["sub"])}</p>
      <p class="x-dur"><span>{len(acts)} activités</span></p>
      <p class="x-intro">{esc(D["desc"])}</p>
    </article>
    <section class="container x-hub-list">
      <h2>Choisissez votre activité</h2>
      <div class="xcs">
{cards}
      </div>
    </section>
    <article class="container x-main">
      <section class="x-block x-cta"><h2>Vous hésitez ?</h2><p>Dites-nous vos dates et ce que vous aimez : un membre de notre équipe vous conseille l'activité idéale.</p><div class="x-actions"><a class="btn btn-wa-solid" href="{wa}" target="_blank" rel="noopener">Demander conseil sur WhatsApp</a><a class="btn btn-dark" href="/#contact">Faire une demande</a></div></section>
      <p class="x-back"><a href="/#excursions">← Toutes nos excursions</a></p>
    </article>
    <div class="x-sticky"><div class="x-sticky-price">{P[best]["price"]}</div><a class="btn btn-dark" href="#{acts[0]}">Choisir</a></div>
  """
    # adresses de la page elle-même (canonical, aperçu…) : à changer avant d'insérer les cartes
    s = set_main(P[first]["s"].replace(f"/excursions/{first}/", f"/excursions/{dk}/"), main)
    meta = f"{D['name']} : {len(acts)} excursions au départ de Playa del Carmen. {D['sub']}."
    if len(meta) < 125:
        meta += " Réservation sur WhatsApp."
    s = set_head(s, f"{D['name']} : excursions et activités{MARQUE}", meta)
    s = re.sub(r'(<meta property="og:description" content=")[^"]*', lambda m: m.group(1) + esc(D["sub"]), s)
    s = re.sub(r'(<meta property="og:image:alt" content=")[^"]*', lambda m: m.group(1) + esc(D["name"]), s)
    liste = {"@context": "https://schema.org", "@type": "CollectionPage", "name": f"Excursions : {D['name']}", "description": D["desc"],
             "url": f"{SITE}/excursions/{dk}/", "inLanguage": "fr", "mainEntity": {"@type": "ItemList", "itemListElement": [
                 {"@type": "ListItem", "position": i, "name": P[a]["name"], "url": f"{SITE}/excursions/{a}/"} for i, a in enumerate(acts, 1)]}}
    s = re.sub(r'<script type="application/ld\+json">.*?</script>', lambda m: optimiser.ld(liste), s, flags=re.S)
    s = optimiser.ajouter_fil(s, [("Accueil", "/"), ("Excursions", "/excursions/"), (D["name"], f"/excursions/{dk}/")])
    out = ROOT / "excursions" / dk
    out.mkdir(exist_ok=True)
    if (ROOT / "excursions" / first / "partage.jpg").exists() and not (out / "partage.jpg").exists():
        shutil.copy(ROOT / "excursions" / first / "partage.jpg", out / "partage.jpg")
    (out / "index.html").write_text(s, encoding="utf-8")

# ---- 4. Catalogue de l'accueil : une carte par destination, et les excursions seules ----
chips = '<button class="chip on" data-cat="all">Toutes</button>' + "".join(
    f'<button class="chip" data-cat="{k}">{esc(v)}</button>' for k, v in CATS.items())
cards = []
for cat in CATS:
    for dk, D in DESTINATIONS.items():
        if D["cat"] != cat:
            continue
        acts = D["act"]
        best = min(acts, key=lambda a: P[a]["val"])
        hidden = '<span class="xc-pkgs" hidden>' + "".join(pkg(a) for a in acts if PRINC[a] == dk) + "</span>"
        cards.append(card_html(f"/excursions/{dk}/", D["img"], cat, D["name"], D["sub"], f"{len(acts)} activités", P[best]["price"], hidden))
    for slug, d in X.items():
        if d["cat"] != cat or slug in PRINC:
            continue
        hidden = '<span class="xc-pkgs" hidden>' + pkg(slug) + "</span>"
        cards.append(card_html(f"/excursions/{slug}/", d["img"], cat, P[slug]["name"], P[slug]["sub"], f"⏱ {esc(d['dur'])}", P[slug]["price"], hidden))
catalog = f"""<!-- CATALOGUE:debut (généré par outils/fiches.py) -->
    <section id="excursions" class="section">
      <span id="tarifs" class="anchor"></span>
      <div class="container">
        <div class="section-head">
          <p class="kicker">Nos destinations</p>
          <h2>Choisissez votre aventure</h2>
          <p class="sub">Toutes nos excursions partent de Playa del Carmen et de la Riviera Maya. Prix en pesos mexicains, par personne. Touchez une destination pour voir toutes ses activités.</p>
        </div>
        <div class="chips" role="group" aria-label="Filtrer les excursions">{chips}</div>
        <div class="xcs">
{chr(10).join(cards)}
        </div>
      </div>
    </section>
    <!-- CATALOGUE:fin -->"""
idx = ROOT / "index.html"
s = idx.read_text(encoding="utf-8")
s = re.sub(r"<!-- CATALOGUE:debut.*?<!-- CATALOGUE:fin -->", lambda m: catalog, s, flags=re.S)
idx.write_text(s, encoding="utf-8")

# ---- 5. Liens internes et plan du site ----
for f in list(ROOT.glob("blog/**/*.html")) + [ROOT / "excursions" / "index.html"]:
    t = f.read_text(encoding="utf-8")
    n = re.sub(r'href="/excursions/[a-z0-9-]+/#([a-z0-9-]+)"', lambda m: f'href="/excursions/{m.group(1)}/"' if m.group(1) in X else m.group(0), t)
    if n != t:
        f.write_text(n, encoding="utf-8")
sm = ROOT / "sitemap.xml"
if sm.exists():
    t = sm.read_text(encoding="utf-8")
    t = re.sub(r"\s*<url>\s*<loc>" + re.escape(SITE) + r"/excursions/[a-z0-9-]+/</loc>.*?</url>", "", t, flags=re.S)
    urls = "".join(f"\n  <url>\n    <loc>{SITE}/excursions/{k}/</loc>\n    <image:image><image:loc>{SITE}/excursions/{k}/partage.jpg</image:loc></image:image>\n  </url>"
                   for k in list(DESTINATIONS) + list(X))
    t = t.replace("</urlset>", urls.lstrip("\n") + "\n</urlset>")
    sm.write_text(t, encoding="utf-8")

print(f"{len(DESTINATIONS)} destinations, {len(X)} fiches d'activités, {len(cards)} cartes sur l'accueil")
optimiser.main()
traduire.main()
