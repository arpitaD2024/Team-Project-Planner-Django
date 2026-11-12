import json
import tempfile
import unittest
from pathlib import Path

from planner.exceptions import (
    ConflictError,
    NotFoundError,
    StateError,
    ValidationError,
)
from planner.services import ProjectBoardService, TeamService, UserService
from planner.storage import JsonStore


def request(value):
    return json.dumps(value)


class PlannerRegressionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.store_path = self.root / "store.json"
        self.store = JsonStore(self.store_path)
        self.users = UserService(self.store)
        self.teams = TeamService(self.store)
        self.boards = ProjectBoardService(self.store, self.root / "out")
        self.admin_id = self.create_user("admin", "Admin")
        self.team_id = json.loads(self.teams.create_team(request({
            "name": "Platform",
            "description": "Platform team",
            "admin": self.admin_id,
        })))["id"]
        self.board_id = self.create_board("Sprint")

    def tearDown(self):
        self.tmp.cleanup()

    def create_user(self, name, display_name=None):
        return json.loads(self.users.create_user(request({
            "name": name,
            "display_name": display_name or name.title(),
        })))["id"]

    def create_board(self, name, team_id=None):
        return json.loads(self.boards.create_board(request({
            "name": name,
            "description": "Board description",
            "team_id": team_id or self.team_id,
            "creation_time": "2026-11-12T10:00:00Z",
        })))["id"]

    def create_task(self, user_id, title="Task", board_id=None):
        return json.loads(self.boards.add_task(request({
            "title": title,
            "description": "Task description",
            "user_id": user_id,
            "board_id": board_id or self.board_id,
            "creation_time": "2026-11-12T10:05:00Z",
        })))["id"]

    def test_missing_fields_and_invalid_types_are_rejected(self):
        with self.assertRaises(ValidationError):
            self.users.create_user(request({"name": "missing-display"}))
        with self.assertRaises(ValidationError):
            self.users.create_user(request({"name": 42, "display_name": "Name"}))
        with self.assertRaises(ValidationError):
            self.teams.add_users_to_team(request({
                "id": self.team_id,
                "users": "not-a-list",
            }))

    def test_string_length_boundaries(self):
        user_id = self.create_user("n" * 64, "d" * 64)
        self.users.update_user(request({
            "id": user_id,
            "user": {"display_name": "d" * 128},
        }))
        with self.assertRaises(ValidationError):
            self.users.create_user(request({
                "name": "x" * 65,
                "display_name": "Valid",
            }))
        with self.assertRaises(ValidationError):
            self.users.update_user(request({
                "id": user_id,
                "user": {"display_name": "d" * 129},
            }))
        with self.assertRaises(ValidationError):
            self.teams.create_team(request({
                "name": "Long description",
                "description": "d" * 129,
                "admin": self.admin_id,
            }))
        self.teams.create_team(request({
            "name": "t" * 64,
            "description": "d" * 128,
            "admin": self.admin_id,
        }))
        with self.assertRaises(ValidationError):
            self.teams.create_team(request({
                "name": "n" * 65,
                "description": "Valid",
                "admin": self.admin_id,
            }))
        self.boards.create_board(request({
            "name": "b" * 64,
            "description": "d" * 128,
            "team_id": self.team_id,
            "creation_time": "2026-11-12T10:00:00Z",
        }))
        with self.assertRaises(ValidationError):
            self.boards.create_board(request({
                "name": "x" * 65,
                "description": "Valid",
                "team_id": self.team_id,
                "creation_time": "2026-11-12T10:00:00Z",
            }))
        with self.assertRaises(ValidationError):
            self.boards.create_board(request({
                "name": "Long description",
                "description": "d" * 129,
                "team_id": self.team_id,
                "creation_time": "2026-11-12T10:00:00Z",
            }))
        self.boards.add_task(request({
            "title": "t" * 64,
            "description": "d" * 128,
            "user_id": self.admin_id,
            "board_id": self.board_id,
            "creation_time": "2026-11-12T10:00:00Z",
        }))
        with self.assertRaises(ValidationError):
            self.create_task(self.admin_id, title="x" * 65)
        with self.assertRaises(ValidationError):
            self.boards.add_task(request({
                "title": "Long description",
                "description": "d" * 129,
                "user_id": self.admin_id,
                "board_id": self.board_id,
                "creation_time": "2026-11-12T10:00:00Z",
            }))

    def test_duplicate_names_are_rejected_at_each_scope(self):
        with self.assertRaises(ConflictError):
            self.users.create_user(request({
                "name": "ADMIN",
                "display_name": "Duplicate",
            }))
        with self.assertRaises(ConflictError):
            self.teams.create_team(request({
                "name": "PLATFORM",
                "description": "Duplicate",
                "admin": self.admin_id,
            }))
        with self.assertRaises(ConflictError):
            self.create_board("SPRINT")
        self.create_task(self.admin_id, title="Build")
        with self.assertRaises(ConflictError):
            self.create_task(self.admin_id, title="BUILD")

    def test_unknown_user_team_board_and_task_ids(self):
        with self.assertRaises(NotFoundError):
            self.users.describe_user(request({"id": "missing"}))
        with self.assertRaises(NotFoundError):
            self.teams.describe_team(request({"id": "missing"}))
        with self.assertRaises(NotFoundError):
            self.boards.close_board(request({"id": "missing"}))
        with self.assertRaises(NotFoundError):
            self.boards.update_task_status(request({
                "id": "missing",
                "status": "OPEN",
            }))

    def test_team_user_listing_reports_dangling_member_reference(self):
        def add_dangling_member(state):
            state["teams"][self.team_id]["members"].append("deleted-user")

        self.store.update(add_dangling_member)
        with self.assertRaisesRegex(StateError, "references missing user"):
            self.teams.list_team_users(request({"id": self.team_id}))

    def test_unknown_user_update_is_reported_before_immutable_name_error(self):
        with self.assertRaises(NotFoundError):
            self.users.update_user(request({
                "id": "missing",
                "user": {"name": "renamed", "display_name": "Display"},
            }))

    def test_membership_limit_and_duplicate_ids(self):
        members = [
            self.create_user(f"member-{index}")
            for index in range(50)
        ]
        self.teams.add_users_to_team(request({
            "id": self.team_id,
            "users": members[:49],
        }))
        before = self.store.read()["teams"][self.team_id]["members"][:]
        with self.assertRaises(ConflictError):
            self.teams.add_users_to_team(request({
                "id": self.team_id,
                "users": [members[49]],
            }))
        self.assertEqual(self.store.read()["teams"][self.team_id]["members"], before)
        with self.assertRaises(ValidationError):
            self.teams.add_users_to_team(request({
                "id": self.team_id,
                "users": [members[49], members[49]],
            }))
        with self.assertRaises(ValidationError):
            self.teams.remove_users_from_team(request({
                "id": self.team_id,
                "users": [self.admin_id],
            }))

    def test_active_task_blocks_member_removal_without_partial_changes(self):
        member_id = self.create_user("worker")
        self.teams.add_users_to_team(request({
            "id": self.team_id,
            "users": [member_id],
        }))
        self.create_task(member_id)
        before = self.store.read()["teams"][self.team_id]["members"][:]

        with self.assertRaises(StateError):
            self.teams.remove_users_from_team(request({
                "id": self.team_id,
                "users": [member_id],
            }))

        self.assertEqual(self.store.read()["teams"][self.team_id]["members"], before)

    def test_completed_task_allows_member_removal(self):
        member_id = self.create_user("worker")
        self.teams.add_users_to_team(request({
            "id": self.team_id,
            "users": [member_id],
        }))
        task_id = self.create_task(member_id)
        self.boards.update_task_status(request({
            "id": task_id,
            "status": "COMPLETE",
        }))

        self.teams.remove_users_from_team(request({
            "id": self.team_id,
            "users": [member_id],
        }))

        members = json.loads(self.teams.list_team_users(request({
            "id": self.team_id,
        })))
        self.assertNotIn(member_id, [member["id"] for member in members])

    def test_malformed_json_and_non_object_roots_are_rejected(self):
        for raw in ("{", "[]", "null", '"string"'):
            with self.subTest(raw=raw):
                with self.assertRaises(ValidationError):
                    self.users.create_user(raw)

    def test_invalid_status_close_and_closed_board_update(self):
        task_id = self.create_task(self.admin_id)
        with self.assertRaises(ValidationError):
            self.boards.update_task_status(request({
                "id": task_id,
                "status": "DONE",
            }))
        with self.assertRaises(StateError):
            self.boards.close_board(request({"id": self.board_id}))
        self.boards.update_task_status(request({
            "id": task_id,
            "status": "COMPLETE",
        }))
        self.boards.close_board(request({"id": self.board_id}))
        with self.assertRaises(StateError):
            self.boards.update_task_status(request({
                "id": task_id,
                "status": "OPEN",
            }))

    def test_create_and_update_persist_across_store_instances(self):
        self.users.update_user(request({
            "id": self.admin_id,
            "user": {"display_name": "Updated Admin"},
        }))
        another_users = UserService(JsonStore(self.store_path))
        described = json.loads(another_users.describe_user(request({
            "id": self.admin_id,
        })))
        self.assertEqual(described["description"], "Updated Admin")
        self.assertEqual(len(json.loads(another_users.list_users())), 1)

    def test_export_contains_board_task_and_status(self):
        task_id = self.create_task(self.admin_id, title="Exported task")
        self.boards.update_task_status(request({
            "id": task_id,
            "status": "COMPLETE",
        }))
        self.boards.close_board(request({"id": self.board_id}))
        result = json.loads(self.boards.export_board(request({
            "id": self.board_id,
        })))
        report = (self.root / "out" / result["out_file"]).read_text(
            encoding="utf-8"
        )
        self.assertIn("PROJECT BOARD: Sprint", report)
        self.assertIn("Status      : CLOSED", report)
        self.assertIn("Exported task", report)
        self.assertIn("Tasks: 1 total", report)


if __name__ == "__main__":
    unittest.main()
