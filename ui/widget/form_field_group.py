from PySide6.QtWidgets import QGridLayout, QLabel, QLineEdit

from ui.widget.settings_form_style import FIELD_HEIGHT


def field_label(text: str) -> QLabel:
    """The label shown above a box in the settings form."""
    return QLabel(text)


class FormFieldGroup:
    """Number fields (columns and rows), two per line, each with its label above the box.

    field_configs is {label: placeholder}, in the order shown. A field's saved name
    is its label in snake_case ("Employee ID Column" -> employee_id_column).
    """

    def __init__(self, field_configs, parent_layout):
        self.field_configs = {}  # key -> placeholder
        self.labels = {}         # key -> label
        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(2)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        for i, (attr, placeholder) in enumerate(field_configs.items()):
            field = self.create_fields(placeholder)
            key = self.snake_case(attr)
            self.field_configs[key] = placeholder
            self.labels[key] = attr
            setattr(self, f"field_{key}", field)
            row, col = (i // 2) * 3, i % 2
            grid.addWidget(field_label(attr), row, col)
            grid.addWidget(field, row + 1, col)
            grid.setRowMinimumHeight(row + 2, 8)  # space before the next pair
        parent_layout.addLayout(grid)

    def snake_case(self, text):
        return text.lower().replace(' ', '_')

    def for_each_field(self, callback):
        for key in self.field_configs.keys():
            field_name = f"field_{key}"
            field = getattr(self, field_name, None)
            if field:
                callback(key, field)

    def create_fields(self, placeholder):
        field = QLineEdit()
        field.setPlaceholderText(placeholder)
        field.setFixedHeight(FIELD_HEIGHT)
        return field

    def load_settings(self, settings):
        def set_field(key, field):
            if key in settings:
                field.setText(str(settings[key]))
        self.for_each_field(set_field)

    def clear_fields(self):
        self.for_each_field(lambda attr, field: field.clear())

    def get_field_values(self):
        values = {}
        def collect(key, field):
            values[key] = field.text().strip()
        self.for_each_field(collect)
        return values

    def validate_fields(self):
        for key in self.field_configs.keys():
            field_name = f"field_{key}"
            field = getattr(self, field_name, None)
            if field and field.text().strip() == "":
                return False, f"Please fill in the '{self.labels[key]}' field."
        return True, ""
