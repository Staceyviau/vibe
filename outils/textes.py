# Découpe une page HTML en textes traduisibles (balises, attributs, données structurées, liens WhatsApp).
import html, json, re
from urllib.parse import quote, unquote

BLOC = re.compile(r"(<script\b.*?</script>|<style\b.*?</style>|<symbol\b.*?</symbol>|<!--.*?-->|<[^>]+>)", re.S)
ATTRS = "alt|title|aria-label|placeholder|data-tour|data-sub|data-dur|data-days|data-tax|data-policy"
METAS = "description|og:title|og:description|og:image:alt"
LD_CLES = {"name", "description", "headline", "alternateName"}
GARDER = re.compile(r"^[\W\d_]*$|^[\d\s   ]+ MXN$|^\S+@\S+$")


def traduire(page, tr):
    """Renvoie la page avec chaque texte passé dans tr(texte)."""
    def t(brut):
        x = html.unescape(brut)
        net = re.sub(r"\s+", " ", x).strip()
        av, ap = re.match(r"\s*", x).group(0), re.search(r"\s*$", x).group(0)
        if not net or GARDER.match(net):
            return net + ap if net.startswith(":") else brut
        y = tr(net)
        if y.startswith((":", ",", ".")):  # pas d'espace avant les deux-points en anglais et en espagnol
            av = ""
        return av + html.escape(y, quote=True) + ap

    def ld(v, cle=None):
        if isinstance(v, dict):
            return {k: ld(w, k) for k, w in v.items()}
        if isinstance(v, list):
            return [ld(w, cle) for w in v]
        return tr(v) if isinstance(v, str) and cle in LD_CLES else v

    def wa(m):
        texte = unquote(m.group(2))
        return m.group(1) + quote(tr(texte), safe="")

    out = []
    for p in BLOC.split(page):
        if p.startswith("<script") and "ld+json" in p[:60]:
            corps = re.search(r">(.*)</script>", p, re.S).group(1)
            p = '<script type="application/ld+json">' + json.dumps(ld(json.loads(corps)), ensure_ascii=False).replace("</", "<\\/") + "</script>"
        elif p.startswith(("<script", "<style", "<symbol", "<!--")):
            pass
        elif p.startswith("<"):
            p = re.sub(rf'(\s(?:{ATTRS})=")([^"]*)"', lambda m: m.group(1) + t(m.group(2)) + '"', p)
            p = re.sub(r'(\sdata-incl=")([^"]*)"', lambda m: m.group(1) + "|".join(t(x) for x in m.group(2).split("|")) + '"', p)
            if p.startswith("<meta") and re.search(rf'(name|property)="({METAS})"', p):
                p = re.sub(r'(content=")([^"]*)"', lambda m: m.group(1) + t(m.group(2)) + '"', p)
            p = re.sub(r'(href="https://wa\.me/\d+\?text=)([^"]*)', wa, p)
            p = re.sub(r'(href="/\?tour=)([^"#]*)', wa, p)
        else:
            p = t(p)
        out.append(p)
    return "".join(out)
