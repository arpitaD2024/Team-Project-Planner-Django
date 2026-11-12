import json
import tempfile
import unittest
from pathlib import Path
from planner.storage import JsonStore
from planner.services import UserService, TeamService, ProjectBoardService
from planner.exceptions import ConflictError, StateError, ValidationError

def j(value): return json.dumps(value)

class PlannerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = JsonStore(Path(self.tmp.name) / "store.json")
        self.users = UserService(self.store)
        self.teams = TeamService(self.store)
        self.boards = ProjectBoardService(self.store, Path(self.tmp.name) / "out")
        self.uid = json.loads(self.users.create_user(j({"name":"alice","display_name":"Alice"})))["id"]
        self.tid = json.loads(self.teams.create_team(j({"name":"Core","description":"Core team","admin":self.uid})))["id"]
        self.bid = json.loads(self.boards.create_board(j({"name":"Sprint","description":"First sprint","team_id":self.tid,"creation_time":"2026-11-12T10:00:00Z"})))["id"]

    def tearDown(self): self.tmp.cleanup()

    def test_user_round_trip_and_update(self):
        self.users.update_user(j({"id":self.uid,"user":{"display_name":"Alice D"}}))
        self.assertEqual(json.loads(self.users.describe_user(j({"id":self.uid})))["description"], "Alice D")
        self.assertEqual(len(json.loads(self.users.list_users())), 1)

    def test_duplicate_user_rejected(self):
        with self.assertRaises(ConflictError):
            self.users.create_user(j({"name":"ALICE","display_name":"Another"}))

    def test_admin_is_member_and_team_membership(self):
        members = json.loads(self.teams.list_team_users(j({"id":self.tid})))
        self.assertEqual([m["id"] for m in members], [self.uid])
        self.assertEqual(len(json.loads(self.users.get_user_teams(j({"id":self.uid})))), 1)

    def test_add_task_and_close_board(self):
        task_id = json.loads(self.boards.add_task(j({"title":"Implement","description":"API","user_id":self.uid,"creation_time":"2026-11-12T10:10:00Z"})))["id"]
        with self.assertRaises(StateError): self.boards.close_board(j({"id":self.bid}))
        self.boards.update_task_status(j({"id":task_id,"status":"COMPLETE"}))
        self.boards.close_board(j({"id":self.bid}))
        with self.assertRaises(StateError): self.boards.update_task_status(j({"id":task_id,"status":"OPEN"}))

    def test_export_creates_text_report(self):
        result = json.loads(self.boards.export_board(j({"id":self.bid})))
        content = (Path(self.tmp.name) / "out" / result["out_file"]).read_text()
        self.assertIn("PROJECT BOARD: Sprint", content)
        self.assertIn("PROGRESS", content)

    def test_task_requires_unambiguous_open_board(self):
        self.boards.create_board(j({"name":"Sprint 2","description":"Another","team_id":self.tid,"creation_time":"2026-11-12T10:00:00Z"}))
        with self.assertRaises(ValidationError):
            self.boards.add_task(j({"title":"Ambiguous","description":"x","user_id":self.uid,"creation_time":"2026-11-12T10:10:00Z"}))

    def test_data_persists_across_store_instances(self):
        another = UserService(JsonStore(Path(self.tmp.name) / "store.json"))
        self.assertEqual(len(json.loads(another.list_users())), 1)

if __name__ == "__main__": unittest.main()
