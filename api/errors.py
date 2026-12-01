class ApiError(Exception):
    """Fehler mit HTTP-Status und Code aus docs/api_contract.md, Abschnitt 5."""

    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status, self.code, self.message = status, code, message
