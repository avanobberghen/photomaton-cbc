#!/usr/bin/env python3
"""Génère le trombinoscope du Chouet'Bike Club en PDF.

Usage (depuis le dépôt photomaton-cbc) :
    python3 generer_trombinoscope.py                  # dossiers Nextcloud par défaut
    python3 generer_trombinoscope.py "chemin/vers/photos"  # autre dossier de photos
    python3 generer_trombinoscope.py "chemin/vers/photos" "chemin/vers/sortie"  # + dossier du PDF

Le script lit toutes les photos nommées par le photomaton
(CBC__Prenom-Nom__Poste__groupe1+groupe2.png) dans le dossier indiqué (Trombinoscope/Photos sur Nextcloud par défaut),
et écrit « Trombinoscope Chouet'Bike Club AAAA-MM-JJ.pdf » dans le dossier de sortie
(par défaut : le dossier Trombinoscope sur Nextcloud). Le logo est lu à côté du script.
Les anciennes versions et les photos originales ne sont jamais modifiées.

Seule dépendance : Pillow  (python3 -m pip install --user Pillow)
"""
import argparse
import csv
import datetime
import json
import math
import re
import sys
import unicodedata
from pathlib import Path

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:
    sys.exit("Pillow est nécessaire : python3 -m pip install --user Pillow")

# --------------------------------------------------------------------------
# Réglages faciles à modifier
# --------------------------------------------------------------------------
TITRE = "Trombinoscope du Chouet'Bike Club"
NOM_PDF = "Trombinoscope Chouet'Bike Club"  # suivi de la date du jour
# Dossiers par défaut (si aucun chemin n'est donné sur la ligne de commande)
DOSSIER_TROMBI = Path("~/Library/CloudStorage/Nextcloud-chouetbikeclub.frama.space-Alexandre/Divers/Trombinoscope").expanduser()
DOSSIER_PHOTOS = DOSSIER_TROMBI / "Photos"   # photos reçues du photomaton
DOSSIER_SORTIE = DOSSIER_TROMBI              # où écrire les PDF datés
LOGO = "logo-cbc.png"          # cherché dans le dossier du script
DPI = 200                      # qualité d'impression

# Groupes, dans l'ordre de la légende et des parts du disque.
# Couleurs au format "#rrggbb".
GROUPES = [
    ("comite",     "Comité",                      "#7a4bc0"),
    ("evenements", "Organisation des événements", "#d22a6c"),
    ("sportive",   "Commission sportive",         "#14955a"),
    ("moniteurs",  "Moniteurs",                   "#3b82c4"),  # bleu du club, éclairci
]
COULEUR_AUTRE = "#6b7280"
# couleurs.json (à côté du script), s'il existe, remplace les groupes et couleurs ci-dessus.
_cfg = Path(__file__).resolve().parent / "couleurs.json"
if _cfg.exists():
    _c = json.loads(_cfg.read_text(encoding="utf-8"))
    GROUPES = [(g["id"], g["nom"], g["couleur"]) for g in _c.get("groupes", [])] or GROUPES
    COULEUR_AUTRE = _c.get("autre", COULEUR_AUTRE)
# Anciens groupes encore présents dans les noms de fichiers du photomaton -> groupe actuel
ALIAS = {"bureau": "comite"}

# Le photomaton retire les accents des noms de fichiers : on les remet pour les rôles connus.
ROLES = {
    "president": "Président", "presidente": "Présidente",
    "vice-president": "Vice-président", "vice-presidente": "Vice-présidente",
    "secretaire": "Secrétaire", "tresoriere": "Trésorière", "tresorier": "Trésorier",
    "responsable-organisation-des-evenements": "Responsable organisation des événements",
    "membre-du-comite": "Membre du comité", "commission-sportive": "Commission sportive",
    "moniteur": "Moniteur", "monitrice": "Monitrice",
}

ENCRE = (20, 23, 28)
GRIS = (91, 98, 112)
FOND_CARTE = (245, 246, 248)
BORD = (227, 230, 235)

# --------------------------------------------------------------------------

# Format actuel : CBC__Prénom__Nom__Poste__groupes.png ; ancien : CBC__Prénom-Nom__Poste__groupes.png
MOTIF = re.compile(r"^CBC__(.+?)__(.+?)__(.*?)__([a-z+]+)\.png$", re.I)
MOTIF_ANCIEN = re.compile(r"^CBC__(.+?)__(.*?)__([a-z+]+)\.png$", re.I)


