from django.contrib import messages
from django.conf import settings
from django.http import FileResponse, Http404, HttpResponse, HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST
from django.db import transaction
from django.db.models import F, Max, Q
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.models import Group
from django.views.generic import ListView
from guardian.shortcuts import assign_perm
import json
import os
from datetime import datetime, timedelta, timezone
import requests
from astropy.time import Time
from astropy.coordinates import SkyCoord
from tom_nonlocalizedevents.models import EventSequence, NonLocalizedEvent
from tom_nonlocalizedevents.services.gracedb import GraceDBClient, ingest_event_from_gracedb
from gw.gw_event_handler import generate_galaxy_list
from gw.templatetags.gw_tags import has_gw_permissions, has_images
from custom_code.templatetags.custom_code_tags import airmass_collapse
from gw.models import GWFollowupGalaxy
from gw.treasure_map_utils import build_tm_pointings, submit_tm_pointings
from gw.forms import GWGalaxyObservationForm
from tom_common.hooks import run_hook
from tom_targets.models import Target
from tom_observations.facility import get_service_class
from tom_observations.models import ObservationRecord, ObservationGroup, DynamicCadence
from tom_dataproducts.models import DataProduct, PhotometryReducedDatum
from custom_code.thumbnails import cached_frame
from rest_framework.exceptions import NotFound
from rest_framework.response import Response
from rest_framework.views import APIView
from custom_code.utils import format_form_errors, unsubtracted_q
import logging

logger = logging.getLogger(__name__)

GALAXY_OBSERVATION_SORTS = {
    'rank': 'Galaxy score',
    'recent': 'Newest subtraction',
    'observed': 'Latest observation',
    'brightest': 'Brightest source',
}
GALAXY_OBSERVATION_PAGE_SIZES = (5, 10, 30, 60)


class GWFollowupGalaxyListView(LoginRequiredMixin, ListView):

    template_name = 'gw/galaxy_list.html'
    paginate_by = 30
    model = GWFollowupGalaxy
    context_object_name = 'galaxies'

    def get_queryset(self):
        sequence = EventSequence.objects.get(id=self.kwargs['id'])
        loc = sequence.localization
        galaxies = GWFollowupGalaxy.objects.filter(eventlocalization=loc)
        galaxies = galaxies.annotate(name=F("id"))
        galaxies = galaxies.order_by('-score')

        return galaxies

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        context['sequence'] = EventSequence.objects.get(id=self.kwargs['id'])
        context['superevent_id'] = EventSequence.objects.get(id=self.kwargs['id']).nonlocalizedevent.event_id
        context['galaxy_count'] = len(self.get_queryset())
        context['obs_form'] = GWGalaxyObservationForm()
        return context


