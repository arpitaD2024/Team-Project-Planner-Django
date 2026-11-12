"""Concrete implementations of the supplied JSON-in/JSON-out base contracts."""
import json
import uuid
from pathlib import Path
from user_base import UserBase
from team_base import TeamBase
from project_board_base import ProjectBoardBase
from .exceptions import ConflictError, NotFoundError, StateError, ValidationError
from .storage import JsonStore
from .validation import clean_text, json_result, parse_request, required_id, timestamp

def _new_id():
    return str(uuid.uuid4())

def _get(collection, identifier, kind):
    try:
        return collection[identifier]
    except KeyError as exc:
        raise NotFoundError(f"{kind} '{identifier}' was not found") from exc

def _unique_name(records, name, exclude=None):
    key = name.casefold()
    return not any(k != exclude and v.get("name", "").casefold() == key for k, v in records.items())

class UserService(UserBase):
    def __init__(self, store=None):
        self.store = store or JsonStore()

    def create_user(self, request):
        data = parse_request(request, ("name", "display_name"))
        name = clean_text(data["name"], "name", 64)
        display = clean_text(data["display_name"], "display_name", 64)
        def op(s):
            if not _unique_name(s["users"], name):
                raise ConflictError("A user with this name already exists")
            uid = _new_id()
            s["users"][uid] = {"id": uid, "name": name, "display_name": display, "creation_time": timestamp()}
            return json_result({"id": uid})
        return self.store.update(op)

    def list_users(self):
        s = self.store.read()
        return json_result([{"name": u["name"], "display_name": u["display_name"], "creation_time": u["creation_time"]}
                            for u in sorted(s["users"].values(), key=lambda x: x["creation_time"])])

    def describe_user(self, request):
        data = parse_request(request, ("id",)); uid = required_id(data["id"])
        s = self.store.read(); u = _get(s["users"], uid, "User")
        # The starter response says description, but user creation defines display_name.
        return json_result({"name": u["name"], "description": u["display_name"], "creation_time": u["creation_time"]})

    def update_user(self, request):
        data = parse_request(request, ("id", "user")); uid = required_id(data["id"])
        if not isinstance(data["user"], dict): raise ValidationError("user must be an object")
        if "display_name" not in data["user"]: raise ValidationError("Missing required field: display_name")
        display = clean_text(data["user"]["display_name"], "display_name", 128)
        def op(s):
            u = _get(s["users"], uid, "User")
            if "name" in data["user"] and data["user"]["name"] is not None:
                if data["user"]["name"] != u["name"]:
                    raise ValidationError("User name cannot be updated")
            u["display_name"] = display
            return json_result({})
        return self.store.update(op)

    def get_user_teams(self, request):
        data = parse_request(request, ("id",)); uid = required_id(data["id"])
        s = self.store.read(); _get(s["users"], uid, "User")
        result = []
        for team in s["teams"].values():
            if uid in team["members"]:
                result.append({"name": team["name"], "description": team["description"], "creation_time": team["creation_time"]})
        return json_result(result)

