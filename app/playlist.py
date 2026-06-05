import logging
import sys
import time

from ytmusicapi import YTMusic

from config import BATCH_DELAY, BATCH_SIZE, MAX_RETRIES

log = logging.getLogger(__name__)

_TOKEN_ERRORS = ("401", "Expecting value")


def _is_token_error(message: str) -> bool:
    return any(marker in message for marker in _TOKEN_ERRORS)


def _log_mid_import_token_error() -> None:
    log.error("=" * 55)
    log.error("❌ TOKEN EXPIRÉ en cours d'import.")
    log.error("   Relance setup_windows.bat puis relance l'import.")
    log.error("   Les titres déjà trouvés sont en cache — la recherche")
    log.error("   ne sera pas refaite.")
    log.error("=" * 55)


def _chunks(lst: list, n: int):
    for i in range(0, len(lst), n):
        yield lst[i : i + n]


def _is_success(response) -> bool:
    if isinstance(response, str):
        return True
    if isinstance(response, dict):
        return "SUCCEEDED" in response.get("status", "")
    return False


def _is_duplicate_confirmation(response) -> bool:
    """
    YouTube Music retourne STATUS_FAILED quand des titres sont déjà présents.
    Deux variantes connues selon la taille du batch :
      - batch > 1 titre  : actions contient "confirmDialogEndpoint"
      - batch = 1 titre  : actions contient "addToToastAction"
    Dans les deux cas ce n'est pas une vraie erreur : on rejoue avec
    dedupeOption=DEDUPE_OPTION_DROP_DUPLICATE pour ignorer les doublons.
    """
    if not isinstance(response, dict):
        return False
    if "STATUS_FAILED" not in response.get("status", ""):
        return False
    actions = response.get("actions", [])
    return any(
        "confirmDialogEndpoint" in a or "addToToastAction" in a
        for a in actions
    )


def _add_batch_with_retry(
    yt: YTMusic, playlist_id: str, batch: list[str], batch_num: int, total_batches: int
) -> int:
    batch = list(dict.fromkeys(batch))

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            response = yt.add_playlist_items(playlist_id, batch)

            if _is_success(response):
                log.info(f"  Batch {batch_num}/{total_batches} : {len(batch)} titres ajoutés")
                return len(batch)

            if _is_duplicate_confirmation(response):
                # YouTube Music signale des doublons mais les titres nouveaux
                # ont quand même été traités. On tente une deuxième passe avec
                # duplicates=False ; si elle échoue encore pour doublons,
                # on considère le batch comme réussi — les nouveaux titres
                # sont bien ajoutés et les doublons ont déjà été filtrés
                # en amont par _fetch_existing_video_ids.
                log.info(f"  Batch {batch_num} : doublons détectés, on ignore et on continue...")
                try:
                    dedup_response = yt.add_playlist_items(playlist_id, batch, duplicates=False)
                    if _is_success(dedup_response) or _is_duplicate_confirmation(dedup_response):
                        log.info(f"  Batch {batch_num}/{total_batches} : {len(batch)} titre(s) traité(s) (doublons ignorés)")
                        return len(batch)
                    log.warning(f"  Batch {batch_num} : réponse inattendue après déduplication : {dedup_response!r}")
                except Exception as e:
                    log.warning(f"  Batch {batch_num} : erreur lors de la déduplication : {e!r}")

            else:
                log.warning(f"  Batch {batch_num} tentative {attempt} : réponse non valide : {response!r}")

        except Exception as e:
            err = str(e)
            if _is_token_error(err):
                _log_mid_import_token_error()
                sys.exit(1)
            log.warning(f"  Batch {batch_num} tentative {attempt} : erreur : {e!r}")

        time.sleep(BATCH_DELAY * attempt)

    log.error(f"  Batch {batch_num} : échec après {MAX_RETRIES} tentatives.")
    return 0


def _retry_individually(yt: YTMusic, playlist_id: str, video_ids: list[str]) -> int:
    log.info(f"Retry individuel pour {len(video_ids)} titres en échec...")
    recovered = 0
    for video_id in video_ids:
        try:
            response = yt.add_playlist_items(playlist_id, [video_id])
            if _is_success(response):
                recovered += 1
        except Exception as e:
            log.warning(f"  Échec définitif pour {video_id} : {e!r}")
        time.sleep(1.0)
    log.info(f"  {recovered}/{len(video_ids)} titres récupérés")
    return recovered


def _fetch_existing_video_ids(yt: YTMusic, playlist_id: str) -> set[str]:
    """
    Récupère les videoId déjà présents dans une playlist existante.
    Retourne un set vide en cas d'erreur (playlist vide ou inaccessible).
    """
    try:
        playlist_data = yt.get_playlist(playlist_id, limit=None)
        return {
            track["videoId"]
            for track in playlist_data.get("tracks", [])
            if track.get("videoId")
        }
    except Exception as e:
        log.warning(f"Impossible de récupérer le contenu de la playlist : {e}")
        return set()


