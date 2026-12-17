# Repository Guidelines

## Project Structure & Module Organization

`diablo_skill_controller.py` contains the Windows desktop app, including its Tkinter interface and input handling. Automated tests live in `tests/test_diablo_skill_controller.py`; image and icon assets are in `assets/`. `build.ps1` packages the app, while `VERSION` and `CHANGELOG.md` hold release information. Treat `build/` and `dist/` as generated output.

## Build, Test, and Development Commands

- `python diablo_skill_controller.py` starts the app on Windows (Python 3.10+).
- `python -m unittest discover -s tests -v` runs the test suite.
- `python -m pip install pyinstaller; .\build.ps1` installs the packager and creates `dist\SkillController.exe`. The script prefers `.venv\Scripts\python.exe` when available.

The app uses the Python standard library at runtime. It checks for Windows at startup, so run the app and its tests on Windows.

## Coding Style & Naming Conventions

Use four spaces for indentation, `snake_case` for functions and variables, `PascalCase` for classes, and uppercase names for constants. Keep platform interactions isolated in small helpers where practical. No formatter or linter configuration is checked in; follow the surrounding code style and keep changes focused.

## Testing Guidelines

Tests use the standard-library `unittest` framework. Add cases to `tests/test_diablo_skill_controller.py` with descriptive `test_...` names. The existing suite covers validation, persistence, input handling, and UI behavior using mocks and temporary files. No coverage threshold is configured.

## Commits and Pull Requests

This checkout has no Git history or PR template from which to infer a project-specific convention. Use concise, imperative commit subjects (for example, `Fix profile validation`). PRs should explain the user-visible change, list validation performed, link related issues when available, and include screenshots for UI changes. For releases, update `VERSION` and add a matching `CHANGELOG.md` entry.

## Multi-agent development

Use [the Skill Controller multi-agent workflow](docs/QUY-TRINH-SUBAGENT.md) to divide work, isolate patches, and verify the integrated result.
