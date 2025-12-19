# core/__init__.py
"""
NOC N3 Core Module

Este modulo fornece as funcionalidades principais para:
- Carregamento e merge de configuracoes YAML
- Renderizacao de templates Jinja2
- Validacao de schemas
- Geracao de nomes padronizados
"""

from .loader import ConfigLoader
from .naming import NamingConvention
from .renderer import TemplateRenderer
from .validator import ConfigValidator

__version__ = "1.0.0"
__author__ = "NOC N3 Consultoria"

__all__ = [
    "ConfigLoader",
    "NamingConvention",
    "TemplateRenderer",
    "ConfigValidator",
]
