class PlannerError(Exception):
    """Base domain exception with a stable machine-readable code."""
    code = "planner_error"

class ValidationError(PlannerError):
    code = "validation_error"

class NotFoundError(PlannerError):
    code = "not_found"

class ConflictError(PlannerError):
    code = "conflict"

class StateError(PlannerError):
    code = "invalid_state"
