"""PyBlade UI: Combobox. A select you can search, run by Python: no script of its own.

    <pb-ui.combobox name="framework" :options="frameworks" prompt="Pick a framework" />

options is a list of strings, or of {"value", "label"}. What is picked is posted
with the form under `name`. https://ui.pyblade.com/components/combobox
"""

from pyblade import LiveComponent


class Combobox(LiveComponent):
    name: str = ""
    options: list = []
    value: str = ""
    query: str = ""
    open: bool = False
    prompt: str = "Select an option"
    search_prompt: str = "Search ..."
    empty: str = "Nothing found."

    def items(self):
        return [
            {"value": str(option), "label": str(option)}
            if not isinstance(option, dict)
            else {"value": str(option.get("value", "")), "label": str(option.get("label", option.get("value", "")))}
            for option in self.options
        ]

    def flip(self):
        self.open = not self.open
        self.query = ""

    def close(self):
        self.open = False
        self.query = ""

    def pick(self, index):
        items = self.items()
        if 0 <= int(index) < len(items):
            self.value = items[int(index)]["value"]
        self.close()

    def render(self):
        items = self.items()
        needle = self.query.strip().lower()
        shown = [
            {**item, "index": index}
            for index, item in enumerate(items)
            if not needle or needle in item["label"].lower()
        ]
        picked = next((item["label"] for item in items if item["value"] == self.value), "")
        return self.render_template(context={"shown": shown, "picked": picked})