class EventSequenceGalaxiesImagesView(LoginRequiredMixin, ListView):

    template_name = 'gw/galaxy_observations.html'
    partial_template_name = 'gw/partials/galaxy_observation_table.html'
    paginate_by = 5
    model = GWFollowupGalaxy
    context_object_name = 'galaxies'

    def get_queryset(self):
        sequence = EventSequence.objects.get(id=self.kwargs['id'])
        galaxies = list(GWFollowupGalaxy.objects.filter(eventlocalization=sequence.localization).annotate(name=F('id')))
        by_id = {galaxy.id: galaxy for galaxy in galaxies}
        by_name = {galaxy.catalog_objname: galaxy for galaxy in galaxies}
        galaxy_of_target = {}
        for target in Target.objects.filter(Q(gwfollowupgalaxy_id__in=list(by_id)) | Q(name__in=list(by_name))):
            galaxy = by_id.get(int(target.gwfollowupgalaxy_id)) if target.gwfollowupgalaxy_id is not None else None
            galaxy = galaxy or by_name.get(target.name)
            if galaxy:
                galaxy_of_target[target.id] = galaxy

        observed = {}
        for row in PhotometryReducedDatum.objects.filter(target_id__in=list(galaxy_of_target), value__has_key='basename').filter(
                unsubtracted_q()).values('target_id').annotate(latest=Max('timestamp')):
            galaxy_id = galaxy_of_target[row['target_id']].id
            observed[galaxy_id] = max(observed.get(galaxy_id, row['latest']), row['latest'])

        recent = {}
        brightest = {}
        for product in DataProduct.objects.filter(target_id__in=list(galaxy_of_target), data_product_type='difference_image',
                                                  data__endswith='.png'):
            galaxy_id = galaxy_of_target[product.target_id].id
            recent[galaxy_id] = max(recent.get(galaxy_id, product.modified), product.modified)
            try:
                candidates = json.loads(product.extra_data).get('candidates') or [] if product.extra_data else []
            except ValueError:
                candidates = []
            mags = [candidate['mag'] for candidate in candidates if candidate.get('mag') is not None]
            if mags:
                brightest[galaxy_id] = min(brightest.get(galaxy_id, min(mags)), min(mags))

        galaxies = [galaxy for galaxy in galaxies if galaxy.id in observed]
        sort = self.request.GET.get('sort')
        if sort == 'recent':
            galaxies.sort(key=lambda galaxy: recent.get(galaxy.id) or datetime.min.replace(tzinfo=timezone.utc), reverse=True)
        elif sort == 'observed':
            galaxies.sort(key=lambda galaxy: observed[galaxy.id], reverse=True)
        elif sort == 'brightest':
            galaxies.sort(key=lambda galaxy: brightest.get(galaxy.id, float('inf')))
        else:
            galaxies.sort(key=lambda galaxy: -galaxy.score)
        return galaxies

    def get_paginate_by(self, queryset):
        per_page = self.request.GET.get('per_page', '')
        return int(per_page) if per_page.isdigit() and int(per_page) in GALAXY_OBSERVATION_PAGE_SIZES else self.paginate_by

    def get_template_names(self):
        if getattr(self.request, 'htmx', False):
            return [self.partial_template_name]
        return [self.template_name]

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        sequence = EventSequence.objects.get(id=self.kwargs['id'])
        context['sequence'] = sequence
        context['galaxy_count'] = len(self.object_list)
        context['superevent_id'] = sequence.nonlocalizedevent.event_id
        context['superevent_index'] = sequence.nonlocalizedevent.id
        context['sort'] = self.request.GET.get('sort') if self.request.GET.get('sort') in GALAXY_OBSERVATION_SORTS else 'rank'
        context['sorts'] = GALAXY_OBSERVATION_SORTS
        context['per_page'] = self.get_paginate_by(self.object_list)
        context['page_sizes'] = GALAXY_OBSERVATION_PAGE_SIZES
        return context


def galaxy_images(galaxy):
    images = []
    photometry = PhotometryReducedDatum.objects.filter(
        target__in=Target.objects.filter(Q(gwfollowupgalaxy_id=galaxy.id) | Q(name=galaxy.catalog_objname)),
        value__has_key='basename')
    subtractions = {}
    for datum in photometry.filter(value__background_subtracted=True).order_by('-id'):
        product_id = os.path.basename(datum.value.get('difference_image') or '').split('.fits')[0]
        triplet = product_id and DataProduct.objects.filter(
            product_id=product_id, data_product_type='difference_image', data__endswith='.png').first()
        current = subtractions.get(datum.value['basename'])
        if current is None or (triplet and not current[1]):
            subtractions[datum.value['basename']] = (datum, triplet)
    for datum in photometry.filter(unsubtracted_q()).order_by('timestamp'):
        subtraction, triplet = subtractions.get(datum.value['basename'], (None, None))
        image = {
            'obsdate': datum.timestamp,
            'filter': datum.bandpass,
            'exposure_time': datum.exposure_time,
            'telescope': datum.telescope,
            'instrument': datum.instrument,
            'template_source': subtraction.value.get('template_source') if subtraction else None,
            'limit': subtraction.limit if subtraction else None,
        }
        if triplet:
            try:
                extra = json.loads(triplet.extra_data) if triplet.extra_data else {}
            except ValueError:
                extra = {}
            candidates = extra.get('candidates') or []
            panel_width = extra.get('panel_width')
            for number, candidate in enumerate(candidates, start=1):
                candidate['number'] = number
                candidate['offset'] = round(float(SkyCoord(candidate['ra'], candidate['dec'], unit='deg').separation(
                    SkyCoord(galaxy.ra, galaxy.dec, unit='deg')).arcsec), 1)
                if panel_width:
                    candidate['markers'] = [{'left': 100. * (left + candidate['x'] * panel_width), 'top': 100. * candidate['y']}
                                            for left in extra.get('panel_left', [])]
            image.update(triplet_id=triplet.id, coverage=extra.get('coverage'), badness=extra.get('badness'),
                         size_arcmin=extra.get('size_arcmin'), candidates=candidates,
                         poor=extra.get('coverage') is not None and (extra.get('coverage') < 0.5 or extra.get('badness') is None))
            images.append(image)
            continue
        try:
            filenames = [cached_frame(datum.value['basename'])]
        except OSError:
            continue
        for key in ('template_image', 'difference_image'):
            if not subtraction or not subtraction.value.get(key):
                continue
            product = DataProduct.objects.filter(
                product_id=os.path.basename(subtraction.value[key]).split('.fits')[0], data_product_type=key).first()
            if product and product.data and os.path.isfile(product.data.path):
                filenames.append(product.data.path)
        image['filenames'] = filenames
        images.append(image)
    return images


