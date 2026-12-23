@echo off
rem Starts Basalt with the options in tuning/HANDOVER.md. Set ENGINE and MODEL to your own folders first.
rem   --kv int8                       E3  half the memory for each conversation
rem   --max-context 131072            E5  the longest prompt it can hold
rem   --max-running 2                 E4  jobs at once: measure 1, 2 and 4
rem   --conversation-cache-mib 6144   E2  keeps conversations in normal memory. Use 2048 or less with 32 GB of memory
rem   --vision dynamic                E9  graphics memory for pictures only when needed
rem   --idle-unload 900               E6  seconds of quiet before it unloads. 86400 while agents work all day
rem Guessing ahead is on by default (E1). Leave it on.
setlocal
set "ENGINE=C:\path\to\basalt"
set "MODEL=C:\path\to\model.basalt"
cd /d "%ENGINE%"
python -m serve.server --engine-bin "%ENGINE%\bin\basalt.exe" --model "%MODEL%" --alias my-model --kv int8 --max-context 131072 --max-running 2 --vision dynamic --conversation-cache-mib 6144 --lazy --idle-unload 900 --host 127.0.0.1 --port 8080
