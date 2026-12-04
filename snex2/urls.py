"""snex2 URL Configuration

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/2.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.urls import path
from django.conf import settings

from django.urls import include
from custom_code.views import *
from custom_code.api_views import SNExDataProductViewSet, SNExPhotometryViewSet, SNExReducedDatumViewSet, SNExTargetViewSet
from rest_framework.routers import DefaultRouter
from custom_code.dash_apps import lightcurve, spectra, spectra_individual
from gw.views import *

api_router = DefaultRouter()
api_router.register(r'targets', SNExTargetViewSet, basename='targets')
api_router.register(r'reduceddatums', SNExReducedDatumViewSet, basename='reduceddatums')
api_router.register(r'photometry', SNExPhotometryViewSet, basename='photometry')
api_router.register(r'dataproducts', SNExDataProductViewSet, basename='dataproducts')
urlpatterns = [
    path('users/<int:pk>/approve/', SNExUserApprovalView.as_view(), name='user-approve'),
    path('api/', include(api_router.urls)),
    path('targets/', TargetListView.as_view(), name='list'),
    path('targets/create/', CustomTargetCreateView.as_view()),
    path('tns/<int:pk>/classify', SNExTNSClassifySubmitView.as_view()),
    path('targets/merge/<int:pk1>/<int:pk2>', SNExTargetMergeView.as_view()),
    path('targets/<int:pk>/delete/', SNExTargetDeleteView.as_view()),
    path('dataproducts/data/<int:pk>/delete/', SNExDataProductDeleteView.as_view()),
    path('observations/<int:pk>/cancel/', observation_record_disabled_view),
    path('observations/<int:pk>/update/', observation_record_disabled_view),
    path('', include('tom_common.urls')),
    path('view_object/', view_object_view, name='view-object'),
    path('redirect/', target_redirect_view, name='redirect'),
    path('add_tag/', add_tag_view, name='add_tag'),
    path('save_target_tag/', save_target_tag_view, name='save_target_tag'),
    path('targetlist_collapse/', targetlist_collapse_view, name='targetlist_collapse'),
    path('create-target/', CustomTargetCreateView.as_view(), name='create-target'),
    path('custom-data-upload/', CustomDataProductUploadView.as_view(), name='custom-data-upload'),
    path('save_dataproduct_groups/', save_dataproduct_groups_view, name='save_dataproduct_groups'),
    path('set-target-standard/', set_target_standard_view, name='set-target-standard'),
    path('change-target-known-to/', change_target_known_to_view, name='change-target-known-to'),
    path('change-interest/', change_interest_view, name='change-interest'),
    path('name-search/', search_name_view, name='name-search'),
    path('add-target-to-group/', add_target_to_group_view, name='add-target-to-group'),
    path('remove-target-from-group/', remove_target_from_group_view, name='remove-target-from-group'),
    path('change-observing-priority/', change_observing_priority_view, name='change-observing-priority'),
    path('make-tns-request/', make_tns_request_view, name='make-tns-request'),
    path('targets/<int:pk>/update-from-tns/', update_from_tns_view, name='update-from-tns'),
    path('targets/resolve-tns/', resolve_tns_view, name='resolve-tns'),
    path('targets/<int:pk>/tess/', tess_sectors_view, name='tess-sectors'),
    path('fit-lightcurve/', fit_lightcurve_view, name='fit-lightcurve'),
    path('save-lightcurve-params/', save_lightcurve_params_view, name='save-lightcurve-params'),
    path('scheduling/', CustomObservationListView.as_view(), name='scheduling'),
    path('submit/<str:facility>/', CustomObservationCreateView.as_view(), name='submit-lco-obs'),
    path('query-ztf-observations/', query_ztf_observations_view, name='query-ztf-observations'),
    path('targets/<int:pk>/tab/details/', load_details_tab_view, name='load-details-tab'),
    path('targets/<int:pk>/tab/observations/', load_observations_tab_view, name='load-observations-tab'),
    path('targets/<int:pk>/tab/manage-data/', load_manage_data_tab_view, name='load-manage-data-tab'),
    path('targets/<int:pk>/tab/upload-data/', load_upload_data_tab_view, name='load-upload-data-tab'),
    path('targets/<int:pk>/tab/manage-photometry/', load_manage_photometry_view, name='load-manage-photometry'),
    path('targets/<int:pk>/tab/manage-standards/', load_manage_standards_view, name='load-manage-standards'),
    path('targets/<int:pk>/tab/observing-runs/', load_observing_runs_tab_view, name='load-observing-runs-tab'),
    path('targets/<int:pk>/tab/images/', load_images_tab_view, name='load-images-tab'),
    path('targets/<int:pk>/tab/photometry/', load_photometry_tab_view, name='load-photometry-tab'),
    path('targets/<int:pk>/tab/spectroscopy/', load_spectroscopy_tab_view, name='load-spectroscopy-tab'),
    path('targets/<int:pk>/plot/lightcurve/', load_dash_lightcurve_view, name='load-dash-lightcurve'),
    path('targets/<int:pk>/plot/spectra/', load_spectra_plot_view, name='load-spectra-plot'),
    path('targets/<int:pk>/plot/thumbnail/', load_thumbnail_view, name='load-thumbnail'),
    path('targets/<int:pk>/plot/airmass/', load_airmass_plot_view, name='load-airmass-plot'),
    path('targets/<int:pk>/spectrum/<int:spectrum_id>/', load_single_spectrum_view, name='load-single-spectrum'),
    path('targets/<int:pk>/spectrum/<int:spectrum_id>/delete/', delete_spectrum_version_view, name='delete-spectrum-version'),
    path('targets/<int:pk>/spectrum/<int:spectrum_id>/final/', mark_spectrum_final_view, name='mark-spectrum-final'),
    path('targets/<int:pk>/photometry/<int:datum_id>/delete/', delete_photometry_view, name='delete-photometry'),
    path('targets/<int:pk>/spectrum/<int:spectrum_id>/download/<str:file_format>/', download_spectrum_view, name='download-spectrum'),
    path('targets/<int:pk>/spectrum/<int:spectrum_id>/interactive/', load_spectrum_interactive_view, name='load-spectrum-interactive'),
    path('targets/<int:pk>/spectrum/<int:spectrum_id>/data/', spectrum_data_view, name='spectrum-data'),
    path('make-thumbnail/', make_thumbnail_view, name='make-thumbnail'),
    path('download-fits/', download_fits_view, name='download-fits'),
    path('targets/<int:pk>/photometry/frames/', download_photometry_frames_view, name='download-photometry-frames'),
    path('spectra/raw-download/', download_raw_spectra_view, name='download-raw-spectra'),
    path('spectra/download/', download_spectra_view, name='download-spectra'),
    path('targets/<int:pk>/photometry/standards/', photometry_standards_view, name='photometry-standards'),
    path('update-photometry-groups/', update_photometry_groups_view, name='update-photometry-groups'),
    path('interesting-targets/', InterestingTargetsView.as_view(), name='interesting-targets'),
    path('load-upcoming-reminders/', async_scheduling_page_view, name='load-upcoming-reminders'),
    path('save-comment/', save_comments_view, name='save-comment'),
    path('delete-comment/', delete_comment_view, name='delete-comment'),
    path('sync-targetextra/', sync_targetextra_view, name='sync_targetextra'),
    path('scheduling/<str:key>/', ObservationListExtrasView.as_view(), name='observation-list'),
    path('nonlocalizedevents/<int:id>/galaxies/', GWFollowupGalaxyListView.as_view(), name='nonlocalizedevents-galaxies'),
    path('submit-gw-obs/', submit_galaxy_observations_view, name='submit-gw-obs'),
    path('cancel-gw-obs/', cancel_galaxy_observations_view, name='cancel-gw-obs'),
    path('gw-galaxy-triplet/<int:pk>/', galaxy_triplet_view, name='gw-galaxy-triplet'),
    path('gw-galaxy-observation-rows/<int:pk>/', galaxy_observation_rows_view, name='gw-galaxy-observation-rows'),
    path('gw-galaxy-visibility/<int:pk>/', galaxy_visibility_view, name='gw-galaxy-visibility'),
    path('gw-galaxy-image-status/<int:pk>/', galaxy_image_status_view, name='gw-galaxy-image-status'),
    path('api/gwgalaxies/<int:pk>/', GWGalaxyEventAPIView.as_view(), name='api-gw-galaxy-event'),
    path('gw-ingest-event/', ingest_gw_event_view, name='ingest-gw-event'),
    path('gw-delete-event/<int:pk>/', delete_gw_event_view, name='delete-gw-event'),
    path('floyds-inbox/', FloydsInboxView.as_view(), name='floyds-inbox'),
    path('nonlocalizedevents/sequence/<int:id>/obs/', EventSequenceGalaxiesImagesView.as_view(), name='nonlocalizedevents-sequence-images'),
    path('snex2/', include('custom_code.urls')),
    path('django_plotly_dash/', include('django_plotly_dash.urls')),
]

if settings.DEBUG:
    urlpatterns.append(path('__debug__/', include('debug_toolbar.urls')))
