from PySide6.QtWidgets import QHBoxLayout, QComboBox, QPushButton

from ui.widget.settings_form_style import FIELD_HEIGHT

class TemplateBar(QHBoxLayout):
    def __init__(self, on_template_selected=None):
        super().__init__()
        self.template_dropdown = QComboBox()
        self.template_dropdown.addItem("Select Template")
        
        if on_template_selected:
            self.template_dropdown.currentIndexChanged.connect(on_template_selected)
        
        self.btn_save = QPushButton("💾 Save")
        self.btn_new = QPushButton("➕ New")
        
        for control in (self.template_dropdown, self.btn_save, self.btn_new):
            control.setFixedHeight(FIELD_HEIGHT)

        self.addWidget(self.template_dropdown, 3)
        self.addWidget(self.btn_save, 1)
        self.addWidget(self.btn_new, 1)
