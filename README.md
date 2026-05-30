# Spotify CSV → YouTube Music (Docker)

Importe automatiquement une playlist depuis un CSV vers YouTube Music,
sans API key Google, sans quota.

---

## Structure du projet

```
spotify-to-ytmusic/
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── app/
│   └── main.py
└── data/
    ├── input/
    │   ├── playlist.csv     ← ton fichier CSV ici
    │   └── browser.json     ← généré à l'étape 1
    └── output/
        └── non_trouves.txt  ← généré après l'exécution
```

---

## Étape 1 — Générer le browser.json

Le `browser.json` permet au script de s'authentifier sur YouTube Music
sans clé API.

1. Installe ytmusicapi localement (une seule fois) :

   ```bash
   pip install ytmusicapi
   ytmusicapi browser
   ```
2. Suis les instructions :

   - Ouvre Chrome → music.youtube.com → connecte-toi
   - F12 → Réseau → rafraîchis la page
   - Clique sur une requête → Clic droit → **Copy request headers**
   - Colle dans le terminal → Entrée deux fois
3. Copie le `browser.json` généré dans `data/input/`

---

## Étape 2 — Prépare ton CSV

Place ton fichier CSV dans `data/input/playlist.csv`.
Format attendu :

```csv
Titre,Artiste
Bohemian Rhapsody,Queen
Blinding Lights,The Weeknd
```

Si tes colonnes ont des noms différents, modifie dans `docker-compose.yml` :

```yaml
- COLUMN_TITLE=NomDeTaColonneTitre
- COLUMN_ARTIST=NomDeTaColonneArtiste
```

---

## Étape 3 — Lance le script

```bash
docker compose up --build
```

---

## Variables d'environnement disponibles

| Variable          | Défaut                      | Description                         |
| ----------------- | ---------------------------- | ----------------------------------- |
| `CSV_FILE`      | `/data/input/playlist.csv` | Chemin du CSV                       |
| `PLAYLIST_NAME` | `Ma Playlist Importée`    | Nom de la playlist YouTube Music    |
| `BROWSER_JSON`  | `/data/input/browser.json` | Chemin du fichier d'auth            |
| `COLUMN_TITLE`  | `Titre`                    | Nom de la colonne titre dans le CSV |
| `COLUMN_ARTIST` | `Artiste`                  | Nom de la colonne artiste           |
| `OUTPUT_DIR`    | `/data/output`             | Dossier de sortie                   |
| `DELAY_SECONDS` | `0.5`                      | Délai entre requêtes (anti-ban)   |

---

## Résultats

- ✅ Playlist créée automatiquement sur ton compte YouTube Music
- 📄 `data/output/non_trouves.txt` : titres non trouvés (~5-10%)
- 🔗 Le lien direct vers ta playlist est affiché dans les logs
