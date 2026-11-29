"""PyBlade UI: Calendar. A month to pick a day from, run by Python: no script of its own.

    <pb-ui.calendar name="due" value="2026-12-24" />

The day picked is posted with the form under `name`, as YYYY-MM-DD.
https://ui.pyblade.com/components/calendar
"""

import calendar
from datetime import date

from pyblade import LiveComponent


class Calendar(LiveComponent):
    name: str = ""
    value: str = ""
    year: int = 0
    month: int = 0
    first_weekday: int = 0  # 0 is Monday, 6 is Sunday

    def _shown(self):
        if not self.year or not self.month:
            try:
                start = date.fromisoformat(self.value) if self.value else date.today()
            except ValueError:
                start = date.today()
            self.year, self.month = start.year, start.month
        return self.year, self.month

    def previous(self):
        year, month = self._shown()
        self.year, self.month = (year - 1, 12) if month == 1 else (year, month - 1)

    def next(self):
        year, month = self._shown()
        self.year, self.month = (year + 1, 1) if month == 12 else (year, month + 1)

    def pick(self, day):
        try:
            picked = date.fromisoformat(day)
        except (TypeError, ValueError):
            return
        self.value = picked.isoformat()
        self.year, self.month = picked.year, picked.month

    def render(self):
        year, month = self._shown()
        today = date.today().isoformat()
        weeks = [
            [
                {
                    "iso": day.isoformat(),
                    "day": day.day,
                    "outside": day.month != month,
                    "today": day.isoformat() == today,
                    "picked": day.isoformat() == self.value,
                }
                for day in week
            ]
            for week in calendar.Calendar(self.first_weekday).monthdatescalendar(year, month)
        ]
        names = [calendar.day_abbr[(self.first_weekday + i) % 7][:2] for i in range(7)]
        return self.render_template(
            context={
                "weeks": weeks,
                "weekdays": names,
                "title": f"{calendar.month_name[month]} {year}",
            }
        )
