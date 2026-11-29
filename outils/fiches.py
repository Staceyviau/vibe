# Régénère les fiches /excursions/<slug>/ et le catalogue de l'accueil
# à partir de outils/excursions.py et des sources outils/sources/<slug>.html
# (prix, jours, taxes, inclusions). Usage : python3 outils/fiches.py
import html, re, sys, shutil, pathlib
from urllib.parse import quote

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "outils"))
from excursions import X, CATS, APPORTER, GROUPES

esc = html.escape
WA = "529841306938"
SITE = "https://viberivieramaya.com"
GROUPE_DE = {s: g for g, G in GROUPES.items() for s, _ in G["membres"]}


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


def url_of(slug):
    g = GROUPE_DE.get(slug)
    return f"/excursions/{g}/#{slug}" if g else f"/excursions/{slug}/"


def gallery_html(items):
    return '<div class="x-gallery">' + "".join(f'<img src="{src}" alt="{esc(alt)}" loading="lazy">' for src, alt in items) + "</div>"


def apporter(kinds):
    app = [a for k in ("eau", "site", "quad") if k in kinds for a in APPORTER[k]] + APPORTER["toujours"]
    return "".join(f"<li>{esc(a)}</li>" for a in app)


# ---- 1. Lecture des données de chaque excursion ----
P = {}
for slug, d in X.items():
    s = (ROOT / "outils" / "sources" / f"{slug}.html").read_text(encoding="utf-8")
    main = grab(s, r"<main>(.*)</main>")
    name_html = grab(main, r"<h1>(.*?)</h1>")
    hero = grab(main, r'(<div class="x-hero[^"]*".*?</div>)')
    name = html.unescape(name_html)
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


def note_html(taxes):
    note = [f"{t} : à payer sur place, en argent liquide." for t in dict.fromkeys(t for t in taxes if t)]
    note.append("L'horaire de départ et le point de rencontre vous sont confirmés au moment de la réservation. Une question ? Écrivez-nous sur WhatsApp.")
    return "".join(f"<p>{esc(n)}</p>" for n in note)


# Une « entrée » = une carte sur l'accueil = une fiche (excursion seule ou excursion à plusieurs forfaits)
ENTREES, vus = [], set()
for slug, d in X.items():
    g = GROUPE_DE.get(slug)
    if not g:
        ENTREES.append(dict(key=slug, cat=d["cat"], name=P[slug]["name"], sub=P[slug]["sub"], img=d["img"],
                            url=f"/excursions/{slug}/", dur=d["dur"], price=P[slug]["price"], membres=[slug]))
    elif g not in vus:
        vus.add(g)
        G = GROUPES[g]
        mem = [m for m, _ in G["membres"]]
        best = min(mem, key=lambda m: P[m]["val"])
        ENTREES.append(dict(key=g, cat=G["cat"], name=G["name"], sub=G["sub"], img=G["img"], url=f"/excursions/{g}/",
                            dur=" · ".join(dict.fromkeys(X[m]["dur"] for m in mem)), price=P[best]["price"], membres=mem))


def related(entree):
    rel = [e for e in ENTREES if e["cat"] == entree["cat"] and e["key"] != entree["key"]][:3]
    return "".join(f'<a class="x-rel" href="{e["url"]}"><img src="{e["img"]}" alt="" loading="lazy"><span>{esc(e["name"])}</span></a>' for e in rel)


def tail(entree, resa_label, resa_href, sticky_price, wa_name, kinds, taxes, incl=""):
    rel = related(entree)
    wa = f"https://wa.me/{WA}?text=" + quote(f"Bonjour Vibe Riviera Maya ! Je souhaite réserver l'excursion « {wa_name} ». Date : … · Personnes : …")
    return f"""
      {incl}
      <section class="x-block"><h2>À prévoir</h2><ul class="x-incl">{apporter(kinds)}</ul></section>
      <section class="x-block"><h2>Bon à savoir</h2>{note_html(taxes)}</section>
      <section class="x-block x-cta"><h2>Prêt à partir ?</h2><p>Envoyez-nous votre date et le nombre de personnes, on s'occupe du reste.</p><div class="x-actions"><a class="btn btn-dark" href="{resa_href}">{resa_label}</a><a class="btn btn-wa-solid" href="{wa}" target="_blank" rel="noopener">Réserver sur WhatsApp</a></div></section>
      {"<section class='x-block'><h2>Vous aimerez aussi</h2><div class='x-rels'>" + rel + "</div></section>" if rel else ""}
      <p class="x-back"><a href="/#excursions">← Toutes nos excursions</a></p>
    </article>
    <div class="x-sticky"><div class="x-sticky-price">{sticky_price}</div><a class="btn btn-dark" href="{resa_href}">Réserver</a></div>
  """


