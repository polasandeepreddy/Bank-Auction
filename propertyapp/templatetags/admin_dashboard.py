"""Figures and shortcuts for the admin home page."""
from django import template
from django.conf import settings
from django.contrib.auth import get_user_model
from django.db.models import Count, Q
from django.urls import reverse
from django.utils import timezone

from .. import listing_cache
from ..models import Bank, Category, GoldAuction, Property

register = template.Library()

# A listing is "incomplete" when buyers would see a blank photo or "NA".
MISSING_DETAILS = (
    (Q(Image='') | Q(Image__isnull=True)) & (Q(thumbnail='') | Q(thumbnail__isnull=True))
    | Q(Pin_code='') | Q(Carpet_area='') | Q(Possession_type='') | Q(Action_type='')
)


def missing_fields(obj):
    """Names of the details buyers would not see on this property."""
    checks = [('photo', obj.card_image), ('PIN code', obj.Pin_code), ('carpet area', obj.Carpet_area),
              ('possession type', obj.Possession_type), ('type of action', obj.Action_type)]
    return [name for name, value in checks if not value]


@register.simple_tag(takes_context=True)
def admin_dashboard(context):
    """Only returns the sections the signed-in staff member is allowed to see."""
    user = context['request'].user
    now = timezone.now()
    hour = timezone.localtime(now).hour
    data = {
        'greeting': 'Good morning' if hour < 12 else 'Good afternoon' if hour < 17 else 'Good evening',
        'name': user.get_short_name() or user.get_username(),
        'today': now, 'show_properties': False, 'stats': [], 'actions': [], 'manage': [],
    }

    def switched_off(model):
        return model == 'goldauction' and not settings.SHOW_GOLD_AUCTION

    def can_see(model, app='propertyapp'):
        if switched_off(model):
            return False
        return user.has_perm(f'{app}.view_{model}') or user.has_perm(f'{app}.change_{model}')

    for model, label, icon in (('property', 'Add property', 'house-add'),
                               ('goldauction', 'Add gold auction', 'coin'),
                               ('bank', 'Add bank', 'bank'), ('category', 'Add property type', 'tag')):
        if user.has_perm(f'propertyapp.add_{model}') and not switched_off(model):
            data['actions'].append({'model': model, 'label': label, 'icon': icon,
                                    'url': reverse(f'admin:propertyapp_{model}_add')})
    data['add_property'] = next((a['url'] for a in data['actions'] if a['model'] == 'property'), '')

    figures = listing_cache.cached('dashboard', lambda: _figures(now), timeout=60)

    if can_see('property'):
        url = reverse('admin:propertyapp_property_changelist')
        total, live, upcoming, closed = (figures[name] for name in ('total', 'live', 'upcoming', 'closed'))

        data.update(
            show_properties=True, total=total, live=live, upcoming=upcoming, closed=closed,
            can_change=user.has_perm('propertyapp.change_property'), list_url=url,
            stats=[
                {'label': 'All properties', 'value': total, 'url': url, 'icon': 'buildings', 'tone': 'all'},
                {'label': 'Live now', 'value': live, 'url': url + '?auction=live', 'icon': 'broadcast', 'tone': 'live'},
                {'label': 'Upcoming', 'value': upcoming, 'url': url + '?auction=upcoming',
                 'icon': 'calendar-event', 'tone': 'upcoming'},
                {'label': 'Closed', 'value': closed, 'url': url + '?auction=closed',
                 'icon': 'check2-circle', 'tone': 'closed'},
            ],
            bar=[{'tone': tone, 'label': label, 'value': value, 'width': round(value * 100 / total, 2)}
                 for tone, label, value in (('live', 'Live', live), ('upcoming', 'Upcoming', upcoming),
                                            ('closed', 'Closed', closed)) if value],
            incomplete_total=figures['incomplete_total'], incomplete_url=url + '?details=missing',
            incomplete=[{'item': item, 'missing': missing_fields(item)} for item in figures['incomplete']],
            open_auctions=figures['open_auctions'],
            recent=figures['recent'],
        )

    for model, label, icon in (('goldauction', 'Gold auctions', 'coin'),
                               ('bank', 'Banks', 'bank'), ('category', 'Property types', 'tags')):
        if can_see(model):
            data['manage'].append({'label': label, 'icon': icon, 'value': figures[model],
                                   'url': reverse(f'admin:propertyapp_{model}_changelist')})
    if can_see('user', 'auth'):
        data['manage'].append({'label': 'Users', 'icon': 'people', 'value': figures['user'],
                               'url': reverse('admin:auth_user_changelist')})
    return data


def _figures(now):
    """Everything the dashboard reads from the database, in as few trips as possible."""
    everything = Property.objects.select_related('Bank')
    figures = Property.objects.aggregate(
        total=Count('id'),
        live=Count('id', filter=Q(Auction_start_date__lte=now, Auction_end_date__gte=now)),
        upcoming=Count('id', filter=Q(Auction_start_date__gt=now)),
        closed=Count('id', filter=Q(Auction_end_date__lt=now)),
        incomplete_total=Count('id', filter=MISSING_DETAILS),
    )
    figures.update(
        incomplete=list(everything.filter(MISSING_DETAILS).order_by('-created_at', '-id')[:5]),
        open_auctions=list(everything.filter(Auction_end_date__gte=now).order_by('Auction_end_date')[:5]),
        recent=list(everything.order_by('-created_at', '-id')[:5]),
        bank=Bank.objects.count(),
        category=Category.objects.count(),
        goldauction=GoldAuction.objects.count() if settings.SHOW_GOLD_AUCTION else 0,
        user=get_user_model().objects.count(),
    )
    return figures