@login_required
def galaxy_observation_rows_view(request, pk):
    if not has_gw_permissions(request.user):
        return HttpResponseForbidden()
    galaxy = get_object_or_404(GWFollowupGalaxy.objects.annotate(name=F('id')), pk=pk)
    return render(request, 'gw/partials/galaxy_observation_rows.html', {'galaxy': galaxy, 'images': galaxy_images(galaxy)})


@login_required
def galaxy_visibility_view(request, pk):
    galaxy = get_object_or_404(GWFollowupGalaxy, pk=pk)
    return render(request, 'custom_code/airmass_collapse.html', airmass_collapse(galaxy))


@login_required
def galaxy_image_status_view(request, pk):
    galaxy = get_object_or_404(GWFollowupGalaxy, pk=pk)
    return HttpResponse('Images Have Been Taken' if has_images(galaxy, request.user) else 'No Images Yet')


@login_required
@require_POST
def delete_gw_event_view(request, pk):
    if not has_gw_permissions(request.user):
        return HttpResponseForbidden()
    event = get_object_or_404(NonLocalizedEvent, pk=pk)
    event_id = event.event_id
    event.delete()
    messages.success(request, 'Deleted {} and its localizations, updates and galaxy lists'.format(event_id))
    return redirect('nonlocalizedevents:index')


@login_required
def galaxy_triplet_view(request, pk):
    if not has_gw_permissions(request.user):
        return HttpResponseForbidden()
    product = DataProduct.objects.filter(pk=pk, data_product_type='difference_image', data__endswith='.png').first()
    if not product or not os.path.isfile(product.data.path):
        raise Http404
    return FileResponse(open(product.data.path, 'rb'), content_type='image/png')


