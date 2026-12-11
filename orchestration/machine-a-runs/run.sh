#!/usr/bin/env bash
# Usage: run.sh <RUN-ID> <MaxTurns> [Builtins]
export MSYS_NO_PATHCONV=1
B="${3:-developer}"
powershell -NoProfile -ExecutionPolicy Bypass -File 'C:\GitDev\apexai-os-meta\ki-basis\Goose&API\Invoke-GooseRun.ps1' -RepoWin 'C:\GitDev\Investment' -RepoWsl /mnt/c/GitDev/Investment -RunDir 'C:\GitDev\Investment\orchestration\machine-a-runs' -Run "$1" -MaxTurns "$2" -Builtins "$B" 2>&1 | tail -12
