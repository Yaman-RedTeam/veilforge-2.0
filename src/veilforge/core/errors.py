"""Errors whose messages are safe and useful to show to the user."""


class VeilForgeError(Exception):
    """Base class for expected, user-facing failures."""


class ImageError(VeilForgeError):
    """The file is not a supported or readable image."""


class CapacityError(VeilForgeError):
    """The message does not fit in the image."""


class ExtractionError(VeilForgeError):
    """No message could be recovered.

    A wrong password, a damaged payload and an image without a payload are
    deliberately indistinguishable.
    """

    DEFAULT = (
        "No message could be extracted. The password is wrong, the image holds no "
        "VEILFORGE message, or the image was modified after the message was hidden."
    )

    def __init__(self, message: str = DEFAULT):
        super().__init__(message)
