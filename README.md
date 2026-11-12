# Team Project Planner — Django Backend

## 1. Overview

The Team Project Planner is a Django-based backend application designed to manage users, teams, project boards, and tasks.

It supports the complete project workflow, including user and team management, board creation, task assignment, progress tracking, board closure, and data export.

The application extends the supplied `UserBase`, `TeamBase`, and `ProjectBoardBase` classes through concrete Python service implementations. Django exposes these operations through HTTP API endpoints, while local JSON files provide persistent data storage.

### Assessment Submission Details

This project is submitted as part of the **Backend Software Development Engineer (SDE) Technical Assessment** for **FactWise Tech Pvt. Ltd.**

| Detail | Information |
|---|---|
| Candidate | Arpita Das |
| SAP ID | 70112300016 |
| Programme | B.Tech — Computer Science and Data Science (CSDS) - 311|
| Institution | Mukesh Patel School of Technology Management & Engineering (MPSTME) |
| University | NMIMS University |

---

## 2. Key Features

- **User Management:** Create, list, describe, and update users.
- **Team Management:** Create and manage teams, administrators, and team membership.
- **Project Boards:** Create boards associated with teams and list active boards.
- **Task Management:** Add tasks, assign users, and update task statuses.
- **Board Closure:** Close a board only after all its tasks are completed.
- **Board Export:** Generate a readable text report containing board and task information.
- **Input Validation:** Validate request data, field constraints, identifiers, and business rules.
- **Local Persistence:** Store application data in JSON format within the `db/` directory.

## 3. System Architecture and Relationships

The application follows a layered architecture:

1. **Django API Layer:** Receives HTTP requests, handles request parsing, and returns responses.
2. **Service Layer:** Implements the business logic through concrete classes extending the supplied base classes.
3. **Validation and Exception Layer:** Handles input validation and application-specific errors.
4. **Storage Layer:** Reads and writes application data using local JSON file storage.

### Class Diagram

The following class diagram illustrates the inheritance relationships between the supplied base classes and their concrete service implementations, along with the interaction between the Django API layer and JSON storage.

```mermaid
classDiagram
    class UserBase {
        <<base class>>
        +create_user()
        +list_users()
        +describe_user()
        +update_user()
        +get_user_teams()
    }

    class TeamBase {
        <<base class>>
        +create_team()
        +list_teams()
        +describe_team()
        +update_team()
        +add_users_to_team()
        +remove_users_from_team()
        +list_team_users()
    }

    class ProjectBoardBase {
        <<base class>>
        +create_board()
        +close_board()
        +add_task()
        +update_task_status()
        +list_boards()
        +export_board()
    }

    class UserService
    class TeamService
    class ProjectBoardService

    class JsonStore {
        +read()
        +write()
        +update()
    }

    class DjangoViews {
        <<Django views module>>
        +api_index()
        +api()
        +_dispatch()
    }

    UserBase <|-- UserService
    TeamBase <|-- TeamService
    ProjectBoardBase <|-- ProjectBoardService

    DjangoViews --> UserService
    DjangoViews --> TeamService
    DjangoViews --> ProjectBoardService

    UserService --> JsonStore
    TeamService --> JsonStore
    ProjectBoardService --> JsonStore
```

### Request Flow

An incoming HTTP request is handled by Django, routed to the appropriate view, and passed to the corresponding service method. The service validates the request, performs the required operation, and interacts with the storage layer before returning a JSON response.

## 4. Technology Stack

| Technology | Purpose |
|---|---|
| Python | Application logic |
| Django | Backend framework and HTTP API layer |
| JSON | Local data persistence |
| unittest | Automated testing |

## 5. Project Structure

```text
factwise-python/
│
├── config/
│   ├── settings.py
│   ├── urls.py
│   └── wsgi.py
│
├── planner/
│   ├── apps.py
│   ├── exceptions.py
│   ├── services.py
│   ├── storage.py
│   ├── validation.py
│   ├── views.py
│   └── urls.py
│
├── tests/
│   ├── test_public_imports.py
│   ├── test_services.py
│   ├── test_regressions.py
│   └── test_views.py
│
├── db/
│   └── .gitkeep
│
├── out/
│   └── .gitkeep
│
├── user_base.py
├── team_base.py
├── project_board_base.py
├── manage.py
├── requirements.txt
├── ProblemStatement.md
└── README.md
```

### Main Components

- `services.py`: Concrete implementations of the supplied base classes and application business logic.
- `views.py`: Django request handling and API responses.
- `urls.py`: Application endpoint routing.
- `validation.py`: Input and field validation.
- `exceptions.py`: Application-specific exceptions.
- `storage.py`: JSON file persistence and storage operations.
- `tests/`: Service-level, regression, public-import, and HTTP API tests.

