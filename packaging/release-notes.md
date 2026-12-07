## What's new

JobPortal 1.0.0 is the version our team turns in for CMSC 495 7304. It has everything from 0.5.0, plus:

- **Tested end to end with a real AI.** A fictional student went from an empty install to a ranked list and two tailored
  applications on Claude Sonnet. The numbers are in the quality evidence, next to the tests, coverage and benchmarks.
- **Settings, AI shows the right numbers** as soon as it opens. It used to show 0 tokens until the next AI task.
- **The whole team is credited.** CONTRIBUTING.md and the license list everyone in the group, and a new contributions page
  shows what each person built.
- **Safer to change.** The tool that reads web pages for the AI now has a module of its own, apart from the rest of the
  AI code.
- **For people working on JobPortal:** start it with `JOBPORTAL_CLAUDE_CODE=1` to test on your own Claude plan through
  Claude Code instead of an API key. It's off for everyone else.

Download the file for your system and open it. There's nothing else to install.

| System | File | How to install |
|---|---|---|
| Windows 10 or 11 | `JobPortal-Windows-Setup.exe` | Double-click it. It installs JobPortal, adds Start menu and desktop shortcuts, and opens it. If SmartScreen warns, click More info, then Run anyway. |
| macOS (Apple Silicon) | `JobPortal-macOS.dmg` | Open it and drag JobPortal into Applications. If macOS blocks it, open System Settings, Privacy & Security, and click Open Anyway. |
| macOS (Intel) | `JobPortal-macOS-Intel.dmg` | The same, for Macs with an Intel processor. |
| Linux (x86_64) | `JobPortal-Linux-x86_64.AppImage` | Run `chmod +x` on it, then open it. The first run adds it to your app menu. |

Everything JobPortal needs comes inside the download, including PDF export. For the AI, connect one you already have: a
sign-in, an API key, or a model server on your own computer.

On Linux, JobPortal opens in its own window when Chrome, Edge, Chromium or Brave is installed. Otherwise it opens in a
browser tab.

The apps aren't code-signed yet, which is why each system warns the first time.