def set_main(s, main):
    s = re.sub(r"<main>.*</main>", lambda m: f"<main>{main}</main>", s, flags=re.S)
    return s.replace('href="/#tarifs"', 'href="/#excursions"')


# ---- 2. Fiches des excursions seules ----
for e in ENTREES:
    if len(e["membres"]) > 1:
        continue
    slug = e["key"]; d = X[slug]; p = P[slug]
    prog = "".join(f"<li>{esc(x)}</li>" for x in d["prog"])
    main = f"""
    {p["hero"]}
    <article class="container x-main">
      <p class="kicker">{esc(CATS[d["cat"]])}</p>
      <h1>{p["name_html"]}</h1>
      <p class="x-sub">{p["sub_html"]}</p>
      <p class="x-dur"><span>⏱ {esc(d["dur"])}</span></p>
      <p class="x-intro">{esc(d["desc"])}</p>
      {p["gallery"]}
      {p["card"]}
      {p["facts"]}
      <section class="x-block"><h2>Au programme</h2><ol class="x-prog">{prog}</ol></section>""" + tail(
        e, "Réserver cette excursion", p["resa"], p["price"], p["name"], d["t"].split(), [p["taxe"]], p["incl"])
    (ROOT / "excursions" / slug / "index.html").write_text(set_main(p["s"], main), encoding="utf-8")

# ---- 3. Fiches des excursions à plusieurs forfaits ----
for e in ENTREES:
    if len(e["membres"]) == 1:
        continue
    g = e["key"]; G = GROUPES[g]; mem = e["membres"]; labels = dict(G["membres"])
    gal = []
    for m in mem:
        for x in (X[m].get("gal") or [(X[m]["img"], P[m]["name"])]):
            if x not in gal and x[0] != G["img"]:
                gal.append(x)
    gal = gal[:6]
    choix = "".join(f'<a class="x-pick" href="#{m}"><strong>{esc(labels[m])}</strong><span>⏱ {esc(X[m]["dur"])}</span><span class="x-pick-price">{P[m]["price"]}</span></a>' for m in mem)
    pkgs = ""
    for m in mem:
        prog = "".join(f"<li>{esc(x)}</li>" for x in X[m]["prog"])
        pkgs += f"""
      <section class="x-pkg" id="{m}">
        <p class="x-pkg-tag">Forfait</p>
        <h2>{esc(labels[m])}</h2>
        <p class="x-pkg-name">{P[m]["name_html"]} · {P[m]["sub_html"]}</p>
        <p class="x-dur"><span>⏱ {esc(X[m]["dur"])}</span></p>
        <p>{esc(X[m]["desc"])}</p>
        {P[m]["card"]}
        {P[m]["facts"]}
        <h3>Au programme</h3><ol class="x-prog">{prog}</ol>
      </section>"""
    kinds = sorted({k for m in mem for k in X[m]["t"].split()})
    main = f"""
    <div class="x-hero" style="background-image:url({G["img"]})" role="img" aria-label="{esc(G["name"])}"></div>
    <article class="container x-main">
      <p class="kicker">{esc(CATS[G["cat"]])}</p>
      <h1>{esc(G["name"])}</h1>
      <p class="x-sub">{esc(G["sub"])}</p>
      <p class="x-intro">{esc(G["desc"])}</p>
      {gallery_html(gal) if gal else ""}
      <section class="x-block" id="forfaits"><h2>Choisissez votre forfait</h2><div class="x-picks">{choix}</div></section>
      {pkgs}""" + tail(e, "Choisir un forfait", "#forfaits", e["price"], G["name"], kinds,
                      [P[m]["taxe"] for m in mem], "".join(P[m]["incl"] for m in mem))
    old = mem[0]
    s = set_main(P[old]["s"], main)
    s = s.replace(f"/excursions/{old}/", f"/excursions/{g}/")
    s = re.sub(r"<title>.*?</title>", lambda m: f"<title>{esc(G['name'])} | Vibe Riviera Maya</title>", s)
    meta = esc(f"{G['name']} : {G['sub'][0].lower() + G['sub'][1:]}, au départ de Playa del Carmen et de la Riviera Maya. Prix en pesos mexicains. Réservation sur WhatsApp.")
    s = re.sub(r'(<meta name="description" content=")[^"]*', lambda m: m.group(1) + meta, s)
    s = re.sub(r'(<meta property="og:description" content=")[^"]*', lambda m: m.group(1) + esc(G["sub"]), s)
    s = re.sub(r'(<meta property="og:title" content=")[^"]*', lambda m: m.group(1) + esc(f"{G['name']} · Vibe Riviera Maya"), s)
    s = re.sub(r'(<meta property="og:image:alt" content=")[^"]*', lambda m: m.group(1) + esc(G["name"]), s)
    s = re.sub(r'("@type": "TouristTrip", "name": ")[^"]*', lambda m: m.group(1) + G["name"], s)
    out = ROOT / "excursions" / g
    out.mkdir(exist_ok=True)
    if (ROOT / "excursions" / old / "partage.jpg").exists() and not (out / "partage.jpg").exists():
        shutil.copy(ROOT / "excursions" / old / "partage.jpg", out / "partage.jpg")
    (out / "index.html").write_text(s, encoding="utf-8")
    for m in mem:  # anciennes adresses des forfaits : redirection vers la fiche commune
        target = f"/excursions/{g}/#{m}"
        (ROOT / "excursions" / m / "index.html").write_text(f"""<!doctype html>
<html lang="fr"><head><meta charset="utf-8"><title>{esc(G["name"])} | Vibe Riviera Maya</title>
<meta name="robots" content="noindex"><link rel="canonical" href="{SITE}/excursions/{g}/">
<meta http-equiv="refresh" content="0; url={target}"><script>location.replace("{target}")</script></head>
<body><p><a href="{target}">{esc(G["name"])}</a></p></body></html>
""", encoding="utf-8")

