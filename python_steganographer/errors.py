"""Errors that the server reports to the user instead of hiding behind a server error."""


class SteganographyError(ValueError):
    """An image can't be encoded or decoded, for a reason that the user can act on.

    The message is shown to the user, so it must not include anything secret.
    """
