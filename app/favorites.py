import logging
import time

from ytmusicapi import YTMusic

from config import DELAY

log = logging.getLogger(__name__)


def like_tracks(yt: YTMusic, video_ids: list[str]) -> tuple[int, int]:
    """
    Like chaque titre via rate_song (équivalent du bouton ❤️ natif).
    Retourne (nb_succès, nb_échecs).
    """
    success = 0
    failed = 0
    total = len(video_ids)

    log.info(f"  Like de {total} titres...")
    for i, video_id in enumerate(video_ids, start=1):
        try:
            yt.rate_song(video_id, "LIKE")
            log.info(f"  [{i}/{total}] ❤️  Liké : {video_id}")
            success += 1
        except Exception as e:
            log.warning(f"  [{i}/{total}] Échec like {video_id} : {e}")
            failed += 1
        time.sleep(DELAY)

    return success, failed


def subscribe_artists(yt: YTMusic, channel_ids: list[str]) -> tuple[int, int]:
    """
    Suit chaque artiste via subscribe_artists.
    Retourne (nb_succès, nb_échecs).
    """
    success = 0
    failed = 0
    total = len(channel_ids)

    log.info(f"  Abonnement à {total} artistes...")
    for i, channel_id in enumerate(channel_ids, start=1):
        try:
            yt.subscribe_artists([channel_id])
            log.info(f"  [{i}/{total}] ✅ Suivi : {channel_id}")
            success += 1
        except Exception as e:
            log.warning(f"  [{i}/{total}] Échec abonnement {channel_id} : {e}")
            failed += 1
        time.sleep(DELAY)

    return success, failed