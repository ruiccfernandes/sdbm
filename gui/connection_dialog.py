from PySide6.QtWidgets import QDialog, QFormLayout, QLineEdit, QSpinBox, QCheckBox, QDialogButtonBox, QMessageBox
from db_manager.saved_connections import ConnectionProfile

class ConnectionDialog(QDialog):
    """Create or edit a saved connection."""

    def __init__(self, parent=None, profile=None, has_saved_password=False):
        super().__init__(parent)
        self.setWindowTitle("Edit Connection" if profile else "New Connection")

        self.name_input = QLineEdit()
        self.host_input = QLineEdit("localhost")
        self.port_input = QSpinBox()
        self.port_input.setRange(1, 65535)
        self.port_input.setValue(3306)
        self.user_input = QLineEdit()
        self.password_input = QLineEdit()
        self.database_input = QLineEdit()
        self.save_password_input = QCheckBox("Save password in the system keyring")
        self.save_password_input.setChecked(True)

        # Hide password
        self.password_input.setEchoMode(QLineEdit.Password)

        if profile:
            self.name_input.setText(profile.name)
            self.host_input.setText(profile.host)
            self.port_input.setValue(profile.port)
            self.user_input.setText(profile.user)
            self.database_input.setText(profile.database)
            self.save_password_input.setChecked(profile.save_password)
            if has_saved_password:
                self.password_input.setPlaceholderText("Unchanged")
        if not has_saved_password:
            self.password_input.setPlaceholderText("Asked when connecting if left empty")

        form = QFormLayout()
        form.addRow("Name", self.name_input)
        form.addRow("Host", self.host_input)
        form.addRow("Port", self.port_input)
        form.addRow("User", self.user_input)
        form.addRow("Password", self.password_input)
        form.addRow("", self.save_password_input)
        form.addRow("Database", self.database_input)

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

        self.setLayout(form)
        self.setMinimumWidth(360)

    def accept(self):
        if not self.name_input.text().strip() or not self.host_input.text().strip():
            QMessageBox.warning(self, "Missing details", "A connection needs a name and a host.")
            return
        super().accept()

    def password(self):
        """The password typed in the dialog, or None if the field was left empty."""
        return self.password_input.text() or None

    def apply_to(self, profile=None):
        """Write the entered details into the profile (a new one if none given) and return it."""
        if profile is None:
            profile = ConnectionProfile(name="", host="", user="", database="")
        profile.name = self.name_input.text().strip()
        profile.host = self.host_input.text().strip()
        profile.port = self.port_input.value()
        profile.user = self.user_input.text()
        profile.database = self.database_input.text()
        profile.save_password = self.save_password_input.isChecked()
        return profile
