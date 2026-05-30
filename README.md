# Spotify CSV → YouTube Music (Docker)

Importe automatiquement une playlist depuis un CSV vers YouTube Music,
sans API key Google, sans quota, sans copier de headers manuellement.

---

## Structure du projet

```
spotify-to-ytmusic/
├── setup.bat            ← double-clic pour générer browser.json
├── setup_windows.py     ← script Playwright (lancé par setup.bat)
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── app/
│   └── main.py          ← import CSV → YouTube Music
└── data/
    ├── input/
    │   ├── playlist.csv     ← ton fichier CSV ici
    │   └── browser.json     ← généré automatiquement par setup.bat
    └── output/
        └── non_trouves.txt  ← généré après l'import
```

---

## Étape 1 — Génère browser.json (une seule fois)

Double-clique sur **setup.bat**

→ Chrome s'ouvre automatiquement
→ Connecte-toi à ton compte Google sur music.youtube.com
→ `browser.json` est généré automatiquement dans `data/input/`
→ La fenêtre se ferme toute seule

> Prérequis : Python installé et dans le PATH
> → https://python.org (coche "Add to PATH" à l'installation)

---

## Étape 2 — Place ton CSV

Format attendu dans `data/input/playlist.csv` :

```csv
Titre,Artiste
Bohemian Rhapsody,Queen
Blinding Lights,The Weeknd
```

---

## Étape 3 — Lance l'import

```bash
docker compose run --rm importer
```

---

## Variables d'environnement (docker-compose.yml)

| Variable        | Défaut               | Description                  |
|-----------------|----------------------|------------------------------|
| PLAYLIST_NAME   | Ma Playlist Importée | Nom de la playlist YT Music  |
| COLUMN_TITLE    | Titre                | Nom de la colonne titre       |
| COLUMN_ARTIST   | Artiste              | Nom de la colonne artiste     |
| WORKERS         | 5                    | Recherches parallèles         |
| DELAY_SECONDS   | 0.2                  | Délai entre requêtes          |
| BATCH_SIZE      | 50                   | Titres ajoutés par appel API  |

---

## Résultats

- ✅ Playlist créée sur ton compte YouTube Music
- 📄 `data/output/non_trouves.txt` : titres non trouvés (~5-10%)
- 🔗 Le lien direct vers ta playlist est affiché dans les logs
