# Playa Paraíso — Tours & Locations à Playa del Carmen

Site vitrine (HTML/CSS/JS, sans dépendance) pour vendre des tours et promouvoir des locations touristiques.

## À personnaliser
- `script.js` : constante `WHATSAPP` (votre numéro, ex. `529841234567`)
- `index.html` : nom, téléphone, e-mail, tours, prix, logements, avis réels
- `style.css` : remplacer les dégradés `.t-*` / `.r-*` par vos photos (`background: url(photos/cenote.jpg) center/cover;`)

## Mise en ligne gratuite
GitHub → Settings → Pages → Source : branche `main`, dossier `/` (root).

## Modifier le site
- Excursions : `outils/excursions.py`, puis `python3 outils/fiches.py` (prérequis : `pip install pillow`). Cette commande refait les fiches, les photos WebP, le plan du site et les versions `/en/` et `/es/`.
- Ne pas modifier `en/` ni `es/` à la main : ils sont recréés à chaque fois.
- Traductions : `outils/langues/en.json` et `es.json` (textes des pages), `textes.en.js` et `textes.es.js` (formulaire et assistante). La commande signale les textes pas encore traduits.