class TeamService(TeamBase):
    def __init__(self, store=None):
        self.store = store or JsonStore()

    def create_team(self, request):
        d = parse_request(request, ("name", "description", "admin"))
        name = clean_text(d["name"], "name", 64); desc = clean_text(d["description"], "description", 128)
        admin = required_id(d["admin"], "admin")
        def op(s):
            _get(s["users"], admin, "User")
            if not _unique_name(s["teams"], name): raise ConflictError("A team with this name already exists")
            tid = _new_id()
            # Assumption: the creator/admin is automatically a member of the team.
            s["teams"][tid] = {"id": tid, "name": name, "description": desc, "admin": admin,
                               "members": [admin], "creation_time": timestamp()}
            return json_result({"id": tid})
        return self.store.update(op)

    def list_teams(self):
        s = self.store.read()
        return json_result([{"name": t["name"], "description": t["description"], "creation_time": t["creation_time"], "admin": t["admin"]}
                            for t in sorted(s["teams"].values(), key=lambda x: x["creation_time"])])

    def describe_team(self, request):
        d = parse_request(request, ("id",)); t = _get(self.store.read()["teams"], required_id(d["id"]), "Team")
        return json_result({k: t[k] for k in ("name", "description", "creation_time", "admin")})

    def update_team(self, request):
        d = parse_request(request, ("id", "team")); tid = required_id(d["id"])
        if not isinstance(d["team"], dict): raise ValidationError("team must be an object")
        team = d["team"]
        for k in ("name", "description", "admin"):
            if k not in team: raise ValidationError(f"Missing required field: {k}")
        name = clean_text(team["name"], "name", 64); desc = clean_text(team["description"], "description", 128)
        admin = required_id(team["admin"], "admin")
        def op(s):
            t = _get(s["teams"], tid, "Team"); _get(s["users"], admin, "User")
            if not _unique_name(s["teams"], name, exclude=tid): raise ConflictError("A team with this name already exists")
            t.update(name=name, description=desc, admin=admin)
            if admin not in t["members"]:
                if len(t["members"]) >= 50: raise ConflictError("Team membership limit of 50 would be exceeded")
                t["members"].append(admin)
            return json_result({})
        return self.store.update(op)

    def add_users_to_team(self, request):
        d = parse_request(request, ("id", "users")); tid = required_id(d["id"]); ids = d["users"]
        if not isinstance(ids, list) or len(ids) > 50 or any(not isinstance(x, str) or not x.strip() for x in ids):
            raise ValidationError("users must be a list of at most 50 non-empty user IDs")
        if len(set(ids)) != len(ids): raise ValidationError("users cannot contain duplicate IDs")
        def op(s):
            t = _get(s["teams"], tid, "Team")
            for uid in ids: _get(s["users"], uid, "User")
            new_ids = [uid for uid in ids if uid not in t["members"]]
            if len(t["members"]) + len(new_ids) > 50: raise ConflictError("A team cannot have more than 50 members")
            t["members"].extend(new_ids)
            return json_result({})
        return self.store.update(op)

    def remove_users_from_team(self, request):
        d = parse_request(request, ("id", "users")); tid = required_id(d["id"]); ids = d["users"]
        if not isinstance(ids, list) or len(ids) > 50 or any(not isinstance(x, str) or not x.strip() for x in ids):
            raise ValidationError("users must be a list of at most 50 non-empty user IDs")
        if len(set(ids)) != len(ids): raise ValidationError("users cannot contain duplicate IDs")
        def op(s):
            t = _get(s["teams"], tid, "Team")
            for uid in ids:
                if uid not in t["members"]: raise ValidationError(f"User '{uid}' is not a member of this team")
            if t["admin"] in ids: raise ValidationError("The team admin cannot be removed from the team")
            board_ids = {
                board["id"] for board in s["boards"].values()
                if board["team_id"] == tid
            }
            blocked_users = {
                task["user_id"] for task in s["tasks"].values()
                if task["board_id"] in board_ids
                and task["status"] != "COMPLETE"
                and task["user_id"] in ids
            }
            if blocked_users:
                raise StateError("Team members with incomplete tasks cannot be removed")
            t["members"] = [uid for uid in t["members"] if uid not in ids]
            return json_result({})
        return self.store.update(op)

    def list_team_users(self, request):
        d = parse_request(request, ("id",)); tid = required_id(d["id"]); s = self.store.read()
        t = _get(s["teams"], tid, "Team")
        result = []
        for uid in t["members"]:
            user = s["users"].get(uid)
            if user is None:
                raise StateError(
                    f"Team '{tid}' references missing user '{uid}'"
                )
            result.append({
                "id": uid,
                "name": user["name"],
                "display_name": user["display_name"],
            })
        return json_result(result)