def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def police(gras, taille):
    noms = (["Barlow-SemiBold.ttf", "Barlow-Bold.ttf", "Arial Bold.ttf", "Helvetica.ttc", "DejaVuSans-Bold.ttf"] if gras
            else ["Barlow-Regular.ttf", "Arial.ttf", "Helvetica.ttc", "DejaVuSans.ttf"])
    dossiers = [Path(__file__).parent, Path("/System/Library/Fonts/Supplemental"), Path("/System/Library/Fonts"),
                Path("/Library/Fonts"), Path.home() / "Library/Fonts", Path("/usr/share/fonts/truetype/dejavu"),
                Path("C:/Windows/Fonts")]
    for n in noms:
        for d in dossiers:
            p = d / n
            if p.exists():
                try:
                    return ImageFont.truetype(str(p), taille, index=1 if (gras and n.endswith(".ttc")) else 0)
                except OSError:
                    continue
    return ImageFont.load_default(taille)


def fonction_lisible(slug):
    parts = [p for p in re.split(r"-et-", slug, flags=re.I) if p]
    cle = lambda p: unicodedata.normalize("NFD", p.lower()).encode("ascii", "ignore").decode()
    noms = [ROLES.get(cle(p), p.replace("-", " ")) for p in parts]
    noms = [noms[0]] + [n[0].lower() + n[1:] if n else n for n in noms[1:]] if noms else []
    if len(noms) <= 1:
        return "".join(noms)
    return ", ".join(noms[:-1]) + " et " + noms[-1]


def lire_corrections(dossier):
    """corrections.csv (facultatif) : fichier;prenom;nom;fonction — pour remettre accents ou noms composés."""
    f = dossier / "corrections.csv"
    res = {}
    if f.exists():
        with f.open(encoding="utf-8-sig", newline="") as fh:
            for ligne in csv.DictReader(fh, delimiter=";"):
                if ligne.get("fichier"):
                    res[unicodedata.normalize("NFC", ligne["fichier"].strip())] = {k: (v or "").strip() for k, v in ligne.items()}
    return res


def lire_personnes(dossier, base):
    corr = lire_corrections(base)
    ids = {g[0] for g in GROUPES}
    personnes = []
    for f in sorted(dossier.iterdir()):
        # macOS enregistre les noms de fichiers en NFD (lettre + accent séparés) : on recompose
        nom_f = unicodedata.normalize("NFC", f.name)
        m = MOTIF.match(nom_f)
        if m:
            prenom, nom = m.group(1), m.group(2).replace("-", " ")
            poste, grp = m.group(3), m.group(4)
        else:
            m = MOTIF_ANCIEN.match(nom_f)
            if not m:
                continue
            mots = m.group(1).split("-")
            prenom, nom = mots[0], " ".join(mots[1:])
            poste, grp = m.group(2), m.group(3)
        fonction = fonction_lisible(poste)
        groupes = [ALIAS.get(g, g) for g in grp.lower().split("+")]
        groupes = [g for g in groupes if g in ids]
        c = corr.get(unicodedata.normalize("NFC", f.name), {})
        prenom = c.get("prenom") or prenom
        nom = c.get("nom") or nom
        fonction = c.get("fonction") or fonction
        personnes.append({"fichier": f, "prenom": prenom, "nom": nom, "fonction": fonction,
                          "groupes": [g for g in GROUPES if g[0] in groupes]})
    sans_accent = lambda s: unicodedata.normalize("NFD", s).encode("ascii", "ignore").decode().casefold()
    personnes.sort(key=lambda p: (sans_accent(p["nom"]), sans_accent(p["prenom"])))
    return personnes


def rogner(photo):
    """Retire la bande transparente sous le buste (laissée par le photomaton)."""
    if photo.mode != "RGBA":
        return photo.convert("RGBA")
    boite = photo.getchannel("A").getbbox()
    return photo.crop((0, 0, photo.width, boite[3])) if boite else photo


