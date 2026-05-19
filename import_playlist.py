import csv
import os
import time
from ytmusicapi import YTMusic, OAuthCredentials

YOUTUBE_CLIENT_ID = os.environ["YOUTUBE_CLIENT_ID"]
CLIENT_SECRET = os.environ["CLIENT_SECRET"]

# Première exécution : génère oauth.json
if not os.path.exists("/data/oauth.json"):
    print("🔐 Authentification requise...")
    YTMusic.setup_oauth(
        filepath="/data/oauth.json",
        oauth_credentials=OAuthCredentials(
            client_id=YOUTUBE_CLIENT_ID,
            client_secret=CLIENT_SECRET
        )
    )

ytmusic = YTMusic("/data/oauth.json", oauth_credentials=OAuthCredentials(
    client_id=YOUTUBE_CLIENT_ID,
    client_secret=CLIENT_SECRET
))

csv_folder = "/data/csv"

for filename in os.listdir(csv_folder):
    if not filename.endswith(".csv"):
        continue

    playlist_name = filename.replace(".csv", "")
    print(f"\n▶ Traitement de : {playlist_name}")

    with open(f"{csv_folder}/{filename}", newline='', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        tracks = list(reader)

    playlist_id = ytmusic.create_playlist(playlist_name, "Importé depuis Deezer")
    print(f"  Playlist créée : {playlist_id}")

    video_ids = []
    not_found = []

    for i, track in enumerate(tracks):
        title  = track.get("Track Name") or track.get("title") or ""
        artist = track.get("Artist Name") or track.get("artist") or ""
        query  = f"{title} {artist}"

        results = ytmusic.search(query, filter="songs")
        if results:
            video_ids.append(results[0]["videoId"])
        else:
            not_found.append(query)
            print(f"  ⚠ Non trouvé : {query}")

        if i % 50 == 0:
            print(f"  ... {i}/{len(tracks)} traités")

        time.sleep(0.5)

    if video_ids:
        ytmusic.add_playlist_items(playlist_id, video_ids)
        print(f"  ✅ {len(video_ids)} titres ajoutés")

    if not_found:
        log_path = f"/data/{playlist_name}_non_trouvés.txt"
        with open(log_path, "w", encoding="utf-8") as f:
            f.write("\n".join(not_found))
        print(f"  ❌ {len(not_found)} non trouvés → {log_path}")

print("\n✅ Import terminé !")