@login_required
def submit_galaxy_observations_view(request):

    ### Get list of GWFollowupGalaxy ids from the request and create Targets
    galaxy_ids = json.loads(request.GET['galaxy_ids'])['galaxy_ids']
    galaxies = GWFollowupGalaxy.objects.filter(id__in=galaxy_ids)

    try:
        failed_obs = []
        all_pointings = []
        for galaxy in galaxies:
            with transaction.atomic():
                newtarget, created = Target.objects.get_or_create(
                        name=galaxy.catalog_objname,
                        #ra=galaxy.ra,
                        #dec=galaxy.dec,
                        type='SIDEREAL'
                )

                if created:
                    newtarget.ra = galaxy.ra
                    newtarget.dec = galaxy.dec
                    newtarget.gwfollowupgalaxy_id = galaxy.id
                    newtarget.save()
                    gw = Group.objects.get(name='GWO4')
                    assign_perm('custom_code.view_target', gw, newtarget)
                    assign_perm('custom_code.change_target', gw, newtarget)
                    assign_perm('custom_code.delete_target', gw, newtarget)

                ### Create and submit the observation requests
                form_data = {'name': newtarget.name,
                             'target_id': newtarget.id,
                             'facility': 'LCO',
                             'observation_type': 'IMAGING'
                }

                observing_parameters = {}
                observing_parameters['ipp_value'] = float(request.GET['ipp_value'])
                observing_parameters['max_airmass'] = 2.0 #TODO: Add form field for this?
                observing_parameters['cadence_strategy'] = 'SnexRetryFailedObservationsStrategy'
                observing_parameters['cadence_frequency'] = 24 #TODO: This is from SNEx1, change?
                observing_parameters['cadence_frequency_days'] = 1.0 #TODO: This is from SNEx1, change?
                observing_parameters['reminder'] = 1.0
                observing_parameters['facility'] = 'LCO'
                observing_parameters['name'] = newtarget.name
                observing_parameters['target_id'] = newtarget.id
                observing_parameters['delay_start'] = False
                observing_parameters['instrument_type'] = request.GET['instrument_type']
                observing_parameters['observation_type'] = 'IMAGING'
                observing_parameters['observation_mode'] = request.GET['observation_mode']
                observing_parameters['site'] = 'any'
                observing_parameters['min_lunar_distance'] = 20.0
                observing_parameters['proposal'] = request.GET.get('proposal') or settings.GW_PROPOSAL

                now = datetime.utcnow()
                observing_parameters['start'] = datetime.strftime(now, '%Y-%m-%dT%H:%M:%S')
                if 'RAPID' in request.GET['observation_mode'] or 'CRITICAL'in request.GET['observation_mode']:
                    observing_parameters['end'] = datetime.strftime(now + timedelta(days=1), '%Y-%m-%dT%H:%M:%S')
                else:
                    observing_parameters['end'] = datetime.strftime(now + timedelta(days=float(request.GET['epochs'])), '%Y-%m-%dT%H:%M:%S') #TODO: Check if this is actually what we want

                cadence = {'cadence_strategy': observing_parameters['cadence_strategy'],
                           'cadence_frequency': observing_parameters['cadence_frequency']
                }

                filters = request.GET['filters'].split(',')
                for f in filters:
                    if f in ['g', 'r', 'i']:
                        f += 'p'
                    elif f == 'z':
                        f += 's'
                    observing_parameters[f] = [float(request.GET['exposure_time']), int(request.GET['exposures_per_epoch']), 1]

                form_data['cadence'] = cadence
                form_data['observing_parameters'] = observing_parameters

                facility = get_service_class('LCO')()
                form = facility.get_form(form_data['observation_type'])(observing_parameters)
                if form.is_valid():
                    observation_errors = facility.validate_observation(form.observation_payload())

                    if observation_errors:
                        logger.error(msg=f'Unable to submit observation for {newtarget.name}: {observation_errors}')
                        failed_obs.append(newtarget.name)
                        continue
                        #response_data = {'failure': 'Unable to submit observation for {}'.format(newtarget.name)}

                else:
                    logger.error(msg=f'Unable to submit observation for {newtarget.name}: {format_form_errors(form.errors)}')
                    failed_obs.append(newtarget.name)
                    continue
                    #response_data = {'failure': 'Unable to submit observation'}

                try:
                    observation_ids = facility.submit_observation(form.observation_payload())
                except Exception as e:
                    logger.error(msg=f'Unable to submit observation for {newtarget.name}: {e}')
                    failed_obs.append(newtarget.name)
                    continue

                new_observations = []
                for observation_id in observation_ids:
                    record = ObservationRecord.objects.create(
                        target=newtarget,
                        facility=facility.name,
                        parameters=form.serialize_parameters(),
                        observation_id=observation_id
                    )
                    record.parameters['start_user'] = request.user.username
                    record.save()
                    new_observations.append(record)
        
                if len(new_observations) > 1 or form_data.get('cadence'):
                    observation_group = ObservationGroup.objects.create(name=form_data['name'])
                    observation_group.observation_records.add(*new_observations)
                    assign_perm('tom_observations.view_observationgroup', request.user, observation_group)
                    assign_perm('tom_observations.change_observationgroup', request.user, observation_group)
                    assign_perm('tom_observations.delete_observationgroup', request.user, observation_group)

                    if form_data.get('cadence'):
                        DynamicCadence.objects.create(
                            observation_group=observation_group,
                            cadence_strategy=cadence.get('cadence_strategy'),
                            cadence_parameters={'cadence_frequency': cadence.get('cadence_frequency')},
                            active=True
                        )

                groups = Group.objects.filter(name='GWO4')
                for record in new_observations:
                    assign_perm('tom_observations.view_observationrecord', groups, record)
                    assign_perm('tom_observations.change_observationrecord', groups, record)
                    assign_perm('tom_observations.delete_observationrecord', groups, record)

                if request.GET.get('submit_to_treasuremap'):
                    try:
                        all_pointings += build_tm_pointings(newtarget, observing_parameters)
                    except Exception as e:
                        logger.error(f'Building Treasure Map pointings failed for {newtarget.name}: {e}')

        if not failed_obs:
            failed_obs_str = 'All observations submitted successfully'
        else:
            failed_obs_str = 'Observations failed to submit for the following galaxies: ' + ','.join(failed_obs)

        if request.GET.get('submit_to_treasuremap'):
            sequence = galaxies.first().eventlocalization.sequences.first()
            if all_pointings and submit_tm_pointings(sequence, all_pointings):
                failed_obs_str += f'\n{len(all_pointings)} planned pointings submitted to Treasure Map'
            else:
                failed_obs_str += '\nSubmitting pointings to Treasure Map failed'
        response_data = {'success': 'Submitted',
                         'failed_obs': failed_obs_str}

    except Exception as e:
        logger.error('Creating galaxy Target objects and scheduling observations failed with error: {}'.format(e))
        response_data = {'failure': 'Creating galaxy Target objects and scheduling observations failed'}

    return HttpResponse(json.dumps(response_data), content_type='application/json')


