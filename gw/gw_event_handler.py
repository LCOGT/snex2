import base64
import logging
import os
import tempfile
import traceback
from datetime import timedelta

from django.conf import settings
from django.utils import timezone

from tom_nonlocalizedevents.alertstream_handlers.igwn_event_handler import handle_igwn_message
from tom_nonlocalizedevents.models import NonLocalizedEvent
from gw.find_galaxies import generate_galaxy_list
from gw.models import GWFollowupGalaxy
from tom_common.hooks import run_hook

logger = logging.getLogger(__name__)


def prune_test_events():
    deleted, _ = NonLocalizedEvent.objects.filter(
        event_id__startswith='M', created__lt=timezone.now() - timedelta(days=1)).delete()
    if deleted:
        logger.info('Deleted {} objects belonging to test events older than one day'.format(deleted))


def generate_galaxy_list(localization, skymap_bytes=None):
    skymap_filepath = None
    try:
        if skymap_bytes:
            with tempfile.NamedTemporaryFile(suffix='.multiorder.fits', delete=False) as f:
                f.write(skymap_bytes)
            skymap_filepath = f.name
        generate_galaxy_list(localization, skymap_filepath=skymap_filepath)
    except Exception as e:
        logger.error('Could not generate galaxy list with exception {}'.format(e))
        logger.error(traceback.format_exc())
    finally:
        if skymap_filepath:
            os.remove(skymap_filepath)


def handle_igwn_message_with_galaxies(message, metadata):

    if getattr(settings, 'SAVE_TEST_ALERTS', False):
        prune_test_events()

    alert = message.content[0] if isinstance(message.content, (list, tuple)) else message.content
    skymap_bytes = (alert.get('event') or {}).get('skymap')
    if isinstance(skymap_bytes, str):
        skymap_bytes = base64.b64decode(skymap_bytes)

    nonlocalizedevent, event_sequence = handle_igwn_message(message, metadata)
    if nonlocalizedevent is None:
        return None, None

    if event_sequence is None:
        for sequence in nonlocalizedevent.sequences.all():
            run_hook('cancel_gw_obs', galaxy_ids=[], sequence_id=sequence.id)
        return nonlocalizedevent, None

    localization = event_sequence.localization
    if localization is None or GWFollowupGalaxy.objects.filter(eventlocalization=localization).exists():
        return nonlocalizedevent, event_sequence
    try:
        generate_galaxy_list(localization)
    except Exception as e:
        logger.error('Could not generate galaxy list with exception {}'.format(e))
        logger.error(traceback.format_exc())

    return nonlocalizedevent, event_sequence
