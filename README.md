# Deezer → YouTube Music Importer 🎵

Importe vos playlists Deezer (CSV) vers YouTube Music via Docker.

## Prérequis

- [Docker Desktop](https://www.docker.com/products/docker-desktop) installé et lancé

## Structure du projet

```
music-tranfert/
├── csv/                    ← Placez vos fichiers CSV Deezer ici
├── data/                   ← Généré automatiquement (oauth.json, logs)
├── Dockerfile
├── docker-compose.yml
├── config.env              ← Vos identifiants Google Cloud
├── import_playlists.py
└── README.md
```

## Configuration

### 1. Créer un projet Google Cloud

1. Allez sur https://console.cloud.google.com
2. Créez un projet (ex: `music-tranfert`)
3. Activez l'API **YouTube Data API v3**
4. Créez des identifiants → **ID client OAuth** → type **"Téléviseurs et appareils à saisie limitée"**
5. Copiez le `Client ID` et le `Client Secret`

### 2. Remplir config.env

```env
CLIENT_ID=votre_client_id
CLIENT_SECRET=votre_client_secret
```

### 3. Exporter vos playlists Deezer en CSV

Utilisez l'extension Chrome gratuite :
https://github.com/matija2209/deezer-export-extension

Placez les fichiers `.csv` dans le dossier `csv/`.
Le nom du fichier deviendra le nom de la playlist.

## Lancement

### Première exécution (authentification)

```powershell
docker compose run --rm music-tranfert
```

Suivez les instructions : une URL et un code s'affichent.
Ouvrez l'URL dans votre navigateur, connectez-vous à Google et entrez le code.
Le fichier `data/oauth.json` est créé automatiquement.

### Exécutions suivantes (import direct)

```powershell
docker compose run --rm music-tranfert
```

L'authentification est mémorisée, l'import démarre directement.

## Résultats

- Les playlists sont créées sur votre YouTube Music
- Les titres non trouvés sont listés dans `data/<playlist>_non_trouvés.txt`
- SimpMusic synchronise automatiquement vos playlists YouTube Music
