@echo off
cd /d "%~dp0"
call "%~dp0Start ManualGraph.cmd" --data "%~dp0examples\arduino-official\arduino-official.json" --db "%~dp0data\arduino-official.rl" %*
