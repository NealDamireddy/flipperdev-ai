"""Structured errors shared by the harness entry points."""

from copy import deepcopy


class HarnessError(RuntimeError):
    def __init__(self, code: str, message: str, *, details: dict | None = None):
        super().__init__(message)
        self.code = code
        self.details = {} if details is None else details

    def as_dict(self) -> dict:
        return {"code": self.code, "message": str(self), "details": deepcopy(self.details)}
