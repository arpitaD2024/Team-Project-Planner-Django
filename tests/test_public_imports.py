import unittest

from project_board_base import ProjectBoardBase
from team_base import TeamBase
from user_base import UserBase
from planner.services import ProjectBoardService, TeamService, UserService


class PublicImportTests(unittest.TestCase):
    def test_planner_services_extend_supplied_base_classes(self):
        self.assertTrue(issubclass(UserService, UserBase))
        self.assertTrue(issubclass(TeamService, TeamBase))
        self.assertTrue(issubclass(ProjectBoardService, ProjectBoardBase))


if __name__ == "__main__":
    unittest.main()
