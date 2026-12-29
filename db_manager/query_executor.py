class QueryExecutor:
    def __init__(self, connection):
        self.connection = connection

    def execute_query(self, query):
        """Execute a query and raise on failure.

        Returns (rows, column_names) for statements that produce a result set,
        or (affected_row_count, None) for everything else.
        """
        # Connections can stay open for hours; reconnect if the server dropped this one
        self.connection.ping(reconnect=True, attempts=1)
        cursor = self.connection.cursor()
        try:
            cursor.execute(query)
            if cursor.description is not None:
                result = cursor.fetchall()
                column_names = [desc[0] for desc in cursor.description]
                return result, column_names  # Return data and column names
            self.connection.commit()
            return cursor.rowcount, None  # Return affected rows and None for columns
        finally:
            cursor.close()