def vignette(photo, groupes, taille):
    """Portrait sur un disque partagé en parts aux couleurs des groupes ; la tête peut dépasser en haut."""
    k = 3  # sur-échantillonnage pour des bords lisses
    S = taille * k
    u = S / 100  # mêmes proportions que la page web : disque cx 50, cy 54, r 44
    cx, cy, r = 50 * u, 54 * u, 44 * u
    img = Image.new("RGBA", (S, S), FOND_CARTE + (255,))
    d = ImageDraw.Draw(img)
    couleurs = [hex_rgb(g[2]) for g in groupes] or [hex_rgb(COULEUR_AUTRE)]
    n = len(couleurs)
    disque = (cx - r, cy - r, cx + r, cy + r)
    if n == 1:
        d.ellipse(disque, fill=couleurs[0])
    else:
        # Départ décalé pour un nombre impair de parts : aucune part n'est cachée derrière le buste
        depart = -90 - (180 / n if n % 2 else 0)
        for i, c in enumerate(couleurs):
            a0 = depart + i * 360 / n
            d.pieslice(disque, a0, a0 + 360 / n, fill=c)
        for i in range(n):
            a = math.radians(depart + i * 360 / n)
            d.line((cx, cy, cx + r * math.cos(a), cy + r * math.sin(a)), fill=FOND_CARTE, width=max(1, int(0.8 * u)))
    # Masque : disque + moitié haute
    masque = Image.new("L", (S, S), 0)
    dm = ImageDraw.Draw(masque)
    dm.ellipse(disque, fill=255)
    dm.rectangle((0, 0, S, cy), fill=255)
    # Portrait : boîte x -15..115, y 0..98, centré, posé en bas
    p = rogner(photo)
    e = min(130 * u / p.width, (cy + r) / p.height)
    w, h = max(1, round(p.width * e)), max(1, round(p.height * e))
    p = p.resize((w, h), Image.LANCZOS)
    calque = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    calque.paste(p, (round(cx - w / 2), round(cy + r - h)), p)
    alpha = Image.composite(calque.getchannel("A"), Image.new("L", (S, S), 0), masque)
    calque.putalpha(alpha)
    img.alpha_composite(calque)
    return img.resize((taille, taille), Image.LANCZOS).convert("RGB")


def couper(texte, font, largeur, draw):
    mots, lignes, cur = texte.split(), [], ""
    for m in mots:
        essai = (cur + " " + m).strip()
        if draw.textlength(essai, font=font) <= largeur or not cur:
            cur = essai
        else:
            lignes.append(cur)
            cur = m
    if cur:
        lignes.append(cur)
    return lignes


