# Release Notes

Notable changes are recorded here for each release. Versions follow `major.minor.patch`.

## [1.1.5]

- Refresh the compact interface, including responsive skill rows and clearer controls.
- Add verified portable updates for stable releases, preserving the existing Windows profile directory.

## [1.1.4] - 2026-10-16

### Reliability

- Roll back profile mutations when persistence fails and atomically replace JSON settings files.
- Check game focus more frequently while a key or mouse button is held.

## [1.1.3] - 2026-10-16

### Hotkey Recovery

- Preserve configured hotkey specs when initial registration fails, preventing rollback crashes when an applied shortcut is also unavailable.

## [1.1.2] - 2026-10-16

### UI Improvements

- Replace system message boxes and text prompts with localized dialogs that match the application theme.

## [1.1.1] - 2026-10-16

### Corrections

- Preserve the icon's full color palette in generated ICO files and portable executables.

## [1.1.0] - 2026-10-16

### New Features

- Vietnamese and English interface with a persistent language switch.
- Localized profile, skill, hotkey, validation, and status text.

## [1.0.0] - 2026-10-16

### Added

- Centralized application version in `VERSION`, displayed in the app and embedded in Windows executable metadata.
- Configurable skill slots, cooldowns, press modes, global hotkeys, and named profiles.
- Portable Windows build through `build.ps1`.

### Fixed

- Retain and retry key releases that Windows does not confirm; prevent new dispatch or shutdown while an input may remain held.
