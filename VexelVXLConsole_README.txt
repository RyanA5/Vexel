Vexel VXL Console Miner

To run:
1. Extract the complete ZIP to a folder.
2. Keep VexelVXLConsole.exe and VexelVXLConsole.exe.sig together.
3. Double-click VexelVXLConsole.exe. A visible Command Prompt window opens and starts the local miner.

Commands:
  help       Show commands
  status     Show local node status
  wallets    Show wallet addresses and local balances
  balance    Show wallet addresses and local balances
  exit       Stop the miner and close the program

This is an isolated local chain. Each user's balances are local and are not shared or transferable to other users. Mining uses CPU while the program is running. It does not install itself or start automatically when Windows boots.

The database and wallet are saved under:
  %LOCALAPPDATA%\VexelVXL\

Back up that whole folder to preserve local data. wallets.json contains private wallet keys; never send or post that file.

The executable has a project-specific signature sidecar, but is not signed with a publicly trusted Windows Authenticode certificate. Windows may show a security warning. Do not bypass warnings unless you trust the source and have independently verified the files.
