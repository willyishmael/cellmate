import logging
from typing import Optional
from model.attendance.attendance_extractor import AttendanceExtractor
from model.attendance.attendance_comparator import AttendanceComparator
from model.data_class.result import Result
from model.helper.log_parts import parts as log_parts

logger = logging.getLogger(__name__)

class AttendanceViewModel:
    def __init__(
        self, 
        extractor: Optional[AttendanceExtractor] = None, 
        comparator: Optional[AttendanceComparator] = None
    ):
        self.attendance_data: list = []
        self.errors: list[str] = []
        self.extractor = extractor or AttendanceExtractor()
        self.comparator = comparator or AttendanceComparator()

    def extract_attendance(
        self, settings: dict, 
        date_start_str: str, 
        date_end_str: str, 
        attendance_file: str,
        output_dir: Optional[str] = None,
    ) -> Result:
        try:
            saved = self.extractor.extract(settings, date_start_str, date_end_str, attendance_file, output_dir)
            self.errors = []
            return Result(success=True, data=saved)  # the files saved
        except Exception as e:
            logger.exception("Extract failed", extra=log_parts("stop"))
            self.attendance_data = []
            self.errors = [str(e)]
            return Result(success=False, data=[], message=str(e))

    def compare_attendance(
        self, settings: dict, 
        date_start_str: str, 
        date_end_str: str, 
        attendance_file: str, 
        hris_file: str,
        hris_settings: Optional[dict] = None,
        output_dir: Optional[str] = None,
    ) -> Result:
        try:
            saved = self.comparator.compare(settings, date_start_str, date_end_str, attendance_file, hris_file, hris_settings, output_dir)
            self.errors = []
            return Result(success=True, data=saved)  # the files saved
        except Exception as e:
            logger.exception("Compare failed", extra=log_parts("stop"))
            self.attendance_data = []
            self.errors = [str(e)]
            return Result(success=False, data=[], message=str(e))
    