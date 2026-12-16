class TranslationError(Exception):
    """A translation service failed. reason says why, for the message shown to the
    user: auth, model, rate, refused, too_long, timeout, connection, empty, invalid,
    library or other. detail is the service's own words, when it gave any."""

    def __init__(self, reason, detail=''):
        super().__init__(reason, detail)
        self.reason = reason
        self.detail = detail
