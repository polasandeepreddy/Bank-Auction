from django.apps import AppConfig


class PropertyappConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'propertyapp'
    verbose_name = 'Auction listings'

    def ready(self):
        from django.contrib.auth import get_user_model
        from . import fast_auth, listing_cache
        listing_cache.connect(
            [self.get_model(name) for name in ('Property', 'Bank', 'Category', 'GoldAuction', 'Items')])
        fast_auth.connect(get_user_model())
