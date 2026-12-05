"""Keeps public listing data in memory so pages need fewer trips to the cloud database.

Saving or deleting a listing, bank or category through Django clears it at once.
Changes made any other way show up after TIMEOUT seconds.
"""
import time

from django.core.cache import cache
from django.core.paginator import Paginator
from django.db.models.signals import post_delete, post_save

TIMEOUT = 300
_VERSION_KEY = 'listing-data-version'


def cached(name, build, timeout=TIMEOUT):
    """Return the stored value for `name`, calling `build()` when there is none."""
    key = f'listing:{cache.get(_VERSION_KEY, 0)}:{name}'
    value = cache.get(key)
    if value is None:
        value = build()
        cache.set(key, value, timeout)
    return value


def first_page(name, queryset, per_page):
    """The first page of a listing, with its rows and total taken from memory."""
    def build():
        paginator = Paginator(queryset, per_page)
        return paginator.count, list(paginator.page(1).object_list)

    count, rows = cached(name, build)
    paginator = Paginator(queryset, per_page)
    paginator.count = count  # already known, so no COUNT query
    page = paginator.page(1)
    page.object_list = rows
    return page


def forget(**kwargs):
    """Drop everything stored, so the next page reads fresh data."""
    cache.set(_VERSION_KEY, time.time_ns(), None)


def connect(models):
    for model in models:
        post_save.connect(forget, sender=model, dispatch_uid=f'forget-save-{model.__name__}')
        post_delete.connect(forget, sender=model, dispatch_uid=f'forget-delete-{model.__name__}')
