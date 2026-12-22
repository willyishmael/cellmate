import json

from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush, QColor, QFont, QPalette
from PySide6.QtWidgets import (
    QApplication, QFileDialog, QGridLayout, QHBoxLayout, QInputDialog, QLineEdit, QMessageBox,
    QPushButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
)

from ui.widget import theme
from ui.widget.card import (
    NARROW_WIDTH, PAGE_MARGINS, Badge, Card, ChipRow, apply_card_style, label, line, page_header, scroll,
)
from view_model.template_list import (
    duplicate_keys, group_templates, list_name, setting_sections, type_label,
)
from view_model.template_view_model import TemplateViewModel

# template_type -> badge colour (light mode, dark mode)
TYPE_COLOURS = {
    "attendance": ("#1d6fd1", "#6aa9f5"),
    "overtime": ("#c26a00", "#ffae57"),
    "overtime_optdrv": ("#7b4bc4", "#b794f0"),
    "hris_attendance": ("#0f8a7e", "#4fd1c1"),
    "hris_overtime": ("#0f8a7e", "#4fd1c1"),
}
INDEX_ROLE = Qt.UserRole  # a list item's index into the view model's templates
DUPLICATE_TIP = "Another template has the same name and type. Edit and Delete act on the first one."


class TemplatePage(QWidget):
    """All templates, grouped by type, with the selected one's settings in a card."""

    def __init__(self, template_vm: TemplateViewModel):
        super().__init__()
        self.vm = template_vm
        self.selected: int | None = None  # index into self.vm.get_templates()
        self.narrow = False
        apply_card_style(self)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(*PAGE_MARGINS)
        layout.setSpacing(14)

        header, titles = page_header("Templates", "")
        self.count_label = titles.itemAt(1).widget()
        self.btn_import = QPushButton("⬇ Import")
        self.btn_export = QPushButton("⬆ Export all")
        header.addWidget(self.btn_import, 0, Qt.AlignTop)
        header.addWidget(self.btn_export, 0, Qt.AlignTop)
        layout.addLayout(header)

        body = QHBoxLayout()
        body.setSpacing(16)

        # The list
        self.list_card = Card()
        self.search = QLineEdit()
        self.search.setPlaceholderText("🔍 Search templates")
        self.search.setClearButtonEnabled(True)
        self.list_card.body.addWidget(self.search)
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setRootIsDecorated(False)
        self.tree.setIndentation(0)
        self.tree.setFocusPolicy(Qt.NoFocus)
        self.list_card.body.addWidget(self.tree, 1)
        body.addWidget(self.list_card)

        # The selected template
        self.detail_card = Card()
        top = QHBoxLayout()
        top.setSpacing(10)
        self.name_label = label("", "CardTitle")
        self.type_badge = Badge()
        top.addWidget(self.name_label)
        top.addWidget(self.type_badge)
        top.addStretch(1)
        self.btn_edit = QPushButton("✎ Edit")
        self.btn_delete = QPushButton("Delete")
        self.btn_delete.setObjectName("Danger")
        top.addWidget(self.btn_edit)
        top.addWidget(self.btn_delete)
        self.detail_card.body.addLayout(top)
        self.divider = line()
        self.detail_card.body.addWidget(self.divider)
        self.empty_label = label("Select a template to see its settings.", "Muted")
        self.detail_card.body.addWidget(self.empty_label)
        self.details = QWidget()
        self.details_layout = QVBoxLayout(self.details)
        self.details_layout.setContentsMargins(0, 4, 0, 0)
        self.details_layout.setSpacing(10)
        self.detail_card.body.addWidget(scroll(self.details), 1)
        body.addWidget(self.detail_card, 1)

        layout.addLayout(body, 1)

        self.btn_edit.clicked.connect(self.edit_template)
        self.btn_delete.clicked.connect(self.delete_template)
        self.btn_export.clicked.connect(self.export_templates)
        self.btn_import.clicked.connect(self.import_templates)
        self.search.textChanged.connect(lambda _: self._fill_tree())
        self.tree.currentItemChanged.connect(self._on_current_changed)
        self.vm.templates_changed.connect(self.refresh_table)
        theme.on_mode_change(self, self._fill_tree)  # group headings and duplicate marks use palette colours

        self._set_list_width()
        self.refresh_table()

    # --- the list ---

    def refresh_table(self):
        """Reload the list after the templates change. Keeps the selection when it still exists."""
        n = len(self.vm.get_templates())
        self.count_label.setText(f"{n} template{'s' if n != 1 else ''}. Pick one to see its settings.")
        if self.selected is not None and self.selected >= n:
            self.selected = None
        self._fill_tree()

    def _fill_tree(self):
        templates = self.vm.get_templates()
        dupes = duplicate_keys(templates)
        muted = QBrush(QApplication.palette().color(QPalette.PlaceholderText))
        warn = QBrush(QColor(theme.tone("warn")))
        heading_font = QFont(self.tree.font())
        heading_font.setBold(True)
        heading_font.setPointSizeF(heading_font.pointSizeF() * 0.8)

        self.tree.blockSignals(True)
        self.tree.clear()
        current = None
        groups = group_templates(templates, self.search.text())
        for heading, indexes in groups:
            group = QTreeWidgetItem([f"{heading.upper()}  ·  {len(indexes)}"])
            group.setFlags(Qt.ItemIsEnabled)
            group.setFont(0, heading_font)
            group.setForeground(0, muted)
            self.tree.addTopLevelItem(group)
            for i in indexes:
                t = templates[i]
                item = QTreeWidgetItem([list_name(t)])
                item.setData(0, INDEX_ROLE, i)
                if (t.name, t.template_type) in dupes:
                    item.setText(0, f"{list_name(t)}    ⚠ duplicate")
                    item.setForeground(0, warn)
                    item.setToolTip(0, DUPLICATE_TIP)
                group.addChild(item)
                if i == self.selected:
                    current = item
            group.setExpanded(True)
        if not groups:
            none = QTreeWidgetItem(["No templates match."])
            none.setFlags(Qt.NoItemFlags)
            none.setForeground(0, muted)
            self.tree.addTopLevelItem(none)
        self.tree.setCurrentItem(current)
        if current is None:
            self.tree.clearSelection()
        self.tree.blockSignals(False)
        self._show_selected(current)

    def _on_current_changed(self, item, _previous):
        if item is None or item.data(0, INDEX_ROLE) is None:
            return  # a group heading
        self.selected = item.data(0, INDEX_ROLE)
        self._show_selected(item)

    def _select_index(self, index: int | None):
        self.selected = index
        self._fill_tree()

    # --- the selected template ---

    def _show_selected(self, item):
        for i in range(self.tree.topLevelItemCount()):
            group = self.tree.topLevelItem(i)
            for j in range(group.childCount()):
                child = group.child(j)
                f = child.font(0)
                f.setBold(child is item)
                child.setFont(0, f)

        self._clear_details()
        templates = self.vm.get_templates()
        template = templates[self.selected] if item is not None and self.selected is not None else None
        has = template is not None
        for w in (self.name_label, self.type_badge, self.btn_edit, self.btn_delete, self.divider, self.details):
            w.setVisible(has)
        self.empty_label.setVisible(not has)
        if not has:
            return

        self.name_label.setText(template.name)
        self.type_badge.set_badge(type_label(template.template_type),
                                  TYPE_COLOURS.get(template.template_type, "muted"))
        s = setting_sections(template.settings, template.template_type)
        add = self.details_layout.addWidget
        if s.layout:
            add(label("LAYOUT", "Section"))
            grid = QGridLayout()
            grid.setHorizontalSpacing(18)
            grid.setVerticalSpacing(8)
            half = len(s.layout) if self.narrow else (len(s.layout) + 1) // 2
            for i, (name, value) in enumerate(s.layout):
                row, col = (i, 0) if i < half else (i - half, 2)
                grid.addWidget(label(name, "Muted"), row, col)
                grid.addWidget(label(value, "Value"), row, col + 1)
            grid.setColumnStretch(1, 1)
            grid.setColumnStretch(3, 1)
            self.details_layout.addLayout(grid)
        if s.company_codes is not None:
            add(label("COMPANY CODES", "Section"))
            add(ChipRow([f"✓ {c}" for c in s.company_codes] or ["(none ticked)"]))
        for name, values in s.lists:
            add(label(name.upper(), "Section"))
            add(ChipRow(values or ["(none)"]))
        if s.options:
            add(label("OPTIONS", "Section"))
            for name, on in s.options:
                add(label(f"{name}: <b>{'Yes' if on else 'No'}</b>"))
        self.details_layout.addStretch(1)

    def _clear_details(self):
        def clear(layout):
            while layout.count():
                item = layout.takeAt(0)
                if item.widget():
                    item.widget().deleteLater()
                elif item.layout():
                    clear(item.layout())
        clear(self.details_layout)

    # --- width ---

    def resizeEvent(self, event):
        super().resizeEvent(event)
        narrow = event.size().width() < NARROW_WIDTH
        if narrow != self.narrow:
            self.narrow = narrow
            self._set_list_width()
            self._fill_tree()  # the Layout section changes between one and two columns

    def _set_list_width(self):
        self.list_card.setFixedWidth(250 if self.narrow else 330)

    # --- actions ---

    def _selected_template(self):
        if self.selected is None:
            QMessageBox.warning(self, "No Selection", "Select a template first.")
            return None
        return self.vm.get_templates()[self.selected]

    def edit_template(self):
        template = self._selected_template()
        if template is None:
            return
        text, ok = QInputDialog.getMultiLineText(self, "Edit Template", f"Edit settings for {template.name}", json.dumps(template.to_dict(), indent=2))
        if ok:
            try:
                data = json.loads(text)
                # Use dict identifier (name + template_type) to locate the template
                identifier = {"name": template.name, "template_type": template.template_type}
                self.vm.update_template(identifier, name=data.get('name'), template_type=data.get('template_type'), settings=data.get('settings'))
                # Select the updated template (by its new name and type)
                new_name = data.get('name') or template.name
                new_type = data.get('template_type') or template.template_type
                templates = self.vm.get_templates()
                found = next((i for i, t in enumerate(templates)
                              if t.name == new_name and t.template_type == new_type), None)
                self._select_index(found)
            except Exception as e:
                QMessageBox.critical(self, "Invalid JSON", str(e))

    def delete_template(self):
        template = self._selected_template()
        if template is None:
            return
        reply = QMessageBox.question(self, "Delete Template", f"Delete template '{template.name}'?", QMessageBox.Yes | QMessageBox.No)
        if reply == QMessageBox.Yes:
            # The next template in the list takes the selection, or the one before if it was last
            visible = [i for _, indexes in group_templates(self.vm.get_templates(), self.search.text()) for i in indexes]
            pos = visible.index(self.selected) if self.selected in visible else -1
            try:
                self.vm.delete_template({"name": template.name, "template_type": template.template_type})
            except Exception as e:
                QMessageBox.critical(self, "Delete Failed", str(e))
                return
            visible = [i for _, indexes in group_templates(self.vm.get_templates(), self.search.text()) for i in indexes]
            self._select_index(visible[min(pos, len(visible) - 1)] if visible and pos >= 0 else None)

    def export_templates(self):
        path, _ = QFileDialog.getSaveFileName(self, "Export Templates", "templates_export.json", "JSON Files (*.json)")
        if path:
            self.vm.export_templates(path)
            QMessageBox.information(self, "Exported", f"Templates exported to {path}")

    def import_templates(self):
        path, _ = QFileDialog.getOpenFileName(self, "Import Templates", "", "JSON Files (*.json)")
        if path:
            try:
                self.vm.import_templates(path)
                self.selected = None
                self.refresh_table()
                QMessageBox.information(self, "Imported", f"Templates imported from {path}")
            except Exception as e:
                QMessageBox.critical(self, "Import Failed", str(e))
