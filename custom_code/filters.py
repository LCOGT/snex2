from custom_code.models import TNSTarget
from tom_dataproducts.models import PhotometryReducedDatum
from tom_targets.filters import TargetFilterSet
import django_filters
from django.db.models import Q
from astropy.time import Time
from datetime import datetime
from django import forms
from crispy_forms.helper import FormHelper
from crispy_forms.layout import Submit, Layout, Div
from crispy_forms.bootstrap import PrependedAppendedText, PrependedText

class SNExPhotometryFilter(django_filters.rest_framework.FilterSet):
    basename = django_filters.CharFilter(field_name='value__basename')

    class Meta:
        model = PhotometryReducedDatum
        fields = ['target__id', 'source_name', 'bandpass', 'reduction_version']


class SNExTargetFilterSet(TargetFilterSet):
    modified_after = django_filters.IsoDateTimeFilter(field_name='modified', lookup_expr='gt')


class TNSTargetForm(forms.Form): 
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.add_input(Submit('submit', 'Filter'))
        self.helper.layout = Layout(
            Div(
                Div(PrependedText('name', 'Name like'), css_class='col-md-4'),
                Div(PrependedText('source_group', 'Discovered by'), css_class='col-md-4'),
                Div('in_tess', css_class='col-md-4'),
                css_class='row g-2'
            ),
            Div(
                Div(PrependedText('disc_mag', 'Discovery mag brighter than',
                    placeholder='19', style='color: black;'), css_class='col-md-6'),
                Div(PrependedAppendedText('lnd_jd', 'Last non-detection within the last',
                    'days', placeholder='5', style='color: black;'), css_class='col-md-6'),
                css_class='row g-2'
            ),
        )

class TNSTargetFilter(django_filters.FilterSet):
    TESS_choices = [
        ('y', 'Yes'),
        ('n', 'No')
    ]
    name = django_filters.CharFilter(field_name='name',lookup_expr='icontains',
        label='')    
    source_group = django_filters.CharFilter(field_name='source_group',lookup_expr='icontains',
        label='')
    lnd_jd = django_filters.NumberFilter(field_name='lnd_jd', initial=5, method='filter_lnd_jd',
        label='')
    disc_mag = django_filters.NumberFilter(field_name='disc_mag', initial=19, lookup_expr='lt',
        label='', help_text='LCO spectroscopy limit: 18.5')
    in_tess = django_filters.ChoiceFilter(field_name='TESS_sectors', method='filter_TESS',
        label='', choices=TESS_choices, empty_label='In TESS?')

    def filter_lnd_jd(self, queryset, name, value):
        jd_now = Time(datetime.utcnow()).jd
        return queryset.filter(
            Q(lnd_jd__gt=jd_now-float(value))
        )

    def filter_TESS(self, queryset, name, value):
        in_tess = Q(TESS_sectors__isnull=False) & ~Q(TESS_sectors='')
        return queryset.filter(in_tess) if value == 'y' else queryset.exclude(in_tess)

    class Meta:
        model = TNSTarget
        fields = []
        form = TNSTargetForm

