@echo off
rem Starts the League Coach review page and the background queue that records and reviews new games.
rem Leave both windows open. The queue only records when the League client is idle and you have
rem not touched the keyboard or mouse for 5 minutes, because recording takes over the screen.
cd /d "%~dp0"
start "League Coach page" .venv\Scripts\python -m leaguecoach.web
start "League Coach queue" .venv\Scripts\python -u -m leaguecoach.batch --watch
