# Auto Skill update preview

This prerelease is for testing the Windows portable updater, not for normal use.

- Download and run AutoSkill-Preview-Start.exe (1.1.4). Extract or copy it to a writable folder if needed.
- In About, choose Check for updates or wait for the background check. When version 1.1.5 is ready, choose Install and restart.
- The same file reopens as 1.1.5. The preview uses separate profiles and settings under %APPDATA%\AutoSkill-UpdatePreview.
- AutoSkill.exe is the 1.1.5 update payload. Do not download it first when testing the full flow.
- Only this preview reads the v1.1.5-preview.1 GitHub prerelease. Do not use this as the base for a stable build.
- Both binaries come from this source; the starter is built with VERSION set to 1.1.4.
