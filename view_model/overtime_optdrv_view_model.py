import logging
from typing import Optional
from model.overtime_optdrv.overtime_optdrv_comparator import OvertimeOptdrvComparator
from model.overtime_optdrv.overtime_optdrv_extractor import OvertimeOptdrvExtractor
from model.data_class.result import Result
from model.helper.log_parts import parts as log_parts

logger = logging.getLogger(__name__)

class OvertimeOptDrvViewModel():
    def __init__ (
        self,
        extractor: Optional[OvertimeOptdrvExtractor] = None,
        comparator: Optional[OvertimeOptdrvComparator] = None
    ):
        self.overtime_data: list = []
        self.errors: list[str] = []
        self.extractor = extractor or OvertimeOptdrvExtractor()
        self.comparator = comparator or OvertimeOptdrvComparator()
        
    def extract_overtime(
        self,
        settings: dict,
        date_start_str: str,
        date_end_str: str,
        overtime_file: str,
        output_dir: Optional[str] = None,
    ) -> Result:
        try:
            saved = self.extractor.extract(settings, date_start_str, date_end_str, overtime_file, output_dir)
            self.errors = []
            return Result(success=True, data=saved)  # the files saved
        except Exception as e:
            logger.exception("Extract failed", extra=log_parts("stop"))
            self.overtime_data = []
            self.errors = [str(e)]
            return Result(success=False, data=[], message=str(e))
        
    def compare_overtime(
        self,
        settings: dict,
        date_start_str: str,
        date_end_str: str,
        overtime_file: str,
        hris_file: str,
        hris_settings: Optional[dict] = None,
        output_dir: Optional[str] = None,
    ) -> Result:
        try:
            saved = self.comparator.compare(settings, date_start_str, date_end_str, overtime_file, hris_file, hris_settings, output_dir)
            self.errors = []
            return Result(success=True, data=saved)  # the files saved
        except Exception as e:
            logger.exception("Compare failed", extra=log_parts("stop"))
            self.overtime_data = []
            self.errors = [str(e)]
            return Result(success=False, data=[], message=str(e))