@login_required
def cancel_galaxy_observations_view(request):

    ### Get list of GWFollowupGalaxy ids from the request and create Targets
    try:
        galaxy_ids = json.loads(request.GET['galaxy_ids'])
        with transaction.atomic():
            run_hook('cancel_gw_obs', galaxy_ids=galaxy_ids)

        response_data = {'success': 'Canceled'}

    except Exception as e:
        logger.error('Canceling follow-up observations failed with error: {}'.format(e))
        response_data = {'failure': 'Could not cancel follow-up observations for these galaxies'}

    return HttpResponse(json.dumps(response_data), content_type='application/json')


class GWGalaxyEventAPIView(APIView):

    def get(self, request, pk):
        galaxy = GWFollowupGalaxy.objects.select_related('eventlocalization__nonlocalizedevent').filter(pk=pk).first()
        if not galaxy:
            raise NotFound('GW follow-up galaxy {} not found'.format(pk))
        event = galaxy.eventlocalization.nonlocalizedevent
        times = sorted(sequence.details['time'] for sequence in event.sequences.all()
                       if isinstance(sequence.details, dict) and sequence.details.get('time'))
        return Response({'id': galaxy.id, 'event_id': event.event_id, 'event_time': times[0] if times else None})


@login_required
@require_POST
def ingest_gw_event_view(request):
    if not has_gw_permissions(request.user):
        return HttpResponseForbidden()

    query = request.POST.get('query', '').strip()
    if not query:
        messages.error(request, 'Enter a GraceDB superevent ID')
        return redirect('nonlocalizedevents:index')

    if NonLocalizedEvent.objects.filter(event_id__iexact=query).exists():
        messages.info(request, '{} is already in SNEx'.format(query))
        return redirect(reverse('nonlocalizedevents:index') + '?query=' + query)

    try:
        superevent = GraceDBClient()._get('superevents/{}/'.format(query))
    except requests.RequestException:
        messages.error(request, 'Could not find {} in GraceDB'.format(query))
        return redirect('nonlocalizedevents:index')

    event_id = superevent['superevent_id']
    success_count, errors = ingest_event_from_gracedb(event_id)
    for error in errors:
        messages.warning(request, error)

    event = NonLocalizedEvent.objects.filter(event_id=event_id).first()
    if event is None:
        messages.error(request, 'Could not ingest {}'.format(event_id))
        return redirect('nonlocalizedevents:index')

    if superevent.get('t_0'):
        event_time = Time(float(superevent['t_0']), format='gps').utc.isot + 'Z'
        for sequence in event.sequences.all():
            details = sequence.details or {}
            if not details.get('time'):
                details['time'] = event_time
                sequence.details = details
                sequence.save(update_fields=['details'])

    sequence = event.sequences.filter(localization__isnull=False).order_by('-sequence_id').first()
    if sequence and not GWFollowupGalaxy.objects.filter(eventlocalization=sequence.localization).exists():
        try:
            response = requests.get(sequence.localization.skymap_url, timeout=120)
            response.raise_for_status()
            generate_galaxy_list(sequence.localization, response.content)
        except requests.RequestException as e:
            messages.warning(request, 'Could not download the skymap for {}: {}'.format(event_id, e))

    galaxies = GWFollowupGalaxy.objects.filter(eventlocalization__nonlocalizedevent=event).count()
    messages.success(request, 'Ingested {} ({} skymaps, {} galaxies)'.format(event_id, success_count, galaxies))
    return redirect('nonlocalizedevents:index')
