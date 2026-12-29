import re
from PySide6.QtWidgets import QWidget, QVBoxLayout, QTextEdit, QPushButton, QTableView, QHeaderView, QLabel, QMessageBox, QSplitter
from PySide6.QtGui import QStandardItemModel, QStandardItem
from PySide6.QtCore import Qt

# A SELECT (optionally parenthesised, after leading comments) can be paged with LIMIT/OFFSET
SELECT_RE = re.compile(r'^(?:\s|--[^\n]*|#[^\n]*|/\*.*?\*/)*\(*\s*SELECT\b', re.IGNORECASE | re.DOTALL)
# The user's own LIMIT at the very end: "LIMIT count", "LIMIT offset, count" or "LIMIT count OFFSET offset"
TRAILING_LIMIT_RE = re.compile(r'\bLIMIT\s+(\d+)(?:\s*,\s*(\d+)|\s+OFFSET\s+(\d+))?$', re.IGNORECASE)

class QueryTab(QWidget):
    """A query editor and its results, bound to one open connection."""

    def __init__(self, connection_id, query_executor):
        super().__init__()

        self.connection_id = connection_id
        self.query_executor = query_executor

        # Initialize variables for pagination and sorting
        self.records_per_page = 1000
        self.base_query = None  # SELECT being paged, without the user's LIMIT
        self.user_offset = 0  # To hold user-defined offset
        self.user_limit = float('inf')  # To hold user-defined limit
        self.total_loaded = 0  # To track total loaded records
        self.all_records_loaded = True  # To check if all records are loaded
        self.current_sort_column = -1
        self.current_sort_order = Qt.AscendingOrder
        self.local_data = []  # Local storage for data

        layout = QVBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)

        # Editor on top, results below, with a draggable divider
        splitter = QSplitter(Qt.Vertical)

        editor_panel = QWidget()
        editor_layout = QVBoxLayout()
        editor_layout.setContentsMargins(0, 0, 0, 0)

        # SQL Query input
        self.query_text = QTextEdit()
        editor_layout.addWidget(self.query_text)

        # Execute Query Button
        self.execute_button = QPushButton("Execute Query")
        self.execute_button.clicked.connect(self.execute_query)
        editor_layout.addWidget(self.execute_button)

        editor_panel.setLayout(editor_layout)

        # Table for displaying results
        self.results_table = QTableView()

        # Model for displaying data
        self.model = QStandardItemModel(self)
        self.results_table.setModel(self.model)
        self.results_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)

        # Scroll detection for lazy loading
        self.results_table.verticalScrollBar().valueChanged.connect(self.on_scroll)

        # Header click detection for sorting
        self.results_table.horizontalHeader().sectionClicked.connect(self.on_header_click)

        # Enable Column Resizing
        self.results_table.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)

        splitter.addWidget(editor_panel)
        splitter.addWidget(self.results_table)
        splitter.setSizes([200, 400])
        layout.addWidget(splitter)

        # Row counts and statement results for this tab
        self.status_label = QLabel()
        layout.addWidget(self.status_label)

        self.setLayout(layout)

    def set_query(self, query):
        self.query_text.setPlainText(query)

    def execute_query(self):
        """Execute the query in the editor and load the first page of results."""
        # Reset the table and states before executing the query.
        # Mark everything loaded first so clearing the model can't trigger a lazy load.
        self.all_records_loaded = True
        self.model.clear()  # Clear the current model (removes all rows and headers)
        self.local_data.clear()  # Clear the local data list
        self.base_query = None
        self.user_offset = 0
        self.user_limit = float('inf')  # Default to no limit if not specified
        self.total_loaded = 0  # Reset the count of total loaded records
        self.current_sort_column = -1  # Reset sort column
        self.current_sort_order = Qt.AscendingOrder  # Reset sort order
        self.results_table.horizontalHeader().setSortIndicatorShown(False)
        self.status_label.clear()

        # Trailing semicolons would end the statement before the LIMIT we append
        query = re.sub(r'[\s;]+$', '', self.query_text.toPlainText())
        if not query:
            return

        # Anything other than a SELECT runs once, exactly as written
        if not SELECT_RE.match(query):
            self.run_query(query)
            return

        # Extract the user's LIMIT/OFFSET if present, and page within it
        limit_match = TRAILING_LIMIT_RE.search(query)
        if limit_match:
            count, comma_count, offset = limit_match.groups()
            if comma_count is not None:  # "LIMIT offset, count"
                offset, count = count, comma_count
            self.user_limit = int(count)
            self.user_offset = int(offset or 0)
            query = query[:limit_match.start()].rstrip()

        self.base_query = query
        self.all_records_loaded = False
        self.load_next_page()

    def load_next_page(self):
        """Fetch the next page of the current SELECT and append it to the table."""
        limit_to_load = min(self.records_per_page, self.user_limit - self.total_loaded)
        if limit_to_load <= 0:  # Only load if there's still data to load
            self.all_records_loaded = True
            return

        offset = self.user_offset + self.total_loaded
        result = self.run_query(f"{self.base_query} LIMIT {limit_to_load} OFFSET {offset}")

        # A short (or failed) page means there is nothing more to load
        if result is None or len(result) < limit_to_load:
            self.all_records_loaded = True

    def run_query(self, query):
        """Execute a query and append any rows it returns to the table.

        Returns the fetched rows, or None if the query failed or returned no result set.
        """
        try:
            result, column_names = self.query_executor.execute_query(query)
        except Exception as err:
            self.all_records_loaded = True
            QMessageBox.critical(self, "Query failed", str(err))
            return None

        if column_names is None:
            self.status_label.setText(f"Query OK, {result} row(s) affected")
            return None

        # If it's the initial load, set column names
        if self.model.columnCount() == 0:
            self.model.setHorizontalHeaderLabels(column_names)

        # Append new rows to the local data and the table
        self.local_data.extend(result)
        for row_data in result:
            self.model.appendRow(self.make_row(row_data))

        self.total_loaded += len(result)
        self.status_label.setText(f"{self.total_loaded} row(s) loaded")
        return result

    def make_row(self, row_data):
        """Build the table items for one record."""
        row_items = []
        for value in row_data:
            item = QStandardItem(str(value))
            # Ensure numerical values are set for sorting
            if isinstance(value, (int, float)):
                item.setData(value, Qt.EditRole)
            row_items.append(item)
        return row_items

    def on_scroll(self):
        """Detect when the user scrolls to the bottom and load more records."""
        if self.all_records_loaded:
            return

        scrollbar = self.results_table.verticalScrollBar()
        if scrollbar.maximum() > 0 and scrollbar.value() == scrollbar.maximum():
            # User scrolled to the bottom, load more records
            self.load_next_page()

    def on_header_click(self, index):
        """Handle sorting when a column header is clicked."""
        # Determine the current sorting order
        if self.current_sort_column == index:
            self.current_sort_order = Qt.DescendingOrder if self.current_sort_order == Qt.AscendingOrder else Qt.AscendingOrder
        else:
            self.current_sort_column = index
            self.current_sort_order = Qt.AscendingOrder

        # Sort the local data, keeping NULLs after the other values when ascending
        column = self.current_sort_column
        self.local_data.sort(
            key=lambda x: (x[column] is None, x[column]),
            reverse=self.current_sort_order == Qt.DescendingOrder
        )

        # Clear the model and repopulate it with sorted data
        self.model.setRowCount(0)  # Clear the model
        for row_data in self.local_data:
            self.model.appendRow(self.make_row(row_data))

        header = self.results_table.horizontalHeader()
        header.setSortIndicatorShown(True)
        header.setSortIndicator(self.current_sort_column, self.current_sort_order)
