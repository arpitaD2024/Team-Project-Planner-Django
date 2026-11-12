import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django

django.setup()

from django.test import Client

from planner import views
from planner.services import ProjectBoardService, TeamService, UserService
from planner.storage import JsonStore


class PlannerApiTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        store = JsonStore(Path(self.tmp.name) / "store.json")
        self.previous_services = (views.USERS, views.TEAMS, views.BOARDS)
        views.USERS = UserService(store)
        views.TEAMS = TeamService(store)
        views.BOARDS = ProjectBoardService(store, Path(self.tmp.name) / "out")
        self.client = Client()

    def tearDown(self):
        views.USERS, views.TEAMS, views.BOARDS = self.previous_services
        self.tmp.cleanup()

    def post(self, path, payload):
        return self.client.post(path, json.dumps(payload), content_type="application/json")

    def test_root_returns_api_information(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["api_base"], "/api/")
        self.assertIn("Team Project Planner API", response.json()["name"])

    def test_api_routes_cover_all_operations(self):
        user = self.post("/api/users/create/", {"name": "api-user", "display_name": "API User"}).json()["id"]
        self.assertEqual(self.client.get("/api/users/list/").status_code, 200)
        self.assertEqual(self.post("/api/users/list/", {}).status_code, 200)
        self.assertEqual(self.post("/api/users/describe/", {"id": user}).status_code, 200)
        self.assertEqual(self.post("/api/users/update/", {"id": user, "user": {"display_name": "Updated"}}).status_code, 200)

        team = self.post("/api/teams/create/", {"name": "API Team", "description": "Team", "admin": user}).json()["id"]
        self.assertEqual(self.post("/api/users/teams/", {"id": user}).status_code, 200)
        self.assertEqual(self.client.get("/api/teams/list/").status_code, 200)
        self.assertEqual(self.post("/api/teams/list/", {}).status_code, 200)
        self.assertEqual(self.post("/api/teams/describe/", {"id": team}).status_code, 200)
        self.assertEqual(self.post("/api/teams/update/", {"id": team, "team": {
            "name": "API Team", "description": "Updated team", "admin": user,
        }}).status_code, 200)

        teammate = self.post("/api/users/create/", {"name": "api-teammate", "display_name": "Teammate"}).json()["id"]
        self.assertEqual(self.post("/api/teams/add-users/", {"id": team, "users": [teammate]}).status_code, 200)
        self.assertEqual(self.post("/api/teams/users/", {"id": team}).status_code, 200)
        self.assertEqual(self.post("/api/teams/remove-users/", {"id": team, "users": [teammate]}).status_code, 200)

        board = self.post("/api/boards/create/", {"name": "API Board", "description": "Board",
                                                  "team_id": team, "creation_time": "2026-11-12T10:00:00Z"}).json()["id"]
        self.assertEqual(self.post("/api/boards/list/", {"id": team}).status_code, 200)
        task = self.post("/api/boards/add-task/", {"title": "API Task", "description": "Task",
                                                   "user_id": user, "board_id": board,
                                                   "creation_time": "2026-11-12T10:05:00Z"}).json()["id"]
        self.assertEqual(self.post("/api/boards/task-status/", {"id": task, "status": "COMPLETE"}).status_code, 200)
        self.assertEqual(self.post("/api/boards/close/", {"id": board}).status_code, 200)
        exported = self.post("/api/boards/export/", {"id": board})
        self.assertEqual(exported.status_code, 200)
        report = (Path(self.tmp.name) / "out" / exported.json()["out_file"]).read_text(encoding="utf-8")
        self.assertIn("API Task", report)

    def test_list_routes_reject_unsupported_methods(self):
        for path in ("/api/users/list/", "/api/teams/list/"):
            response = self.client.put(path)
            self.assertEqual(response.status_code, 405)
            self.assertEqual(response.json()["error"]["code"], "method_not_allowed")

    def test_invalid_utf8_returns_validation_error(self):
        response = self.client.post("/api/users/create/", b"\xff", content_type="application/json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"]["code"], "validation_error")
        self.assertIn("UTF-8", response.json()["error"]["message"])

    def test_unexpected_error_does_not_expose_internal_details(self):
        with patch.object(views.USERS, "list_users", side_effect=RuntimeError("secret detail")):
            response = self.client.get("/api/users/list/")
        self.assertEqual(response.status_code, 500)
        self.assertEqual(
            response.json()["error"]["message"],
            "An unexpected server error occurred",
        )
        self.assertNotIn("secret detail", response.content.decode("utf-8"))


if __name__ == "__main__":
    unittest.main()
