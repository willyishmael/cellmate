"""What the Templates tab shows: templates grouped by type, duplicates, and settings in sections.

No Qt here, so it can be tested on its own.
"""

from collections import Counter
from dataclasses import dataclass, field

from model.data_class.settings import OVERTIME_OPTIONS
from model.template_model import Template

# template_type -> label
TYPE_LABELS = {
    "attendance": "Attendance",
    "overtime": "Overtime",
    "overtime_optdrv": "OPTDRV Overtime",
    "hris_attendance": "HRIS Attendance",
    "hris_overtime": "HRIS Overtime",
}

# List groups, in order: (heading, template types)
GROUPS = [
    ("Attendance", ["attendance"]),
    ("Overtime", ["overtime"]),
    ("OPTDRV Overtime", ["overtime_optdrv"]),
    ("HRIS", ["hris_attendance", "hris_overtime"]),
]

LIST_KEYS = ["sheet_names", "ignore_list"]  # comma-separated lists, shown as chips

# template_type -> options a template may not have yet, with the value Cellmate uses then
OPTION_DEFAULTS = {"overtime": OVERTIME_OPTIONS}


def type_label(template_type: str) -> str:
    return TYPE_LABELS.get(template_type, template_type)


def setting_label(key: str) -> str:
    """The form label for a settings key: "employee_id_column" -> "Employee ID Column"."""
    return " ".join("ID" if w == "id" else w.capitalize() for w in key.split("_"))


def list_name(template: Template) -> str:
    """The name shown in the list. HRIS templates add their kind: "HRIS (Attendance)"."""
    if template.template_type.startswith("hris_"):
        return f"{template.name} ({type_label(template.template_type).removeprefix('HRIS ')})"
    return template.name


def duplicate_keys(templates: list[Template]) -> set[tuple[str, str]]:
    """(name, type) pairs used by more than one template."""
    counts = Counter((t.name, t.template_type) for t in templates)
    return {key for key, n in counts.items() if n > 1}


def group_templates(templates: list[Template], query: str = "") -> list[tuple[str, list[int]]]:
    """The list's groups: (heading, indexes into templates), keeping the file's order.

    query keeps only names containing it, ignoring case. Empty groups are left out.
    Templates of a type not in GROUPS go in an "Other" group at the end.
    """
    q = query.strip().lower()
    known = {t for _, types in GROUPS for t in types}
    groups = GROUPS + [("Other", None)]
    result = []
    for heading, types in groups:
        indexes = [
            i for i, t in enumerate(templates)
            if (t.template_type in types if types else t.template_type not in known)
            and q in t.name.lower()
        ]
        if indexes:
            result.append((heading, indexes))
    return result


@dataclass
class SettingSections:
    layout: list[tuple[str, str]] = field(default_factory=list)  # (label, value)
    company_codes: list[str] | None = None  # ticked codes; None when the template has none
    lists: list[tuple[str, list[str]]] = field(default_factory=list)  # (label, values)
    options: list[tuple[str, bool]] = field(default_factory=list)  # (label, yes/no)


def setting_sections(settings: dict, template_type: str = "") -> SettingSections:
    """Split a template's settings into the detail card's sections. Every key lands in one;
    a key the card doesn't know goes under Layout with its value as text.

    Options the template doesn't have show with the value Cellmate uses for them."""
    s = SettingSections()
    defaults = {k: v for k, v in OPTION_DEFAULTS.get(template_type, {}).items() if k not in settings}
    for key, value in {**settings, **defaults}.items():
        if key == "company_codes" and isinstance(value, dict):
            s.company_codes = [code for code, on in value.items() if on]
        elif key in LIST_KEYS:
            s.lists.append((setting_label(key), [v.strip() for v in str(value).split(",") if v.strip()]))
        elif isinstance(value, bool):
            s.options.append((setting_label(key), value))
        else:
            s.layout.append((setting_label(key), str(value)))
    return s
