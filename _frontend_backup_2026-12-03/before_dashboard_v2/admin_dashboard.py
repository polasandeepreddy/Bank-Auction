"""Figures and shortcuts for the admin home page."""
from datetime import timedelta

from django import template
from django.db.models import Q
from django.urls import reverse
from django.utils import timezone

from ..models import Bank, Category, GoldAuction, Property

register = template.Library()

# A listing is "incomplete" when buyers would see a blank photo or "NA".
MISSING_DETAILS = (
    (Q(Image='') | Q(Image__isnull=True)) & (Q(thumbnail='') | Q(thumbnail__isnull=True))
    | Q(Pin_code='') | Q(Carpet_area='') | Q(Possession_type='') | Q(Action_type='')
)


@register.simple_tag(takes_context=True)
def admin_dashboard(context):
    """Only returns the sections the signed-in staff member is allowed to see."""
    user = context['request'].user
    now = timezone.now()
    data = {'cards': [], 'actions': [], 'ending': [], 'show_properties': False}

    def allowed(action, model):
        return user.has_perm(f'propertyapp.{action}_{model}')

    for model, label, icon in (('property', 'Add property', '🏠'), ('goldauction', 'Add gold auction', '🪙'),
                               ('bank', 'Add bank', '🏦'), ('category', 'Add property type', '🏷️')):
        if allowed('add', model):
            data['actions'].append({'label': label, 'icon': icon,
                                    'url': reverse(f'admin:propertyapp_{model}_add')})

    if allowed('view', 'property') or allowed('change', 'property'):
        url = reverse('admin:propertyapp_property_changelist')
        everything = Property.objects.all()
        live = everything.filter(Auction_start_date__lte=now, Auction_end_date__gte=now)
        data['show_properties'] = True
        data['cards'] += [
            {'label': 'All properties', 'value': everything.count(), 'url': url},
            {'label': 'Live now', 'value': live.count(), 'url': url + '?auction=live', 'tone': 'live'},
            {'label': 'Upcoming', 'value': everything.filter(Auction_start_date__gt=now).count(),
             'url': url + '?auction=upcoming', 'tone': 'upcoming'},
            {'label': 'Closed', 'value': everything.filter(Auction_end_date__lt=now).count(),
             'url': url + '?auction=closed'},
            {'label': 'Missing details', 'value': everything.filter(MISSING_DETAILS).count(),
             'url': url + '?details=missing', 'tone': 'warn'},
        ]
        data['ending'] = (everything.select_related('Bank')
                          .filter(Auction_end_date__gte=now, Auction_end_date__lte=now + timedelta(days=7))
                          .order_by('Auction_end_date')[:8])

    for model, cls, label in (('goldauction', GoldAuction, 'Gold auctions'),
                              ('bank', Bank, 'Banks'), ('category', Category, 'Property types')):
        if allowed('view', model) or allowed('change', model):
            data['cards'].append({'label': label, 'value': cls.objects.count(),
                                  'url': reverse(f'admin:propertyapp_{model}_changelist')})
    return data
