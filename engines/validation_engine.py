from typing import Any

class ValidationEngine:
    @staticmethod
    def integer(value: Any) -> int:
        """Validates input value as integer value, or converts it if a string is passed

        Args:
            value (Any): value to be validated

        Returns:
            int: Integer value if pass validation
        
        Raises:
            ValueError: error raised when value do not passes validation 
        """

        if isinstance(value, int):
            return value

        return int(value)

