from django import forms
from django.conf import settings
from crispy_forms.layout import Layout, Div
from crispy_forms.helper import FormHelper
from custom_code.scheduling import get_proposal_choices


class GWGalaxyObservationForm(forms.Form):

    exposure_time = forms.IntegerField(min_value=1, label='Exposure time (s)', initial=300)
    epochs = forms.IntegerField(min_value=1, label='No. of Epochs', initial=5)
    exposures_per_epoch = forms.IntegerField(min_value=1, label='No. of Exposures per Epoch', initial=1)
    ipp_value = forms.FloatField(min_value=0.5, max_value=2.0, label='IPP', initial=1.0)
    observation_mode = forms.ChoiceField(choices=(('NORMAL', 'Normal'), ('RAPID_RESPONSE', 'Rapid-Response'), ('TIME_CRITICAL', 'Time-Critical')), label='Observation Mode', initial=('RAPID_RESPONSE', 'Rapid-Response'))
    filters = forms.CharField(initial='g,i', label='Filters')
    proposal = forms.ChoiceField(label='Proposal')
    submit_to_treasuremap = forms.BooleanField(required=False, initial=False, label='Submit planned pointings to Treasure Map')
    instrument_type = forms.ChoiceField(
            choices=(('0M4-SCICAM-QHY600', '0.4 meter QHY'), 
                     ('1M0-SCICAM-SINISTRO', '1.0 meter Sinistro'), 
                     ('2M0-SCICAM-MUSCAT', '2.0 meter Muscat')
            ), initial=('1M0-SCICAM-SINISTRO', '1.0 meter Sinistro'),
            label='Instrument'
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['proposal'].choices = get_proposal_choices('LCO', 'IMAGING', settings.GW_PROPOSAL)
        self.fields['proposal'].initial = settings.GW_PROPOSAL
        self.helper = FormHelper(self)
        self.helper.layout = Layout(
            self.layout(),
        )
        self.helper.form_id = 'obs-parameters-form'

    def layout(self):

        return Div(
            Div('exposure_time', 'epochs', 'exposures_per_epoch', 'filters', css_class='col-md-6'),
            Div('ipp_value', 'instrument_type', 'observation_mode', 'proposal', 'submit_to_treasuremap', css_class='col-md-6'),
        css_class='row g-2'
        )
