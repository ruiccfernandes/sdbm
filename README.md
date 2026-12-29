# sdbm
Simple Database Manager

This is a database management software built with PySide6 for managing MySQL databases.

## Features
- Save connections to MySQL databases and keep several open at the same time.
- Browse the tables of each open connection.
- Execute SQL queries in tabs, each bound to one connection.
- Display results for SELECT queries, loading more rows as you scroll.

## Installation

1. Clone the repository:
   ```bash
   git clone https://github.com/ruiccfernandes/sdbm.git
   cd sdbm
   ```

2. Create a virtual environment and install the dependencies (Python 3.10 or newer):
   ```bash
   python3 -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   ```

   On Ubuntu or Debian with X11, Qt also needs one system package: `sudo apt install libxcb-cursor0`.

3. Run the application:
   ```bash
   python main.py
   ```

## Connections

Use **New** to save a connection, then double-click it (or select it and press **Open**) to connect. Each open connection lists its tables; clicking a table puts a `SELECT` for it in a query tab on that connection. Press **+** for another tab on the same connection. Closing a tab keeps the connection open; **Close** disconnects it and closes its tabs.

Connection details are saved in `connections.json` in your user config folder (for example `~/.config/sdbm/` on Linux). Passwords are never written to that file. If **Save password** is ticked they are stored in the system keyring (GNOME Keyring/KWallet, macOS Keychain or Windows Credential Manager); otherwise you are asked for the password each time you connect.