def generer(dossier, sortie, base):
    personnes = lire_personnes(dossier, base)
    if not personnes:
        sys.exit("Aucune photo CBC__…png trouvée dans " + str(dossier))
    N = len(personnes)

    mm = DPI / 25.4
    W, H = round(210 * mm), round(297 * mm)
    marge = round(12 * mm)
    page = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(page)

    # Écharpe de couleurs en haut
    bw = W / len(GROUPES)
    for i, g in enumerate(GROUPES):
        d.rectangle((round(i * bw), 0, round((i + 1) * bw), round(2.5 * mm)), fill=hex_rgb(g[2]))

    # En-tête : logo + titre (réduit si besoin pour tenir sur la largeur)
    y = marge
    x = marge
    if (base / LOGO).exists():
        logo = Image.open(base / LOGO).convert("RGBA")
        lh = round(22 * mm)
        logo = logo.resize((round(logo.width * lh / logo.height), lh), Image.LANCZOS)
        page.paste(logo, (x, y), logo)
        x += logo.width + round(5 * mm)
    taille = round(9 * mm)
    ft = police(True, taille)
    while d.textlength(TITRE, font=ft) > W - marge - x and taille > 20:
        taille -= 2
        ft = police(True, taille)
    d.text((x, y + round(1 * mm)), TITRE, font=ft, fill=ENCRE)
    d.text((x, y + round(13 * mm)),
           f"{datetime.date.today():%d/%m/%Y}",
           font=police(False, round(3.6 * mm)), fill=GRIS)
    y += round(28 * mm)

    # Légende : pastilles pleines de couleur, toutes sur une seule ligne
    largeur = W - 2 * marge
    ecart_leg = round(2 * mm)
    taille = round(3.3 * mm)
    while True:
        f_leg = police(True, taille)
        pad = taille * 0.9
        larg = [d.textlength(g[1], font=f_leg) + 2 * pad for g in GROUPES]
        if sum(larg) + ecart_leg * (len(GROUPES) - 1) <= largeur or taille <= 12:
            break
        taille -= 1
    ph = round(taille * 2.1)
    lx = marge + (largeur - sum(larg) - ecart_leg * (len(GROUPES) - 1)) / 2
    for (_, nom, c), pw in zip(GROUPES, larg):
        d.rounded_rectangle((lx, y, lx + pw, y + ph), radius=ph // 2, fill=hex_rgb(c))
        d.text((lx + pw / 2, y + ph / 2), nom, font=f_leg, fill="white", anchor="mm")
        lx += pw + ecart_leg
    y += ph + round(7 * mm)

    # Grille : on choisit le nombre de colonnes qui donne les plus grands portraits
    # tout en faisant tenir tout le monde sur cette seule page.
    haut_dispo = H - marge - y
    RT = 0.62      # hauteur du texte sous le portrait, en proportion de la largeur de la carte
    RE = 0.12      # espace entre cartes, en proportion de la largeur
    MAXI = 62 * mm  # taille maximale d'une carte quand il y a peu de monde
    meilleur = None
    for cols in range(1, N + 1):
        rows = math.ceil(N / cols)
        c = min(largeur / (cols + RE * (cols - 1)), haut_dispo / (rows * (1 + RT) + RE * (rows - 1)), MAXI)
        if not meilleur or c > meilleur[0] + 0.5:
            meilleur = (c, cols, rows)
    c, cols, rows = meilleur
    c = int(c)
    e = round(c * RE)
    ht = round(c * (1 + RT))
    k = c / (42.75 * mm)  # facteur d'échelle du texte (1 = carte de 4 colonnes)
    f_pre, f_fn = police(False, max(8, round(3.6 * mm * k))), police(False, max(8, round(3.1 * mm * k)))
    x0 = marge + (largeur - (cols * c + (cols - 1) * e)) / 2

    for i, p in enumerate(personnes):
        col, row = i % cols, i // cols
        # dernière ligne incomplète : centrée
        n_ligne = min(cols, N - row * cols)
        decal = (cols - n_ligne) * (c + e) / 2
        x = round(x0 + decal + col * (c + e))
        yy = y + row * (ht + e)
        rayon = max(4, round(c * 0.07))
        d.rounded_rectangle((x, yy, x + c, yy + ht), radius=rayon, fill="white", outline=BORD, width=2)
        with Image.open(p["fichier"]) as im:
            v = vignette(im, p["groupes"], c - 4)
        masque = Image.new("L", v.size, 0)
        ImageDraw.Draw(masque).rounded_rectangle((0, 0, v.width, v.height + rayon * 2), radius=rayon, fill=255)
        page.paste(v, (x + 2, yy + 2), masque)
        tx, ty, lt = x + round(c * 0.07), yy + c + round(c * 0.06), c - round(c * 0.14)
        d.text((tx, ty), p["prenom"], font=f_pre, fill=ENCRE)
        ty += round(4.6 * mm * k)
        taille = max(8, round(4.2 * mm * k))
        fn = police(True, taille)
        while d.textlength(p["nom"].upper(), font=fn) > lt and taille > 8:
            taille -= 1
            fn = police(True, taille)
        d.text((tx, ty), p["nom"].upper(), font=fn, fill=ENCRE)
        ty += round(5.6 * mm * k)
        for ligne in couper(p["fonction"], f_fn, lt, d)[:3]:
            d.text((tx, ty), ligne, font=f_fn, fill=GRIS)
            ty += round(3.9 * mm * k)

    page.save(sortie, "PDF", resolution=DPI)
    print(f"{N} personne(s) sur une page ({cols} colonnes) -> {sortie}")


def main():
    ici = Path(__file__).resolve().parent
    a = argparse.ArgumentParser(description="Génère le trombinoscope du Chouet'Bike Club en PDF.")
    a.add_argument("photos", nargs="?", type=Path, default=DOSSIER_PHOTOS,
                   help="dossier des photos (par défaut : Trombinoscope/Photos sur Nextcloud)")
    a.add_argument("sortie", nargs="?", type=Path, default=DOSSIER_SORTIE,
                   help="dossier où écrire le PDF daté du jour (par défaut : Trombinoscope sur Nextcloud)")
    args = a.parse_args()
    args.photos = args.photos.expanduser().resolve()
    if not args.photos.is_dir():
        sys.exit(f"Dossier de photos introuvable : {args.photos}")
    dossier_sortie = args.sortie.expanduser().resolve()
    dossier_sortie.mkdir(parents=True, exist_ok=True)
    # Date en suffixe ; si le PDF du jour existe déjà, on ajoute (2), (3)… pour ne rien écraser
    jour = f"{datetime.date.today():%Y-%m-%d}"
    sortie = dossier_sortie / f"{NOM_PDF} {jour}.pdf"
    n = 2
    while sortie.exists():
        sortie = dossier_sortie / f"{NOM_PDF} {jour} ({n}).pdf"
        n += 1
    generer(args.photos, sortie, ici)


if __name__ == "__main__":
    main()
