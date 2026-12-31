import logging
import uuid
from typing import TYPE_CHECKING, Optional, Union

from django.http.request import HttpHeaders

from django_guid.config import settings

if TYPE_CHECKING:
    from django.http import HttpRequest, HttpResponse


logger = logging.getLogger('django_guid')


def _get_header_from_meta(request: 'HttpRequest', header_name: str) -> Optional[str]:
    """
    Look up an HTTP header from `request.META` without accessing `request.headers`,
    avoiding premature caching of the immutable `HttpHeaders` mapping so downstream
    middlewares can still add or override headers via `request.META`.
    """
    meta = getattr(request, 'META', None)
    if meta is None:
        return request.headers.get(header_name)
    return HttpHeaders(meta).get(header_name)


def get_correlation_id_from_header(request: 'HttpRequest') -> str:
    """
    Returns either the provided GUID or a new one depending on if the provided GUID is valid or not.
    :param request: HttpRequest object
    :return: GUID
    """
    given_guid: str = str(_get_header_from_meta(request, settings.guid_header_name))
    if not settings.validate_guid:
        logger.debug('Returning ID from header without validating it as a GUID')
        return given_guid
    elif validate_guid(given_guid):
        logger.debug('%s is a valid GUID', given_guid)
        return given_guid
    else:
        new_guid = generate_guid()
        if all(letter.isalnum() or letter == '-' for letter in given_guid):
            logger.warning('%s is not a valid GUID. New GUID is %s', given_guid, new_guid)
        else:
            logger.warning('Non-alnum %s provided. New GUID is %s', settings.guid_header_name, new_guid)
        return new_guid


def get_id_from_header(request: 'HttpRequest') -> str:
    """
    Checks if the request contains the header specified in the Django settings.
    If it does, we fetch the header and attempt to validate the contents as GUID.
    If no header is found, we generate a GUID to be injected instead.
    :param request: HttpRequest object
    :return: GUID
    """
    header: Optional[str] = _get_header_from_meta(request, settings.guid_header_name)
    if header:
        logger.info('%s found in the header', settings.guid_header_name)
        request.correlation_id = get_correlation_id_from_header(request)
    else:
        request.correlation_id = generate_guid()
        logger.info(
            'Header `%s` was not found in the incoming request. Generated new GUID: %s',
            settings.guid_header_name,
            request.correlation_id,
        )
    return request.correlation_id


def ignored_url(request: Union['HttpRequest', 'HttpResponse']) -> bool:
    """
    Checks if the current URL is defined in the `IGNORE_URLS` setting.

    :return: Boolean
    """
    return request.get_full_path().strip('/') in settings.ignore_urls


def generate_guid(uuid_length: Optional[int] = None) -> str:
    """
    Generates an UUIDv4/GUID as a string.

    :return: GUID
    """
    if settings.uuid_format == 'string':
        guid = str(uuid.uuid4())
    else:
        guid = uuid.uuid4().hex

    if uuid_length is None:
        return guid[: settings.uuid_length]
    return guid[:uuid_length]


def validate_guid(original_guid: str) -> bool:
    """
    Validates a GUID.

    :param original_guid: string to validate
    :return: bool
    """
    try:
        return bool(uuid.UUID(original_guid, version=4).hex)
    except ValueError:
        return False
