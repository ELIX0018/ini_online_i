import configparser
import json
from typing import Any, List, Dict, Union
from io import StringIO
from models import FileType, BinLine


class FileParser:
    @staticmethod
    def parse(content: Union[bytes, str], file_type: FileType) -> Any:
        if file_type == FileType.INI:
            return FileParser.parse_ini(content)
        elif file_type == FileType.JSON:
            return FileParser.parse_json(content)
        elif file_type == FileType.BIN:
            return FileParser.parse_bin(content)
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
    def detect_type(filename: str) -> FileType:
        filename_lower = filename.lower()
        if filename_lower.endswith('.ini'):
            return FileType.INI
        elif filename_lower.endswith('.json'):
            return FileType.JSON
        elif filename_lower.endswith('.bin'):
            return FileType.BIN
        else:
            raise ValueError(f"Unsupported file extension: {filename}")
