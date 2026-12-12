@echo off
rem Windows launcher for the tools\*.sh scripts (runs them in Git Bash, not WSL).
rem   tools\run.cmd setup            = bash tools/setup.sh
rem   tools\run.cmd setup --no-link
rem   tools\run.cmd build 01
rem   tools\run.cmd save_key
rem   tools\run.cmd link_claude_data
rem   tools\run.cmd venv                         = build .venv (isolated python3 + requirements)
rem   tools\run.cmd render_ep.py episodes/01 all  = python3 tools/render_ep.py ... from .venv
rem Works from PowerShell and cmd, with no change to the PowerShell execution policy.
setlocal
set "ROOT=%~dp0.."
if "%~1"=="" (
  echo usage: tools\run.cmd ^<setup^|build^|save_key^|link_claude_data^|venv^|name.py^> [args]
  exit /b 2
)
set "BASH="
for %%G in ("%ProgramFiles%\Git\bin\bash.exe" "%LOCALAPPDATA%\Programs\Git\bin\bash.exe" "%ProgramFiles(x86)%\Git\bin\bash.exe") do if not defined BASH if exist "%%~G" set "BASH=%%~G"
if not defined BASH for /f "delims=" %%G in ('where git 2^>nul') do if not defined BASH if exist "%%~dpG..\bin\bash.exe" set "BASH=%%~dpG..\bin\bash.exe"
if not defined BASH (
  echo Git Bash not found. Install it: winget install Git.Git
  exit /b 1
)
set "NAME=%~n1"
set "EXT=%~x1"
shift
set "ARGS="
:collect
if "%~1"=="" goto run
set ARGS=%ARGS% "%~1"
shift
goto collect
:run
cd /d "%ROOT%"
if /i not "%EXT%"==".py" goto sh
if not exist ".venv\Scripts\python3.exe" (
  echo .venv is missing. Build it first: tools\run.cmd venv
  exit /b 1
)
set PYTHONUTF8=1
".venv\Scripts\python3.exe" "tools\%NAME%.py" %ARGS%
exit /b %ERRORLEVEL%
:sh
"%BASH%" "tools/%NAME%.sh" %ARGS%
exit /b %ERRORLEVEL%
