"""PyBlade UI: Data table. Rows from Python, searched, sorted and paged by Python: no script of its own.

    <pb-ui.data-table :columns="columns" :rows="invoices" :per_page="5" />

columns is a list of {"key", "label"}, and each row a dict with those keys.
https://ui.pyblade.com/components/data-table
"""

from pyblade import LiveComponent


class DataTable(LiveComponent):
    columns: list = []
    rows: list = []
    search: str = ""
    sort: str = ""
    descending: bool = False
    page: int = 1
    per_page: int = 5
    search_prompt: str = "Search ..."

    def sort_by(self, key):
        if self.sort == key:
            self.descending = not self.descending
        else:
            self.sort, self.descending = key, False
        self.page = 1

    def go(self, page):
        self.page = int(page)

    def render(self):
        keys = [column.get("key") for column in self.columns]
        needle = self.search.strip().lower()
        found = [row for row in self.rows if not needle or any(needle in str(row.get(key, "")).lower() for key in keys)]

        if self.sort in keys:
            found.sort(key=lambda row: (row.get(self.sort) is None, row.get(self.sort)), reverse=self.descending)

        per_page = max(1, int(self.per_page))
        pages = max(1, -(-len(found) // per_page))
        self.page = min(max(1, int(self.page)), pages)
        start = (self.page - 1) * per_page
        shown = found[start : start + per_page]

        return self.render_template(
            context={
                "shown": [[row.get(key, "") for key in keys] for row in shown],
                "total": len(found),
                "pages": pages,
                "first": start + 1 if found else 0,
                "last": start + len(shown),
            }
        )