# ---- 4. Catalogue de l'accueil ----
chips = '<button class="chip on" data-cat="all">Toutes</button>' + "".join(
    f'<button class="chip" data-cat="{k}">{esc(v)}</button>' for k, v in CATS.items())
cards = []
for cat in CATS:
    for e in ENTREES:
        if e["cat"] != cat:
            continue
        labels = dict(GROUPES[e["key"]]["membres"]) if len(e["membres"]) > 1 else {}
        pk = "".join(
            f'<span class="xc-pkg" data-url="{url_of(m)}" data-tour="{esc(P[m]["name"])}" data-sub="{esc(P[m]["sub"])}" data-dur="{esc(X[m]["dur"])}" data-days="{esc(P[m]["jours"])}" data-tax="{esc(P[m]["taxe"])}" data-incl="{esc(P[m]["incl_items"])}" data-policy="{esc(P[m]["policy"])}">{P[m]["prices"]}</span>'
            for m in e["membres"])
        sub = f'{len(labels)} forfaits : ' + " · ".join(labels.values()) if labels else e["sub"]
        cards.append(f"""          <a class="xc" href="{e["url"]}" data-cat="{cat}">
            <span class="xc-img"><img src="{e["img"]}" alt="{esc(e["name"])}" loading="lazy" decoding="async"></span>
            <span class="xc-body">
              <span class="xc-cat">{esc(CATS[cat])}</span>
              <span class="xc-name">{esc(e["name"])}</span>
              <span class="xc-sub">{esc(sub)}</span>
              <span class="xc-meta"><span>⏱ {esc(e["dur"])}</span><span class="xc-price">{e["price"]}</span></span>
              <span class="xc-go">Voir la fiche →</span>
              <span class="xc-pkgs" hidden>{pk}</span>
            </span>
          </a>""")
catalog = f"""<!-- CATALOGUE:debut (généré par outils/fiches.py) -->
    <section id="excursions" class="section">
      <span id="tarifs" class="anchor"></span>
      <div class="container">
        <div class="section-head">
          <p class="kicker">Toutes nos excursions</p>
          <h2>Choisissez votre aventure</h2>
          <p class="sub">Toutes nos excursions partent de Playa del Carmen et de la Riviera Maya. Prix en pesos mexicains, par personne. Touchez une excursion pour voir sa fiche complète : forfaits, durée, programme et réservation.</p>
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
    n = re.sub(r'href="/excursions/([a-z0-9-]+)/"', lambda m: f'href="{url_of(m.group(1))}"' if m.group(1) in GROUPE_DE else m.group(0), t)
    if n != t:
        f.write_text(n, encoding="utf-8")
sm = ROOT / "sitemap.xml"
if sm.exists():
    t = sm.read_text(encoding="utf-8")
    for g, G in GROUPES.items():
        for m, _ in G["membres"]:
            t = re.sub(r"\s*<url>\s*<loc>" + re.escape(f"{SITE}/excursions/{m}/") + r"</loc>.*?</url>", "", t, flags=re.S)
        if f"{SITE}/excursions/{g}/" not in t:
            t = t.replace("</urlset>", f"  <url>\n    <loc>{SITE}/excursions/{g}/</loc>\n    <image:image><image:loc>{SITE}/excursions/{g}/partage.jpg</image:loc></image:image>\n  </url>\n</urlset>")
    sm.write_text(t, encoding="utf-8")

print(f"{len(ENTREES)} fiches sur l'accueil ({len(X)} excursions, dont {len(GROUPES)} à plusieurs forfaits)")