## 6. Setup and Execution

### Prerequisites

- Python 3.10 or later
- pip

### Installation

Clone or extract the project and navigate to its root directory.

Create and activate a virtual environment:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

Install the dependencies:

```powershell
python -m pip install -r requirements.txt
```

### Run Django Checks

```powershell
python manage.py check
```

### Start the Development Server

```powershell
python manage.py runserver
```

The development server will be available at:

`http://127.0.0.1:8000/`

The API endpoints are available under the `/api/` route.

## 7. API Operations

The application implements 18 operations through the three supplied base classes.

### User Operations

| Operation | Description |
|---|---|
| `create_user()` | Create a user |
| `list_users()` | Retrieve all users |
| `describe_user()` | Retrieve user details |
| `update_user()` | Update user information |
| `get_user_teams()` | Retrieve a user's teams |

### Team Operations

| Operation | Description |
|---|---|
| `create_team()` | Create a team |
| `list_teams()` | Retrieve all teams |
| `describe_team()` | Retrieve team details |
| `update_team()` | Update team information |
| `add_users_to_team()` | Add members |
| `remove_users_from_team()` | Remove members |
| `list_team_users()` | Retrieve team members |

### Project Board and Task Operations

| Operation | Description |
|---|---|
| `create_board()` | Create a board for a team |
| `close_board()` | Close a completed board |
| `add_task()` | Add a task to a board |
| `update_task_status()` | Update task progress |
| `list_boards()` | Retrieve team boards |
| `export_board()` | Generate a board report |

The HTTP interface exposes these operations through Django URL routes. The supplied base-class method signatures and JSON request/response contracts are maintained by the service implementations.

Refer to `planner/urls.py` for the exact endpoint paths and HTTP methods.

## 8. Data Storage and Design Decisions

### JSON File Persistence

The application uses local JSON file storage instead of a database.

- Persistent application data is stored inside `db/`.
- The storage layer handles reading and writing application records.
- Updates use temporary files and atomic replacement to reduce the risk of partially written data.
- Exported board reports are generated inside `out/`.

The storage implementation uses a process-local lock to coordinate concurrent operations within the same application process.

### Service-Based Design

The concrete service classes extend the supplied abstract base classes. This separates business logic from Django's HTTP request-handling layer and allows the service methods to be invoked independently of the web interface.

### Validation and Error Handling

Input validation and application-specific exceptions are handled separately from the service logic. The API layer translates application errors into appropriate HTTP responses.

## 9. Business Rules and Assumptions

The implementation enforces the constraints specified in the assessment, including:

- User names, team names, board names, and task titles must satisfy uniqueness constraints.
- Field lengths are validated.
- Team membership operations enforce the specified limits.
- Task assignees must satisfy team membership requirements.
- Tasks can only be added to open boards.
- Task statuses are restricted to `OPEN`, `IN_PROGRESS`, and `COMPLETE`.
- A board can only be closed when all its tasks are complete.
- Closed boards cannot be modified through task operations.

The following assumptions address areas that are not fully specified:

1. **Team administrator membership:** The team administrator is automatically included in the team's membership.
2. **Task-to-board association:** The supplied `add_task()` request does not define a `board_id`. The implementation identifies the eligible open board when there is exactly one candidate and supports an optional `board_id` when multiple candidates exist. Ambiguous requests without a board identifier are rejected.
3. **Member removal:** A member with incomplete tasks assigned to them cannot be removed from the team until those tasks are completed or otherwise resolved.
4. **User description:** The implementation handles the difference between the `description` and `display_name` fields according to the supplied method contracts.

These are implementation decisions made to preserve consistent application behavior.

## 10. Testing

The project includes automated tests covering service logic, validation, persistence, regression scenarios, and Django HTTP endpoints.

Run the test suite using:

```powershell
python -m unittest discover -s tests -v
```

Additional project checks:

```powershell
python manage.py check
python -m compileall -q .
```

The test coverage includes:

- User, team, board, and task operations.
- Invalid and missing input values.
- Duplicate records and field-length constraints.
- Team membership limits and consistency.
- Task assignment and status handling.
- Board closure conditions.
- JSON persistence and export functionality.
- HTTP methods, response codes, and error handling.

## 11. Limitations

- JSON file storage is intended for the scope of this assessment and is not a replacement for a production relational database.
- The storage lock coordinates operations within one process; it does not provide cross-process write coordination.
- The included Django development server configuration is intended for local assessment and development, not production deployment.