class ProjectBoardService(ProjectBoardBase):
    def __init__(self, store=None, output_dir=None):
        self.store = store or JsonStore()
        root = Path(__file__).resolve().parent.parent
        self.output_dir = Path(output_dir) if output_dir else root / "out"
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def create_board(self, request):
        d = parse_request(request, ("name", "description", "team_id", "creation_time"))
        name = clean_text(d["name"], "name", 64); desc = clean_text(d["description"], "description", 128)
        tid = required_id(d["team_id"], "team_id"); created = timestamp(d["creation_time"])
        def op(s):
            _get(s["teams"], tid, "Team")
            if any(b["team_id"] == tid and b["name"].casefold() == name.casefold() for b in s["boards"].values()):
                raise ConflictError("A board with this name already exists for this team")
            bid = _new_id()
            s["boards"][bid] = {"id": bid, "name": name, "description": desc, "team_id": tid,
                                "status": "OPEN", "creation_time": created, "end_time": None}
            return json_result({"id": bid})
        return self.store.update(op)

    def add_task(self, request):
        d = parse_request(request, ("title", "description", "user_id", "creation_time"))
        title = clean_text(d["title"], "title", 64); desc = clean_text(d["description"], "description", 128)
        uid = required_id(d["user_id"], "user_id"); created = timestamp(d["creation_time"])
        requested_board = d.get("board_id")
        if requested_board is not None: requested_board = required_id(requested_board, "board_id")
        def op(s):
            _get(s["users"], uid, "User")
            # The starter payload omits board_id. Resolve only when exactly one eligible
            # open board exists; optional board_id removes ambiguity for multi-board teams.
            if requested_board:
                candidates = [_get(s["boards"], requested_board, "Board")]
            else:
                team_ids = [t["id"] for t in s["teams"].values() if uid in t["members"]]
                candidates = [b for b in s["boards"].values() if b["team_id"] in team_ids and b["status"] == "OPEN"]
            candidates = [b for b in candidates if b["status"] == "OPEN" and uid in s["teams"][b["team_id"]]["members"]]
            if len(candidates) == 0: raise ValidationError("No eligible OPEN board found for this assignee; provide a board_id if applicable")
            if len(candidates) > 1: raise ValidationError("Multiple eligible OPEN boards found; include board_id in the request")
            board = candidates[0]
            if any(t["board_id"] == board["id"] and t["title"].casefold() == title.casefold() for t in s["tasks"].values()):
                raise ConflictError("A task with this title already exists on the board")
            task_id = _new_id()
            s["tasks"][task_id] = {"id": task_id, "board_id": board["id"], "title": title, "description": desc,
                                   "user_id": uid, "status": "OPEN", "creation_time": created}
            return json_result({"id": task_id})
        return self.store.update(op)

    def update_task_status(self, request):
        d = parse_request(request, ("id", "status")); task_id = required_id(d["id"])
        status = d["status"]
        if status not in ("OPEN", "IN_PROGRESS", "COMPLETE"): raise ValidationError("status must be OPEN, IN_PROGRESS or COMPLETE")
        def op(s):
            task = _get(s["tasks"], task_id, "Task")
            board = _get(s["boards"], task["board_id"], "Board")
            if board["status"] != "OPEN": raise StateError("Tasks on a CLOSED board cannot be changed")
            task["status"] = status
            return json_result({})
        return self.store.update(op)

    def close_board(self, request):
        d = parse_request(request, ("id",)); bid = required_id(d["id"])
        def op(s):
            b = _get(s["boards"], bid, "Board")
            if b["status"] == "CLOSED": raise StateError("Board is already CLOSED")
            tasks = [t for t in s["tasks"].values() if t["board_id"] == bid]
            if any(t["status"] != "COMPLETE" for t in tasks): raise StateError("A board can be closed only when all tasks are COMPLETE")
            b["status"] = "CLOSED"; b["end_time"] = timestamp()
            return json_result({})
        return self.store.update(op)

    def list_boards(self, request):
        d = parse_request(request, ("id",)); tid = required_id(d["id"]); s = self.store.read()
        _get(s["teams"], tid, "Team")
        return json_result([{"id": b["id"], "name": b["name"]} for b in s["boards"].values()
                            if b["team_id"] == tid and b["status"] == "OPEN"])

    def export_board(self, request):
        d = parse_request(request, ("id",)); bid = required_id(d["id"]); s = self.store.read()
        b = _get(s["boards"], bid, "Board"); team = _get(s["teams"], b["team_id"], "Team")
        tasks = [t for t in s["tasks"].values() if t["board_id"] == bid]
        groups = {status: [t for t in tasks if t["status"] == status] for status in ("OPEN", "IN_PROGRESS", "COMPLETE")}
        done = len(groups["COMPLETE"]); total = len(tasks); pct = round(done * 100 / total) if total else 0
        bar = "#" * (pct // 5) + "-" * (20 - pct // 5)
        lines = [
            "=" * 68, f"PROJECT BOARD: {b['name']}", "=" * 68,
            f"Team        : {team['name']}", f"Board ID    : {bid}",
            f"Description : {b['description']}", f"Status      : {b['status']}",
            f"Created     : {b['creation_time']}", f"Closed      : {b['end_time'] or 'Not closed'}",
            "", f"PROGRESS  [{bar}] {pct}%", f"Tasks: {total} total | {len(groups['OPEN'])} open | {len(groups['IN_PROGRESS'])} in progress | {done} complete",
            ""
        ]
        for status, label in (("OPEN", "TO DO"), ("IN_PROGRESS", "IN PROGRESS"), ("COMPLETE", "COMPLETED")):
            lines.extend([f"{label} ({len(groups[status])})", "-" * 68])
            if not groups[status]: lines.append("  No tasks")
            for task in groups[status]:
                assignee = s["users"].get(task["user_id"], {}).get("display_name", "Unknown")
                lines.extend([f"  - {task['title']}", f"    Assigned to: {assignee}", f"    Description: {task['description']}"])
            lines.append("")
        lines.extend(["Generated by Team Project Planner", "=" * 68, ""])
        safe = "".join(ch.lower() if ch.isalnum() else "-" for ch in b["name"]).strip("-")[:32] or "board"
        filename = f"{safe}-{bid[:8]}.txt"
        target = self.output_dir / filename
        temp = target.with_suffix(".tmp")
        temp.write_text("\n".join(lines), encoding="utf-8")
        temp.replace(target)
        return json_result({"out_file": filename})
