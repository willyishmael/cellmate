import logging
from typing import Optional

from model.data_class.result import Result
from model.department_check.department_checker import DepartmentChecker
from model.helper.log_parts import parts as log_parts

logger = logging.getLogger(__name__)


class DepartmentCheckViewModel:
    def __init__(self, checker: Optional[DepartmentChecker] = None):
        self.checker = checker or DepartmentChecker()

    def check_department(
        self,
        attendance_settings: dict,
        overtime_settings: Optional[dict],
        optdrv_settings: Optional[dict],
        date_start_str: str,
        date_end_str: str,
        attendance_file: str,
        overtime_file: Optional[str],
        optdrv_file: Optional[str],
        hris_file: str,
        hris_settings: Optional[dict] = None,
        output_dir: Optional[str] = None,
    ) -> Result:
        try:
            path = self.checker.check(
                attendance_settings, overtime_settings, optdrv_settings,
                date_start_str, date_end_str,
                attendance_file, overtime_file, optdrv_file, hris_file, hris_settings, output_dir,
            )
            return Result(success=True, data=str(path))
        except Exception as e:
            logger.exception("Department check failed", extra=log_parts("stop"))
            return Result(success=False, data=None, message=str(e))
