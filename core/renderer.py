# core/renderer.py
"""
TemplateRenderer - Engine de renderizacao Jinja2 para configs de rede
"""

from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from jinja2 import Environment, FileSystemLoader, select_autoescape, TemplateNotFound


class TemplateRenderer:
    """
    Motor de renderizacao de templates Jinja2.

    Uso:
        renderer = TemplateRenderer(templates_path)
        config = renderer.render("huawei_vrp/vpn/l3vpn.j2", context)
    """

    def __init__(
        self,
        templates_path: Union[str, Path],
        override_path: Optional[Union[str, Path]] = None
    ):
        """
        Inicializa o renderer.

        Args:
            templates_path: Caminho para templates base
            override_path: Caminho para templates override (opcional)
        """
        self.templates_path = Path(templates_path)
        self.override_path = Path(override_path) if override_path else None

        # Configurar paths de busca
        search_paths = []
        if self.override_path and self.override_path.exists():
            search_paths.append(str(self.override_path))
        search_paths.append(str(self.templates_path))

        # Configurar Jinja2
        self.env = Environment(
            loader=FileSystemLoader(search_paths),
            autoescape=select_autoescape(['j2']),
            trim_blocks=True,
            lstrip_blocks=True,
            keep_trailing_newline=True,
        )

        # Adicionar filtros customizados
        self._add_custom_filters()

    def _add_custom_filters(self):
        """Adiciona filtros Jinja2 customizados."""

        def ipaddr(value: str, query: str = '') -> str:
            """Filtro para manipulacao de enderecos IP."""
            from ipaddress import ip_interface
            try:
                iface = ip_interface(value)
                if query == 'address':
                    return str(iface.ip)
                elif query == 'netmask':
                    return str(iface.netmask)
                elif query == 'prefix':
                    return str(iface.network.prefixlen)
                elif query == 'network':
                    return str(iface.network.network_address)
                elif query == 'hostmask':
                    return str(iface.network.hostmask)
                elif query == 'broadcast':
                    return str(iface.network.broadcast_address)
                return value
            except Exception:
                return value

        def to_cidr(ip: str, mask: str) -> str:
            """Converte IP e mascara para notacao CIDR."""
            from ipaddress import ip_network
            try:
                network = ip_network(f"{ip}/{mask}", strict=False)
                return f"{ip}/{network.prefixlen}"
            except Exception:
                return f"{ip}/{mask}"

        def mask_to_prefix(mask: str) -> int:
            """Converte mascara para prefix length."""
            from ipaddress import ip_network
            try:
                network = ip_network(f"0.0.0.0/{mask}", strict=False)
                return network.prefixlen
            except Exception:
                return 24

        def prefix_to_mask(prefix: int) -> str:
            """Converte prefix length para mascara."""
            from ipaddress import ip_network
            try:
                network = ip_network(f"0.0.0.0/{prefix}", strict=False)
                return str(network.netmask)
            except Exception:
                return "255.255.255.0"

        def to_isis_net(loopback_ip: str, area: str = "49.0001") -> str:
            """Gera NET address para ISIS a partir do loopback IP."""
            try:
                octets = loopback_ip.split('.')
                # Formatar cada octeto com padding
                formatted = ''.join(f"{int(o):03d}" for o in octets)
                # Inserir pontos a cada 4 caracteres
                system_id = '.'.join([formatted[i:i+4] for i in range(0, 12, 4)])
                return f"{area}.{system_id}.00"
            except Exception:
                return f"{area}.0000.0000.0001.00"

        def regex_escape(value: str) -> str:
            """Escapa caracteres especiais para regex."""
            import re
            return re.escape(value)

        # Registrar filtros
        self.env.filters['ipaddr'] = ipaddr
        self.env.filters['to_cidr'] = to_cidr
        self.env.filters['mask_to_prefix'] = mask_to_prefix
        self.env.filters['prefix_to_mask'] = prefix_to_mask
        self.env.filters['to_isis_net'] = to_isis_net
        self.env.filters['regex_escape'] = regex_escape

    def render(
        self,
        template_name: str,
        context: Dict[str, Any]
    ) -> str:
        """
        Renderiza um template.

        Args:
            template_name: Nome do template (ex: huawei_vrp/vpn/l3vpn.j2)
            context: Dicionario com variaveis para o template

        Returns:
            String com o template renderizado
        """
        try:
            template = self.env.get_template(template_name)
            return template.render(**context)
        except TemplateNotFound:
            raise FileNotFoundError(f"Template not found: {template_name}")

    def render_string(
        self,
        template_string: str,
        context: Dict[str, Any]
    ) -> str:
        """
        Renderiza uma string como template.

        Args:
            template_string: String contendo template Jinja2
            context: Dicionario com variaveis

        Returns:
            String renderizada
        """
        template = self.env.from_string(template_string)
        return template.render(**context)

    def list_templates(
        self,
        vendor: Optional[str] = None,
        category: Optional[str] = None
    ) -> List[str]:
        """
        Lista templates disponiveis.

        Args:
            vendor: Filtrar por vendor
            category: Filtrar por categoria

        Returns:
            Lista de nomes de templates
        """
        templates = []

        for path in [self.templates_path, self.override_path]:
            if not path or not path.exists():
                continue

            if vendor:
                search_path = path / vendor
                if category:
                    search_path = search_path / category
            else:
                search_path = path

            if search_path.exists():
                for template in search_path.rglob("*.j2"):
                    rel_path = template.relative_to(path)
                    templates.append(str(rel_path))

        return sorted(set(templates))


if __name__ == "__main__":
    # Exemplo de uso
    renderer = TemplateRenderer("templates")

    context = {
        "vpn": {
            "name": "VRF_TEST",
            "rd": "64500:1001",
            "rt_import": ["64500:1001"],
            "rt_export": ["64500:1001"],
        },
        "customer": {
            "name": "Test Customer",
            "id": 1001,
        }
    }

    print("Templates disponiveis:")
    for t in renderer.list_templates():
        print(f"  - {t}")
