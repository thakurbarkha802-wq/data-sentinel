"""DataSentinel Column Validation Rules

Allows configurable rules per column (e.g. data type checks, numeric ranges)
without hardcoding schema details into the engine.
"""

import math
from dataclasses import dataclass
from typing import Optional, Tuple, Any, Union


@dataclass
class ColumnRule:
    """Validation rule for a specific CSV column."""
    column: str
    data_type: Optional[str] = None  # "int", "float", "str"
    min_value: Optional[Union[int, float]] = None
    max_value: Optional[Union[int, float]] = None
    min_length: Optional[int] = None
    max_length: Optional[int] = None

    def __post_init__(self) -> None:
        """Validates configuration parameters upon rule creation."""
        # 1. Validate data_type
        if self.data_type is not None and self.data_type not in ("int", "float", "str"):
            raise ValueError(
                f"Column '{self.column}': unsupported data_type '{self.data_type}'. "
                f"Must be one of: 'int', 'float', 'str', or None."
            )

        # 2. Reject numeric range constraints on string columns
        if self.data_type == "str" and (self.min_value is not None or self.max_value is not None):
            raise ValueError(
                f"Column '{self.column}': numeric range constraints (min/max) "
                f"cannot be configured with data_type='str'."
            )

        # 3. Validate numeric range bounds types and values
        for bound_name, bound_val in (("min_value", self.min_value), ("max_value", self.max_value)):
            if bound_val is not None:
                # Reject bool explicitly because bool is a subclass of int in Python
                if isinstance(bound_val, bool) or not isinstance(bound_val, (int, float)):
                    raise TypeError(
                        f"Column '{self.column}': {bound_name} must be an int or float, "
                        f"found {type(bound_val).__name__}."
                    )
                # Reject NaN or infinite values in float bounds
                if isinstance(bound_val, float) and (math.isnan(bound_val) or math.isinf(bound_val)):
                    raise ValueError(
                        f"Column '{self.column}': {bound_name} must be a finite number, found {bound_val}."
                    )

        # 4. Reject contradictory ranges (min_value > max_value)
        if self.min_value is not None and self.max_value is not None:
            if self.min_value > self.max_value:
                raise ValueError(
                    f"Column '{self.column}': contradictory range configuration: "
                    f"min_value ({self.min_value}) cannot exceed max_value ({self.max_value})."
                )

        # 5. Validate string length constraints
        if (self.min_length is not None or self.max_length is not None) and self.data_type != "str":
            raise ValueError(
                f"Column '{self.column}': string length constraints (min_length/max_length) "
                f"can only be configured with data_type='str', found data_type='{self.data_type}'."
            )

        for bound_name, bound_val in (("min_length", self.min_length), ("max_length", self.max_length)):
            if bound_val is not None:
                if isinstance(bound_val, bool) or not isinstance(bound_val, int):
                    raise TypeError(
                        f"Column '{self.column}': {bound_name} must be an integer, "
                        f"found {type(bound_val).__name__}."
                    )
                if bound_val < 0:
                    raise ValueError(
                        f"Column '{self.column}': {bound_name} cannot be negative ({bound_val})."
                    )

        # 6. Reject contradictory lengths (min_length > max_length)
        if self.min_length is not None and self.max_length is not None:
            if self.min_length > self.max_length:
                raise ValueError(
                    f"Column '{self.column}': contradictory length configuration: "
                    f"min_length ({self.min_length}) cannot exceed max_length ({self.max_length})."
                )

    @property
    def is_constrained(self) -> bool:
        """Indicates whether this rule defines any enforceable constraint that can fail validation."""
        if self.data_type in ("int", "float"):
            return True
        if self.min_value is not None or self.max_value is not None:
            return True
        if self.data_type == "str":
            if self.max_length is not None:
                return True
            if self.min_length is not None and self.min_length > 0:
                return True
        return False

    def describe(self) -> str:
        parts = []
        if self.data_type:
            parts.append(f"Type: {self.data_type}")
        if self.min_value is not None and self.max_value is not None:
            parts.append(f"Range: [{self.min_value}, {self.max_value}]")
        elif self.min_value is not None:
            parts.append(f"Min: {self.min_value}")
        elif self.max_value is not None:
            parts.append(f"Max: {self.max_value}")
        if self.min_length is not None and self.max_length is not None:
            parts.append(f"Length: [{self.min_length}, {self.max_length}]")
        elif self.min_length is not None:
            parts.append(f"Min Length: {self.min_length}")
        elif self.max_length is not None:
            parts.append(f"Max Length: {self.max_length}")
        return ", ".join(parts) if parts else "No constraints"

    def validate(self, raw_value: Any) -> Tuple[bool, Optional[str]]:
        """Validates a non-blank string value against configured constraints.
        
        Returns:
            (is_valid, failure_reason)
        """
        if raw_value is None:
            return True, None

        val_str = str(raw_value).strip()
        if val_str == "":
            return True, None  # Empty values are handled by the completeness dimension

        # String length validation (preserves whitespace in actual measurement)
        if self.data_type == "str":
            raw_str = str(raw_value)
            str_len = len(raw_str)
            preview = raw_str[:50] + "..." if str_len > 50 else raw_str

            if self.min_length is not None and str_len < self.min_length:
                return False, f"Value '{preview}' length ({str_len}) is below minimum allowed ({self.min_length})"
            if self.max_length is not None and str_len > self.max_length:
                return False, f"Value '{preview}' length ({str_len}) exceeds maximum allowed ({self.max_length})"
            return True, None

        numeric_val: Optional[Union[int, float]] = None

        # 1. Type validation
        if self.data_type == "int":
            try:
                # Ensure it's purely integer format, not a floating point string like "20.5"
                if "." in val_str:
                    return False, f"Expected integer, found decimal value '{val_str}'"
                int_val = int(val_str)
                numeric_val = int_val
            except ValueError:
                return False, f"Expected integer, found non-numeric value '{val_str}'"

        elif self.data_type == "float":
            try:
                parsed = float(val_str)
                if math.isnan(parsed) or math.isinf(parsed):
                    return False, f"Expected finite float, found non-finite value '{val_str}'"
                numeric_val = parsed
            except ValueError:
                return False, f"Expected float, found non-numeric value '{val_str}'"

        elif self.data_type is None and (self.min_value is not None or self.max_value is not None):
            # Implicit numeric type when min_value or max_value is configured without explicit data_type
            try:
                parsed = float(val_str)
                if math.isnan(parsed) or math.isinf(parsed):
                    return False, f"Expected finite numeric value, found non-finite value '{val_str}'"
                numeric_val = parsed
            except ValueError:
                return False, f"Expected numeric value for range validation, found non-numeric value '{val_str}'"

        # 2. Numeric range validation
        if numeric_val is not None:
            if self.min_value is not None and numeric_val < self.min_value:
                return False, f"Value {val_str} is below minimum allowed ({self.min_value})"
            if self.max_value is not None and numeric_val > self.max_value:
                return False, f"Value {val_str} exceeds maximum allowed ({self.max_value})"

        return True, None

    # Alias for API compatibility
    validate_value = validate
