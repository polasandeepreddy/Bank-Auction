"""Values every template can use."""
from django.conf import settings


def site_features(request):
    """Parts of the website that can be switched off in settings."""
    return {'show_gold': getattr(settings, 'SHOW_GOLD_AUCTION', True)}
