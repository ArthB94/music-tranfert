import csv
import os
import time
from ytmusicapi import YTMusic, OAuthCredentials

CLIENT_ID     = os.environ["CLIENT_ID"]
CLIENT_SECRET = os.environ["CLIENT_SECRET"]
OAUTH_PATH    = "/data/oauth.json"
CSV_FOLDER    = "/data/csv"

creds = OAuthCredentials(client_id=CLIENT_ID, client_secret=CLIENT_SECRET)

# ── Authentification (seulement à la première exécution) ──────────────────────
if not os.path.exists(OAUTH_PATH):
    print("=" * 60)
    print("🔐  PREMIÈRE EXÉCUTION — Authentification Google requise")
    print("=" * 60)
    YTMusic.setup_oauth(filepath=OAUTH_PATH, oauth_credentials=creds)
    print("✅  Authentification réussie ! oauth.json sauvegardé.")
    print("    Les prochaines exécutions démarreront directement.\n")

# ── Connexion à YouTube Music ─────────────────────────────────────────────────
ytmusic = YTMusic(OAUTH_PATH, oauth_credentials=creds)
print("✅  Connecté à YouTube Music\n")

# ── Lecture des fichiers CSV ──────────────────────────────────────────────────
csv_files = [f for f in os.listdir(CSV_FOLDER) if f.endswith(".csv")]

if not csv_files:
    print("⚠️  Aucun fichier CSV trouvé dans /data/csv/")
    print("    Placez vos exports Deezer (.csv) dans le dossier csv/ et relancez.")
    exit(0)

print(f"📂  {len(csv_files)} playlist(s) CSV trouvée(s) : {', '.join(csv_files)}\n")

# ── Import de chaque playlist ─────────────────────────────────────────────────
for filename in csv_files:
    playlist_name = filename.replace(".csv", "")
    filepath      = os.path.join(CSV_FOLDER, filename)

    print("=" * 60)
    print(f"▶  Playlist : {playlist_name}")
    print("=" * 60)

    with open(filepath, newline="", encoding="utf-8") as f:
        tracks = list(csv.DictReader(f))

    print(f"   {len(tracks)} titres à importer...")

    # Création de la playlist sur YouTube Music
    playlist_id = ytmusic.create_playlist(playlist_name, "Importé depuis Deezer")
    print(f"   Playlist créée (id: {playlist_id})")

    video_ids = []
    not_found = []

    for i, track in enumerate(tracks, start=1):
        # Colonnes compatibles avec l'export Deezer (extension Chrome)
        title  = (track.get("Track Name")  or track.get("title")  or "").strip()
        artist = (track.get("Artist Name") or track.get("artist") or "").strip()
        album  = (track.get("Album")       or track.get("album")  or "").strip()

        query = f"{title} {artist}"
        if album:
            query += f" {album}"

        results = ytmusic.search(query, filter="songs")
        if results:
            video_ids.append(results[0]["videoId"])
        else:
            not_found.append(f"{title} — {artist}")
            print(f"   ⚠  Non trouvé : {title} — {artist}")

        # Progression tous les 100 titres
        if i % 100 == 0:
            print(f"   ... {i}/{len(tracks)} traités ({len(video_ids)} trouvés)")

        time.sleep(0.5)  # respecter les limites de l'API

    # Ajout des titres trouvés à la playlist (par blocs de 200 max)
    if video_ids:
        chunk_size = 200
        for chunk_start in range(0, len(video_ids), chunk_size):
            chunk = video_ids[chunk_start:chunk_start + chunk_size]
            ytmusic.add_playlist_items(playlist_id, chunk)
        print(f"\n   ✅  {len(video_ids)}/{len(tracks)} titres ajoutés")
    else:
        print("\n   ❌  Aucun titre trouvé")

    # Sauvegarde des titres non trouvés
    if not_found:
        log_path = f"/data/{playlist_name}_non_trouvés.txt"
        with open(log_path, "w", encoding="utf-8") as f:
            f.write("\n".join(not_found))
        print(f"   📄  {len(not_found)} titres non trouvés → {log_path}")

print("\n" + "=" * 60)
print("✅  Import terminé !")
print("=" * 60)
