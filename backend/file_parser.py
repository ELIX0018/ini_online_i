import configparser
import json
import csv
from io import StringIO, BytesIO
from typing import Any, List, Dict, Union, Optional
from models import FileType, BinLine

try:
    from openpyxl import Workbook, load_workbook
    from openpyxl.styles import Font, Border, Side, Alignment, PatternFill
    from openpyxl.utils import get_column_letter
    OPENPYXL_AVAILABLE = True
except ImportError:
    OPENPYXL_AVAILABLE = False


class FileParser:
    @staticmethod
    def parse(content: Union[bytes, str], file_type: FileType) -> Any:
        if file_type == FileType.INI:
            return FileParser.parse_ini(content)
        elif file_type == FileType.JSON:
            return FileParser.parse_json(content)
        elif file_type == FileType.BIN:
            return FileParser.parse_bin(content)
        elif file_type == FileType.EXCEL:
            return FileParser.parse_excel(content)
        else:
            raise ValueError(f"Unsupported file type: {file_type}")

    @staticmethod
    def parse_ini(content: Union[bytes, str]) -> Dict[str, Dict[str, str]]:
        if isinstance(content, bytes):
            content = content.decode('utf-8')
        
        config = configparser.ConfigParser()
        try:
            config.read_string(content)
        except configparser.Error:
            return {}
        
        result = {}
        for section in config.sections():
            result[section] = dict(config[section])
        
        if config.defaults():
            result['DEFAULT'] = dict(config.defaults())
        
        return result

    @staticmethod
    def parse_json(content: Union[bytes, str]) -> Any:
        if isinstance(content, bytes):
            content = content.decode('utf-8')
        
        try:
            return json.loads(content)
        except json.JSONDecodeError:
            return {}

    @staticmethod
    def parse_bin(content: bytes) -> List[BinLine]:
        lines = []
        bytes_per_line = 16
        
        for i in range(0, len(content), bytes_per_line):
            chunk = content[i:i+bytes_per_line]
            
            hex_parts = []
            ascii_parts = []
            
            for j in range(bytes_per_line):
                if j < len(chunk):
                    byte_val = chunk[j]
                    hex_parts.append(f"{byte_val:02X}")
                    
                    if 32 <= byte_val < 127:
                        ascii_parts.append(chr(byte_val))
                    else:
                        ascii_parts.append('.')
                else:
                    hex_parts.append("  ")
                    ascii_parts.append(' ')
            
            offset = f"{i:08X}"
            hex_data = " ".join(hex_parts[:8]) + "  " + " ".join(hex_parts[8:])
            ascii_data = "".join(ascii_parts)
            
            lines.append(BinLine(
                offset=offset,
                hex_data=hex_data,
                ascii_data=ascii_data,
                raw_bytes=chunk
            ))
        
        return lines

    @staticmethod
    def to_string(content: Any, file_type: FileType) -> str:
        if file_type == FileType.INI:
            return FileParser.ini_to_string(content)
        elif file_type == FileType.JSON:
            return FileParser.json_to_string(content)
        elif file_type == FileType.BIN:
            return FileParser.bin_to_string(content)
        else:
            raise ValueError(f"Unsupported file type: {file_type}")

    @staticmethod
    def ini_to_string(content: Dict[str, Dict[str, str]]) -> str:
        config = configparser.ConfigParser()
        
        if 'DEFAULT' in content:
            for key, value in content['DEFAULT'].items():
                config[key] = value
        
        for section, options in content.items():
            if section == 'DEFAULT':
                continue
            config[section] = options
        
        output = StringIO()
        config.write(output)
        return output.getvalue()

    @staticmethod
    def json_to_string(content: Any) -> str:
        return json.dumps(content, indent=2, ensure_ascii=False)

    @staticmethod
    def bin_to_string(content: List[BinLine]) -> str:
        lines = []
        for line in content:
            lines.append(f"{line.offset}  {line.hex_data}  |{line.ascii_data}|")
        return "\n".join(lines)

    @staticmethod
    def bin_to_bytes(content: List[BinLine]) -> bytes:
        result = b''
        for line in content:
            result += line.raw_bytes
        return result

    @staticmethod
    def parse_excel(content: bytes) -> Dict[str, Any]:
        if not OPENPYXL_AVAILABLE:
            raise ImportError("openpyxl is required for Excel file handling")
        
        workbook = load_workbook(BytesIO(content), data_only=False)
        
        result = {
            "sheets": [],
            "activeSheet": 0
        }
        
        for sheet_idx, sheet_name in enumerate(workbook.sheetnames):
            sheet = workbook[sheet_name]
            sheet_data = {
                "name": sheet_name,
                "index": sheet_idx,
                "data": [],
                "merges": [],
                "cellStyles": {},
                "rowCount": sheet.max_row,
                "colCount": sheet.max_column
            }
            
            for row_idx, row in enumerate(sheet.iter_rows(min_row=1, max_row=sheet.max_row, min_col=1, max_col=sheet.max_column), start=0):
                row_data = []
                for col_idx, cell in enumerate(row, start=0):
                    cell_value = cell.value
                    row_data.append(cell_value)
                    
                    if cell.has_style:
                        style_key = f"{row_idx},{col_idx}"
                        style_data = {}
                        
                        if cell.fill and cell.fill.start_color and cell.fill.start_color.rgb:
                            if cell.fill.start_color.type == 'rgb':
                                rgb = cell.fill.start_color.rgb
                                if len(rgb) == 8:
                                    style_data["bgColor"] = f"#{rgb[2:]}"
                                elif len(rgb) == 6:
                                    style_data["bgColor"] = f"#{rgb}"
                        
                        if cell.border:
                            border_data = {}
                            for border_side in ['top', 'bottom', 'left', 'right']:
                                side = getattr(cell.border, border_side, None)
                                if side and side.style:
                                    border_data[border_side] = {
                                        "style": side.style,
                                        "color": f"#{side.color.rgb[2:]}" if side.color and side.color.rgb else "#000000"
                                    }
                            if border_data:
                                style_data["border"] = border_data
                        
                        if cell.font:
                            font_data = {}
                            if cell.font.bold:
                                font_data["bold"] = True
                            if cell.font.italic:
                                font_data["italic"] = True
                            if cell.font.size:
                                font_data["size"] = cell.font.size
                            if cell.font.color and cell.font.color.rgb:
                                font_data["color"] = f"#{cell.font.color.rgb[2:]}" if len(cell.font.color.rgb) == 8 else f"#{cell.font.color.rgb}"
                            if font_data:
                                style_data["font"] = font_data
                        
                        if cell.alignment:
                            align_data = {}
                            if cell.alignment.horizontal:
                                align_data["horizontal"] = cell.alignment.horizontal
                            if cell.alignment.vertical:
                                align_data["vertical"] = cell.alignment.vertical
                            if align_data:
                                style_data["alignment"] = align_data
                        
                        if style_data:
                            sheet_data["cellStyles"][style_key] = style_data
                
                sheet_data["data"].append(row_data)
            
            if sheet.merged_cells:
                for merged_range in sheet.merged_cells.ranges:
                    min_col, min_row, max_col, max_row = merged_range.bounds
                    sheet_data["merges"].append({
                        "startRow": min_row - 1,
                        "startCol": min_col - 1,
                        "endRow": max_row - 1,
                        "endCol": max_col - 1
                    })
            
            result["sheets"].append(sheet_data)
        
        if workbook.active:
            result["activeSheet"] = workbook.sheetnames.index(workbook.active.title)
        
        return result

    @staticmethod
    def excel_to_bytes(content: Dict[str, Any]) -> bytes:
        if not OPENPYXL_AVAILABLE:
            raise ImportError("openpyxl is required for Excel file handling")
        
        workbook = Workbook()
        
        sheets = content.get("sheets", [])
        if not sheets:
            default_sheet = {
                "name": "Sheet1",
                "data": [[]],
                "merges": [],
                "cellStyles": {}
            }
            sheets = [default_sheet]
        
        for sheet_idx, sheet_data in enumerate(sheets):
            if sheet_idx == 0:
                sheet = workbook.active
                sheet.title = sheet_data.get("name", f"Sheet{sheet_idx + 1}")
            else:
                sheet = workbook.create_sheet(title=sheet_data.get("name", f"Sheet{sheet_idx + 1}"))
            
            data = sheet_data.get("data", [])
            merges = sheet_data.get("merges", [])
            cell_styles = sheet_data.get("cellStyles", {})
            
            for row_idx, row_data in enumerate(data, start=1):
                for col_idx, cell_value in enumerate(row_data, start=1):
                    cell = sheet.cell(row=row_idx, column=col_idx, value=cell_value)
                    
                    style_key = f"{row_idx - 1},{col_idx - 1}"
                    if style_key in cell_styles:
                        style = cell_styles[style_key]
                        
                        if "bgColor" in style:
                            bg_color = style["bgColor"]
                            if bg_color.startswith("#"):
                                bg_color = bg_color[1:]
                            if len(bg_color) == 6:
                                cell.fill = PatternFill(
                                    start_color=f"FF{bg_color}",
                                    end_color=f"FF{bg_color}",
                                    fill_type="solid"
                                )
                        
                        if "border" in style:
                            border_style = style["border"]
                            border = Border()
                            for side_name in ['top', 'bottom', 'left', 'right']:
                                if side_name in border_style:
                                    side_data = border_style[side_name]
                                    side_obj = Side(
                                        style=side_data.get("style", "thin"),
                                        color=side_data.get("color", "#000000").replace("#", "")
                                    )
                                    setattr(border, side_name, side_obj)
                            cell.border = border
                        
                        if "font" in style:
                            font_style = style["font"]
                            font = Font()
                            if font_style.get("bold"):
                                font.bold = True
                            if font_style.get("italic"):
                                font.italic = True
                            if font_style.get("size"):
                                font.size = font_style["size"]
                            if font_style.get("color"):
                                font.color = font_style["color"].replace("#", "")
                            cell.font = font
                        
                        if "alignment" in style:
                            align_style = style["alignment"]
                            alignment = Alignment()
                            if align_style.get("horizontal"):
                                alignment.horizontal = align_style["horizontal"]
                            if align_style.get("vertical"):
                                alignment.vertical = align_style["vertical"]
                            cell.alignment = alignment
            
            for merge in merges:
                start_row = merge.get("startRow", 0) + 1
                start_col = merge.get("startCol", 0) + 1
                end_row = merge.get("endRow", 0) + 1
                end_col = merge.get("endCol", 0) + 1
                
                if start_row == end_row and start_col == end_col:
                    continue
                
                merge_range = f"{get_column_letter(start_col)}{start_row}:{get_column_letter(end_col)}{end_row}"
                sheet.merge_cells(merge_range)
        
        active_sheet_idx = content.get("activeSheet", 0)
        if 0 <= active_sheet_idx < len(workbook.sheetnames):
            workbook.active = active_sheet_idx
        
        output = BytesIO()
        workbook.save(output)
        output.seek(0)
        return output.read()

    @staticmethod
    def excel_to_csv(content: Dict[str, Any], sheet_index: int = 0) -> str:
        sheets = content.get("sheets", [])
        if not sheets:
            return ""
        
        if sheet_index < 0 or sheet_index >= len(sheets):
            sheet_index = 0
        
        sheet_data = sheets[sheet_index]
        data = sheet_data.get("data", [])
        
        output = StringIO()
        writer = csv.writer(output)
        
        for row in data:
            processed_row = []
            for cell in row:
                if cell is None:
                    processed_row.append("")
                else:
                    processed_row.append(str(cell))
            writer.writerow(processed_row)
        
        return output.getvalue()

    @staticmethod
    def to_bytes(content: Any, file_type: FileType) -> Optional[bytes]:
        if file_type == FileType.BIN:
            if isinstance(content, list):
                return FileParser.bin_to_bytes(content)
            return content if isinstance(content, bytes) else None
        elif file_type == FileType.EXCEL:
            if isinstance(content, dict):
                return FileParser.excel_to_bytes(content)
            return content if isinstance(content, bytes) else None
        else:
            content_str = FileParser.to_string(content, file_type)
            return content_str.encode('utf-8') if content_str else None

    @staticmethod
    def detect_type(filename: str) -> FileType:
        filename_lower = filename.lower()
        if filename_lower.endswith('.ini'):
            return FileType.INI
        elif filename_lower.endswith('.json'):
            return FileType.JSON
        elif filename_lower.endswith('.bin'):
            return FileType.BIN
        elif filename_lower.endswith(('.xlsx', '.xls', '.xlsm')):
            return FileType.EXCEL
        else:
            raise ValueError(f"Unsupported file extension: {filename}")
