"""solidcraft-text-to-cad: natural language to parametric CAD via SolidCraft MCP."""
from .spec import DesignSpec, Feature
from .planner import plan_from_prompt

__version__ = "0.1.0"
__all__ = ["DesignSpec", "Feature", "plan_from_prompt", "__version__"]
