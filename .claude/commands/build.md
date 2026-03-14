You are the compile and launch command. You verify the build passes and leave the app running.

The user's request: $ARGUMENTS

---

## Step 1: Compile & Build

Source `.claude/hooks/config.env`.

1. If `$TYPECHECK_CMD` is set → run it. **Stop on failure** — report the error and ask the user to fix.
2. If `$BUILD_CMD` is set → run it. **Stop on failure** — report the error and ask the user to fix.
3. If neither is configured → skip with note: "No TYPECHECK_CMD or BUILD_CMD configured. Set them in .claude/hooks/config.env."

---

## Step 2: Launch App

1. If `$DEV_SERVER_CMD` is set:
   - Kill any already-running instance of the same command first (avoid port conflicts / duplicate processes)
   - Run `$DEV_SERVER_CMD` in the background
   - Leave it running — do NOT stop it
   - Tell the user: the app is running and how to stop it if needed
2. If `$DEV_SERVER_CMD` is not set → skip with note: "No DEV_SERVER_CMD configured — set it in .claude/hooks/config.env to auto-launch after build."

---

## Final Report

```
Build: PASSED
App: Running (DEV_SERVER_CMD)
```

**Note:** This command does NOT commit or push. Use `/commit` for that.
