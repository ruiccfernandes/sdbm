import mysql.connector

class DatabaseConnection:
    def __init__(self):
        self.connection = None

    def connect(self, host, user, password, database, port=3306):
        """Open the connection. Raises mysql.connector.Error if it fails."""
        self.connection = mysql.connector.connect(
            host=host,
            port=port,
            user=user,
            password=password,
            database=database
        )

    def close(self):
        if self.connection and self.connection.is_connected():
            self.connection.close()