class PlaylistRegistry:
    """
    Charge la liste des playlists de la bibliothèque une seule fois
    et sert de source de vérité locale pour tout le run.

    Suit également quelles playlists ont été créées dans ce run
    pour éviter un appel réseau inutile sur une playlist neuve (vide).
    """

    def __init__(self, yt: YTMusic) -> None:
        self._yt = yt
        self._registry: dict[str, str] = {}   # {name: playlist_id}
        self._created_ids: set[str] = set()   # ids créés dans ce run
        self._load()

    def _load(self) -> None:
        """
        Charge toutes les playlists en une seule requête (limit=None).
        Arrête le script si la récupération échoue — on ne peut pas
        garantir l'absence de doublons sans connaître l'état actuel.
        """
        log.info("Chargement de la bibliothèque de playlists...")
        try:
            playlists = self._yt.get_library_playlists(limit=None)
            for p in playlists:
                name = p.get("title", "").strip()
                pid = p.get("playlistId", "")
                if name and pid:
                    self._registry[name] = pid
        except Exception as e:
            err = str(e)
            log.error("=" * 55)
            log.error("❌ Impossible de charger la bibliothèque de playlists.")
            log.error(f"   Erreur : {err}")
            if _is_token_error(err):
                log.error("   Le token est probablement expiré.")
                log.error("   → Relance setup_windows.bat puis relance l'import.")
            else:
                log.error("   → Vérifie ta connexion et relance l'import.")
            log.error("=" * 55)
            sys.exit(1)

        log.info(f"  {len(self._registry)} playlist(s) trouvée(s) dans la bibliothèque.")

    def get_or_create(self, name: str) -> str | None:
        """
        Retourne l'id d'une playlist existante portant ce nom,
        ou en crée une nouvelle et l'enregistre localement.

        Retourne None si YouTube Music refuse la création pour cause de
        rate limit (trop de playlists créées en peu de temps) — la playlist
        est alors skippée sans arrêter le script.

        Arrête le script si le token est expiré.
        """
        if name in self._registry:
            pid = self._registry[name]
            log.info(f"Playlist existante réutilisée : '{name}' (id: {pid})")
            return pid

        try:
            pid = self._yt.create_playlist(name, "Importée depuis CSV via Docker")
            log.info(f"Playlist créée : '{name}' (id: {pid})")
            self._registry[name] = pid
            self._created_ids.add(pid)
            return pid
        except Exception as e:
            err = str(e)
            if _is_token_error(err):
                log.error("=" * 55)
                log.error("❌ TOKEN EXPIRÉ — Impossible de créer la playlist.")
                log.error("   Relance setup_windows.bat puis relance l'import.")
                log.error("=" * 55)
                sys.exit(1)
            if "too many playlists" in err.lower() or "400" in err:
                log.warning(f"⚠️  Playlist '{name}' ignorée : {e}")
                log.warning("   YouTube Music limite la création de playlists.")
                log.warning("   → Relance l'import dans quelques minutes pour créer les playlists restantes.")
                return None
            log.error(f"Erreur lors de la création de la playlist '{name}' : {e}")
            sys.exit(1)

    def is_new(self, playlist_id: str) -> bool:
        """Retourne True si la playlist a été créée dans ce run."""
        return playlist_id in self._created_ids


def populate(yt: YTMusic, registry: PlaylistRegistry, playlist_id: str, video_ids: list[str]) -> int:
    """
    Ajoute uniquement les titres absents de la playlist.

    Si la playlist vient d'être créée (registry.is_new), on saute
    l'appel get_playlist — elle est forcément vide.

    Retourne le nombre de titres réellement ajoutés.
    """
    unique_ids = list(dict.fromkeys(video_ids))

    if registry.is_new(playlist_id):
        log.info(f"  Playlist nouvelle : ajout direct de {len(unique_ids)} titre(s).")
        missing_ids = unique_ids
    else:
        existing_ids = _fetch_existing_video_ids(yt, playlist_id)
        missing_ids = [vid for vid in unique_ids if vid not in existing_ids]
        already_present = len(unique_ids) - len(missing_ids)
        log.info(f"  Déjà présents : {already_present} / {len(unique_ids)}")

    if not missing_ids:
        log.info("  Tous les titres sont déjà présents dans la playlist.")
        return 0

    log.info(f"  Ajout de {len(missing_ids)} titre(s)...")

    batches = list(_chunks(missing_ids, BATCH_SIZE))
    added = 0
    failed_ids: list[str] = []

    for i, batch in enumerate(batches, start=1):
        n = _add_batch_with_retry(yt, playlist_id, batch, i, len(batches))
        if n > 0:
            added += n
        else:
            failed_ids.extend(batch)
        time.sleep(BATCH_DELAY)

    if failed_ids:
        log.info("-" * 50)
        added += _retry_individually(yt, playlist_id, failed_ids)

    return added