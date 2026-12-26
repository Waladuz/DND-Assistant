class VttError(Exception):
    def __init__(self, status: int, code: str, message: str, *, details: dict | None = None):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.details = details


def invalid(message: str) -> VttError:
    return VttError(422, "invalid_input", message)


def not_found() -> VttError:
    return VttError(404, "not_found", "Diese Ressource ist nicht verfügbar.")
