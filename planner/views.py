import json
import logging
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from .exceptions import (
    ConflictError,
    NotFoundError,
    PlannerError,
    StateError,
    ValidationError,
)
from .services import UserService, TeamService, ProjectBoardService

logger = logging.getLogger(__name__)

USERS = UserService()
TEAMS = TeamService()
BOARDS = ProjectBoardService()

def api_index(request):
    return JsonResponse({
        "name": "Team Project Planner API",
        "api_base": "/api/",
        "documentation": "See README.md for available operations and request formats.",
    })

def _dispatch(request, service, method):
    if method in ("list_users", "list_teams"):
        allowed_methods = ("GET", "POST")
    else:
        allowed_methods = ("POST",)
    if request.method not in allowed_methods:
        message = "Use GET or POST" if len(allowed_methods) > 1 else "Use POST"
        return JsonResponse({"error": {"code": "method_not_allowed", "message": message}}, status=405)
    try:
        try:
            raw = request.body.decode("utf-8") if request.body else "{}"
        except UnicodeDecodeError as exc:
            raise ValidationError("Request body must be valid UTF-8") from exc
        result = getattr(service, method)(raw) if method not in ("list_users", "list_teams") else getattr(service, method)()
        payload = json.loads(result)
        return JsonResponse(payload, safe=not isinstance(payload, list))
    except PlannerError as exc:
        status = 400
        if isinstance(exc, NotFoundError): status = 404
        elif isinstance(exc, ConflictError): status = 409
        elif isinstance(exc, StateError): status = 409
        return JsonResponse({"error": {"code": exc.code, "message": str(exc)}}, status=status)
    except Exception:
        logger.exception("Unexpected error handling %s %s", request.method, request.path)
        return JsonResponse({"error": {"code": "internal_error", "message": "An unexpected server error occurred"}}, status=500)

@csrf_exempt
def api(request, resource, action):
    routes = {
        ("users", "create"): (USERS, "create_user"),
        ("users", "list"): (USERS, "list_users"),
        ("users", "describe"): (USERS, "describe_user"),
        ("users", "update"): (USERS, "update_user"),
        ("users", "teams"): (USERS, "get_user_teams"),
        ("teams", "create"): (TEAMS, "create_team"),
        ("teams", "list"): (TEAMS, "list_teams"),
        ("teams", "describe"): (TEAMS, "describe_team"),
        ("teams", "update"): (TEAMS, "update_team"),
        ("teams", "add-users"): (TEAMS, "add_users_to_team"),
        ("teams", "remove-users"): (TEAMS, "remove_users_from_team"),
        ("teams", "users"): (TEAMS, "list_team_users"),
        ("boards", "create"): (BOARDS, "create_board"),
        ("boards", "list"): (BOARDS, "list_boards"),
        ("boards", "close"): (BOARDS, "close_board"),
        ("boards", "add-task"): (BOARDS, "add_task"),
        ("boards", "task-status"): (BOARDS, "update_task_status"),
        ("boards", "export"): (BOARDS, "export_board"),
    }
    pair = routes.get((resource, action))
    if not pair:
        return JsonResponse({"error": {"code": "not_found", "message": "Unknown API operation"}}, status=404)
    return _dispatch(request, *pair)
