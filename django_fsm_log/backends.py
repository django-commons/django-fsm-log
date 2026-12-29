from django_fsm_log.conf import settings

from .helpers import FSMLogDescriptor


def _should_log(sender, target):
    return (
        target is not None
        and BaseBackend._get_model_qualified_name__(sender) not in settings.DJANGO_FSM_LOG_IGNORED_MODELS
    )


def _pre_transition_callback(sender, instance, name, source, target, manager, **kwargs):
    if not _should_log(sender, target):
        return

    values = {
        "source_state": source,
        "state": target,
        "transition": name,
        "content_object": instance,
    }
    try:
        values["by"] = FSMLogDescriptor(instance, "by").get()
    except AttributeError:
        pass
    try:
        values["description"] = FSMLogDescriptor(instance, "description").get()
    except AttributeError:
        pass

    manager.create(**values)


class BaseBackend:
    @staticmethod
    def setup_model(model):
        raise NotImplementedError

    @staticmethod
    def pre_transition_callback(*args, **kwargs):
        raise NotImplementedError

    @staticmethod
    def post_transition_callback(*args, **kwargs):
        raise NotImplementedError

    @staticmethod
    def _get_model_qualified_name__(sender):
        return "{}.{}".format(sender.__module__, getattr(sender, "__qualname__", sender.__name__))


class CachedBackend(BaseBackend):
    @staticmethod
    def setup_model(model):
        from .managers import PendingStateLogManager

        model.add_to_class("pending_objects", PendingStateLogManager())

    @staticmethod
    def pre_transition_callback(sender, instance, name, source, target, **kwargs):
        from .models import StateLog

        return _pre_transition_callback(sender, instance, name, source, target, StateLog.pending_objects, **kwargs)

    @staticmethod
    def post_transition_callback(sender, instance, name, source, target, **kwargs):
        from .models import StateLog

        if _should_log(sender, target):
            StateLog.pending_objects.commit_for_object(instance)


class SimpleBackend(BaseBackend):
    @staticmethod
    def setup_model(model):
        pass

    @staticmethod
    def pre_transition_callback(sender, **kwargs):
        pass

    @staticmethod
    def post_transition_callback(sender, instance, name, source, target, **kwargs):
        from .models import StateLog

        return _pre_transition_callback(sender, instance, name, source, target, StateLog.objects, **kwargs)


if settings.DJANGO_FSM_LOG_STORAGE_METHOD == "django_fsm_log.backends.CachedBackend":
    from django.core.cache import caches

    cache = caches[settings.DJANGO_FSM_LOG_CACHE_BACKEND]
else:
    cache = None
