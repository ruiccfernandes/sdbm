import sys
from PySide6.QtWidgets import QApplication
from gui.main_window import MainWindow

if __name__ == "__main__":
    app = QApplication(sys.argv)

    # Used for the config folder where saved connections are kept
    app.setApplicationName("sdbm")

    # Set the application style
    app.setStyle('Fusion')  # Set to Fusion style

    window = MainWindow()
    window.show()

    sys.exit(app.exec())