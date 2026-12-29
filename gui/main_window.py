import os
from PySide6.QtWidgets import QMainWindow, QPushButton, QVBoxLayout, QWidget, QSplitter, QLabel, QLineEdit, QHBoxLayout, QMessageBox, QTreeWidget, QTreeWidgetItem, QTabWidget, QToolButton, QInputDialog, QDialog
from PySide6.QtGui import QIcon, QPixmap, QPainter, QColor, QFont
from PySide6.QtCore import Qt, QStandardPaths
from db_manager.connection import DatabaseConnection
from db_manager.query_executor import QueryExecutor
from db_manager.saved_connections import ConnectionStore
from gui.connection_dialog import ConnectionDialog
from gui.query_tab import QueryTab

# Tree item data: every item knows its connection; table items also know their table
PROFILE_ROLE = Qt.UserRole
TABLE_ROLE = Qt.UserRole + 1

def dot_icon(color):
    """A small filled circle, used to show whether a connection is open."""
    pixmap = QPixmap(12, 12)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor(color))
    painter.drawEllipse(1, 1, 10, 10)
    painter.end()
    return QIcon(pixmap)

class MainWindow(QMainWindow):
    def __init__(self, store=None):
        super().__init__()

        # Saved connection profiles
        if store is None:
            config_dir = QStandardPaths.writableLocation(QStandardPaths.AppConfigLocation)
            store = ConnectionStore(os.path.join(config_dir, "connections.json"))
            try:
                store.load()
            except ValueError as err:
                QMessageBox.warning(self, "Saved connections", str(err))
        self.store = store

        # Open connections and their tables, by profile id
        self.open_connections = {}
        self.open_tables = {}

        self.open_icon = dot_icon("#2e9e44")
        self.closed_icon = dot_icon("#9e9e9e")

        # Setup UI
        self.setWindowTitle("Simple Database Manager")
        self.setGeometry(100, 100, 1000, 600)

        # Create a QSplitter to divide the window into two resizable sections (left and right)
        splitter = QSplitter(Qt.Horizontal)

        # Left panel: saved connections, each expanding to its tables once open
        left_panel = QWidget()
        left_layout = QVBoxLayout()

        self.connections_tree = QTreeWidget()
        self.connections_tree.setHeaderHidden(True)
        self.connections_tree.itemClicked.connect(self.tree_item_clicked)
        self.connections_tree.itemDoubleClicked.connect(self.tree_item_double_clicked)
        self.connections_tree.currentItemChanged.connect(self.update_buttons)
        left_layout.addWidget(QLabel("Connections"))
        left_layout.addWidget(self.connections_tree)

        self.new_button = QPushButton("New")
        self.edit_button = QPushButton("Edit")
        self.delete_button = QPushButton("Delete")
        self.open_button = QPushButton("Open")
        self.close_button = QPushButton("Close")
        self.refresh_button = QPushButton("Refresh")
        self.new_button.clicked.connect(self.new_connection)
        self.edit_button.clicked.connect(self.edit_connection)
        self.delete_button.clicked.connect(self.delete_connection)
        self.open_button.clicked.connect(self.open_selected_connection)
        self.close_button.clicked.connect(self.close_selected_connection)
        self.refresh_button.clicked.connect(self.refresh_selected_tables)

        for buttons in ((self.new_button, self.edit_button, self.delete_button),
                        (self.open_button, self.close_button, self.refresh_button)):
            row = QHBoxLayout()
            for button in buttons:
                row.addWidget(button)
            left_layout.addLayout(row)

        left_panel.setLayout(left_layout)

        # Right panel: one query tab per editor, each bound to an open connection
        self.tabs = QTabWidget()
        self.tabs.setTabsClosable(True)
        self.tabs.setMovable(True)
        self.tabs.setDocumentMode(True)
        self.tabs.tabCloseRequested.connect(self.close_tab)

        new_tab_button = QToolButton()
        new_tab_button.setText("+")
        new_tab_button.setToolTip("New query tab")
        new_tab_button.clicked.connect(self.new_query_tab)
        self.tabs.setCornerWidget(new_tab_button, Qt.TopRightCorner)

        # Add the left and right panels to the splitter
        splitter.addWidget(left_panel)
        splitter.addWidget(self.tabs)
        splitter.setSizes([250, 750])  # Set initial sizes

        # Set the splitter as the central widget
        self.setCentralWidget(splitter)

        self.populate_tree()

    # Connections tree

    def populate_tree(self, select_id=None):
        """Rebuild the tree from the saved profiles and the open connections."""
        self.connections_tree.clear()
        for profile in self.store.profiles:
            item = QTreeWidgetItem([profile.name])
            item.setData(0, PROFILE_ROLE, profile.id)
            item.setToolTip(0, profile.describe())
            self.connections_tree.addTopLevelItem(item)
            self.update_tree_item(item)
            if profile.id == select_id:
                self.connections_tree.setCurrentItem(item)
        self.update_buttons()

    def update_tree_item(self, item):
        """Refresh a connection's icon and table list to match its state."""
        profile_id = item.data(0, PROFILE_ROLE)
        is_open = profile_id in self.open_connections
        item.setIcon(0, self.open_icon if is_open else self.closed_icon)
        font = item.font(0)
        font.setBold(is_open)
        item.setFont(0, font)

        item.takeChildren()
        for table_name in self.open_tables.get(profile_id, []):
            child = QTreeWidgetItem([table_name])
            child.setData(0, PROFILE_ROLE, profile_id)
            child.setData(0, TABLE_ROLE, table_name)
            item.addChild(child)
        item.setExpanded(is_open)

    def find_tree_item(self, profile_id):
        for index in range(self.connections_tree.topLevelItemCount()):
            item = self.connections_tree.topLevelItem(index)
            if item.data(0, PROFILE_ROLE) == profile_id:
                return item
        return None

    def selected_profile(self):
        item = self.connections_tree.currentItem()
        return self.store.get(item.data(0, PROFILE_ROLE)) if item else None

    def update_buttons(self):
        profile = self.selected_profile()
        is_open = profile is not None and profile.id in self.open_connections
        self.edit_button.setEnabled(profile is not None)
        self.delete_button.setEnabled(profile is not None)
        self.open_button.setEnabled(profile is not None)
        self.open_button.setText("New Tab" if is_open else "Open")
        self.close_button.setEnabled(is_open)
        self.refresh_button.setEnabled(is_open)

    def tree_item_clicked(self, item):
        """Clicking a table puts a SELECT for it in a tab on that table's connection."""
        table_name = item.data(0, TABLE_ROLE)
        if table_name is None:
            return
        tab = self.tab_for_connection(item.data(0, PROFILE_ROLE))
        quoted_name = table_name.replace('`', '``')
        tab.set_query(f"SELECT * FROM `{quoted_name}`")

    def tree_item_double_clicked(self, item):
        """Double-clicking a connection opens it, or opens another tab if it's already open."""
        if item.data(0, TABLE_ROLE) is None:
            self.open_connection(self.store.get(item.data(0, PROFILE_ROLE)))

    # Saved connections

    def new_connection(self):
        dialog = ConnectionDialog(self)
        if dialog.exec() != QDialog.Accepted:
            return
        profile = dialog.apply_to()
        self.store.add(profile)
        self.save_password(profile, dialog.password())
        self.populate_tree(select_id=profile.id)

    def edit_connection(self):
        profile = self.selected_profile()
        if profile is None:
            return
        has_saved_password = self.store.get_password(profile) is not None
        dialog = ConnectionDialog(self, profile, has_saved_password)
        if dialog.exec() != QDialog.Accepted:
            return
        dialog.apply_to(profile)
        self.store.update()
        if not profile.save_password:
            self.store.forget_password(profile)
        elif dialog.password() is not None:
            self.save_password(profile, dialog.password())

        # Keep tab titles in step with the name
        for index in range(self.tabs.count()):
            if self.tabs.widget(index).connection_id == profile.id:
                self.tabs.setTabText(index, profile.name)
        self.populate_tree(select_id=profile.id)
        if profile.id in self.open_connections:
            self.statusBar().showMessage(f"Close and reopen {profile.name} to use the new settings")

    def delete_connection(self):
        profile = self.selected_profile()
        if profile is None:
            return
        answer = QMessageBox.question(self, "Delete connection",
                                      f"Delete the saved connection \"{profile.name}\"?")
        if answer != QMessageBox.Yes:
            return
        self.close_connection(profile)
        self.store.remove(profile)
        self.populate_tree()

    def save_password(self, profile, password):
        """Store the password if the profile asks for it, warning if the keyring is unavailable."""
        if not profile.save_password or password is None:
            return
        try:
            self.store.set_password(profile, password)
        except Exception as err:
            QMessageBox.warning(self, "Password not saved",
                                f"The system keyring could not save the password, "
                                f"so you'll be asked for it when connecting.\n\n{err}")

    # Open connections

    def open_selected_connection(self):
        profile = self.selected_profile()
        if profile is not None:
            self.open_connection(profile)

    def open_connection(self, profile):
        """Connect (if not connected yet) and open a query tab for the connection."""
        if profile.id in self.open_connections:
            self.open_query_tab(profile.id)
            return

        password = self.store.get_password(profile)
        password_was_saved = password is not None
        if password is None:
            password, ok = QInputDialog.getText(self, "Password", f"Password for {profile.describe()}:",
                                                QLineEdit.Password)
            if not ok:
                return

        db_connection = DatabaseConnection()
        try:
            db_connection.connect(host=profile.host, port=profile.port, user=profile.user,
                                  password=password, database=profile.database)
        except Exception as err:
            QMessageBox.critical(self, "Connection failed", f"{profile.name}: {err}")
            return
        self.open_connections[profile.id] = db_connection

        # Remember a password typed in for a profile that wants it saved
        if profile.save_password and not password_was_saved:
            self.save_password(profile, password)

        self.load_tables(profile.id)
        self.update_tree_item(self.find_tree_item(profile.id))
        self.update_buttons()
        self.open_query_tab(profile.id)
        self.statusBar().showMessage(f"Connected to {profile.name}")

    def load_tables(self, profile_id):
        """Read the table list of an open connection."""
        executor = QueryExecutor(self.open_connections[profile_id].connection)
        query = "SELECT table_name FROM information_schema.tables WHERE table_schema = DATABASE()"
        try:
            result, _ = executor.execute_query(query)
        except Exception as err:
            QMessageBox.critical(self, "Could not list tables", str(err))
            result = []
        self.open_tables[profile_id] = sorted(table[0] for table in result)

    def refresh_selected_tables(self):
        profile = self.selected_profile()
        if profile is None or profile.id not in self.open_connections:
            return
        self.load_tables(profile.id)
        self.update_tree_item(self.find_tree_item(profile.id))

    def close_selected_connection(self):
        profile = self.selected_profile()
        if profile is not None:
            self.close_connection(profile)

    def close_connection(self, profile):
        """Close the connection and every tab that uses it."""
        db_connection = self.open_connections.pop(profile.id, None)
        if db_connection is None:
            return
        for index in reversed(range(self.tabs.count())):
            if self.tabs.widget(index).connection_id == profile.id:
                self.close_tab(index)
        db_connection.close()
        self.open_tables.pop(profile.id, None)

        item = self.find_tree_item(profile.id)
        if item is not None:
            self.update_tree_item(item)
        self.update_buttons()
        self.statusBar().showMessage(f"Closed {profile.name}")

    def closeEvent(self, event):
        for db_connection in self.open_connections.values():
            db_connection.close()
        self.open_connections.clear()
        super().closeEvent(event)

    # Query tabs

    def open_query_tab(self, profile_id):
        """Add a query tab on an open connection and switch to it."""
        profile = self.store.get(profile_id)
        tab = QueryTab(profile_id, QueryExecutor(self.open_connections[profile_id].connection))
        index = self.tabs.addTab(tab, self.open_icon, profile.name)
        self.tabs.setTabToolTip(index, profile.describe())
        self.tabs.setCurrentIndex(index)
        tab.query_text.setFocus()
        return tab

    def tab_for_connection(self, profile_id):
        """The current tab if it uses this connection, else its first tab, else a new one."""
        current = self.tabs.currentWidget()
        if current is not None and current.connection_id == profile_id:
            return current
        for index in range(self.tabs.count()):
            if self.tabs.widget(index).connection_id == profile_id:
                self.tabs.setCurrentIndex(index)
                return self.tabs.widget(index)
        return self.open_query_tab(profile_id)

    def new_query_tab(self):
        """Open another tab on the current tab's connection, or on the selected one."""
        current = self.tabs.currentWidget()
        if current is not None:
            self.open_query_tab(current.connection_id)
            return
        profile = self.selected_profile()
        if profile is None:
            QMessageBox.information(self, "No connection", "Select a connection first.")
            return
        self.open_connection(profile)

    def close_tab(self, index):
        """Close a tab. The connection itself stays open."""
        tab = self.tabs.widget(index)
        self.tabs.removeTab(index)
        tab.deleteLater()
