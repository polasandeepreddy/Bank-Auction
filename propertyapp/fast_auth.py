"""Remembers who is signed in, so every page does not ask the cloud database again.

Saving or deleting a user through Django clears that user at once. Anything else,
including a sign-out handled by another server process, applies within KEEP seconds.
"""
from django.contrib.auth.backends import ModelBackend
from django.core.cache import cache
from django.core.cache.backends.base import DEFAULT_TIMEOUT
from django.core.cache.backends.locmem import LocMemCache
from django.db.models.signals import post_delete, post_save

KEEP = 60  # seconds


def _key(user_id):
    return f'signed-in-user:{user_id}'


class CachedUserBackend(ModelBackend):
    """The normal Django sign-in, with the current user kept in memory briefly."""

    def get_user(self, user_id):
        user = cache.get(_key(user_id))
        if user is None:
            user = super().get_user(user_id)
            if user is not None:
                cache.set(_key(user_id), user, KEEP)
        return user


class ShortLivedCache(LocMemCache):
    """A memory cache that never holds anything longer than KEEP seconds (used for sessions)."""

    def set(self, key, value, timeout=DEFAULT_TIMEOUT, version=None):
        if timeout is DEFAULT_TIMEOUT or timeout is None or timeout > KEEP:
            timeout = KEEP
        super().set(key, value, timeout, version)


def _forget_user(sender, instance, **kwargs):
    cache.delete(_key(instance.pk))


def connect(user_model):
    post_save.connect(_forget_user, sender=user_model, dispatch_uid='forget-signed-in-user-save')
    post_delete.connect(_forget_user, sender=user_model, dispatch_uid='forget-signed-in-user-delete')
