# core/loader.py
"""
ConfigLoader - Engine de carregamento e merge hierarquico de YAML

Hierarquia de precedencia (maior para menor):
1. inventory/devices/<device>.yaml
2. inventory/sites/<site>.yaml
3. inventory/services/<service>.yaml
4. defaults_override/<categoria>/<arquivo>.yaml (cliente)
5. defaults/<categoria>/<arquivo>.yaml (NOC_N3)
6. defaults/_global.yaml (NOC_N3)
"""

import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Union
from copy import deepcopy

import yaml


class ConfigLoader:
    """
    Carregador de configuracoes com suporte a merge hierarquico.

    Uso:
        loader = ConfigLoader(
            noc_n3_path="/path/to/noc_n3",
            client_path="/path/to/client"
        )
        config = loader.load_device_config("pe01-brsp01")
    """

    def __init__(
        self,
        noc_n3_path: Union[str, Path],
        client_path: Optional[Union[str, Path]] = None
    ):
        """
        Inicializa o ConfigLoader.

        Args:
            noc_n3_path: Caminho para o repositorio NOC_N3 (template factory)
            client_path: Caminho para o repositorio do cliente (opcional)
        """
        self.noc_n3_path = Path(noc_n3_path)
        self.client_path = Path(client_path) if client_path else None

        # Validar paths
        if not self.noc_n3_path.exists():
            raise FileNotFoundError(f"NOC_N3 path not found: {self.noc_n3_path}")

        # Cache de arquivos carregados
        self._cache: Dict[str, Any] = {}

    def load_yaml(self, filepath: Union[str, Path]) -> Dict[str, Any]:
        """
        Carrega um arquivo YAML.

        Args:
            filepath: Caminho para o arquivo YAML

        Returns:
            Dicionario com o conteudo do arquivo
        """
        filepath = Path(filepath)

        # Verificar cache
        cache_key = str(filepath.absolute())
        if cache_key in self._cache:
            return deepcopy(self._cache[cache_key])

        if not filepath.exists():
            return {}

        with open(filepath, 'r', encoding='utf-8') as f:
            data = yaml.safe_load(f) or {}

        # Armazenar em cache
        self._cache[cache_key] = data

        return deepcopy(data)

    def deep_merge(self, base: Dict, override: Dict) -> Dict:
        """
        Faz merge profundo de dois dicionarios.
        Override sobrescreve valores em base.

        Args:
            base: Dicionario base
            override: Dicionario com valores de override

        Returns:
            Dicionario merged
        """
        result = deepcopy(base)

        for key, value in override.items():
            if key in result and isinstance(result[key], dict) and isinstance(value, dict):
                result[key] = self.deep_merge(result[key], value)
            else:
                result[key] = deepcopy(value)

        return result

    def merge_layers(self, layers: List[Dict]) -> Dict:
        """
        Faz merge de multiplas camadas de configuracao.

        Args:
            layers: Lista de dicionarios para merge (do menos para mais especifico)

        Returns:
            Dicionario com todas as camadas merged
        """
        result = {}
        for layer in layers:
            if layer:
                result = self.deep_merge(result, layer)
        return result

    def load_global_defaults(self) -> Dict[str, Any]:
        """Carrega defaults globais do NOC_N3."""
        return self.load_yaml(self.noc_n3_path / "defaults" / "_global.yaml")

    def load_vendor_defaults(self, vendor: str) -> Dict[str, Any]:
        """
        Carrega defaults especificos do vendor.

        Args:
            vendor: Nome do vendor (huawei_vrp, juniper_junos, cisco_iosxr, nokia_sr)
        """
        return self.load_yaml(
            self.noc_n3_path / "defaults" / "vendors" / f"{vendor}.yaml"
        )

    def load_technology_defaults(self, technology: str) -> Dict[str, Any]:
        """
        Carrega defaults de uma tecnologia.

        Args:
            technology: Nome da tecnologia (l3vpn, l2vpn, srv6, sr_mpls, vpls, vpws)
        """
        return self.load_yaml(
            self.noc_n3_path / "defaults" / "technologies" / f"{technology}.yaml"
        )

    def load_naming_schema(self) -> Dict[str, Any]:
        """Carrega schema de naming conventions."""
        return self.load_yaml(
            self.noc_n3_path / "defaults" / "naming" / "_schema.yaml"
        )

    def load_client_config(self) -> Dict[str, Any]:
        """Carrega configuracao do cliente."""
        if not self.client_path:
            return {}
        return self.load_yaml(self.client_path / "config" / "client.yaml")

    def load_client_naming_overrides(self) -> Dict[str, Any]:
        """Carrega overrides de naming do cliente."""
        if not self.client_path:
            return {}
        return self.load_yaml(self.client_path / "config" / "naming_overrides.yaml")

    def load_client_defaults_override(
        self,
        category: str,
        name: str
    ) -> Dict[str, Any]:
        """
        Carrega override de defaults do cliente.

        Args:
            category: Categoria (vendors, technologies)
            name: Nome do arquivo sem extensao
        """
        if not self.client_path:
            return {}
        return self.load_yaml(
            self.client_path / "defaults_override" / category / f"{name}.yaml"
        )

    def load_site(self, site_id: str) -> Dict[str, Any]:
        """
        Carrega definicao de um site.

        Args:
            site_id: ID do site (ex: BRSP01)
        """
        if not self.client_path:
            return {}
        return self.load_yaml(
            self.client_path / "inventory" / "sites" / f"{site_id.lower()}.yaml"
        )

    def load_device(self, hostname: str) -> Dict[str, Any]:
        """
        Carrega definicao de um device.

        Args:
            hostname: Hostname do device (ex: pe01-brsp01)
        """
        if not self.client_path:
            return {}

        # Tentar diferentes formatos de nome de arquivo
        possible_names = [
            hostname.lower(),
            hostname.lower().replace("-", "_"),
            hostname.upper(),
            hostname.upper().replace("-", "_"),
        ]

        for name in possible_names:
            filepath = self.client_path / "inventory" / "devices" / f"{name}.yaml"
            if filepath.exists():
                return self.load_yaml(filepath)

        return {}

    def load_service(self, service_name: str) -> Dict[str, Any]:
        """
        Carrega definicao de um servico (VPN, etc).

        Args:
            service_name: Nome do servico
        """
        if not self.client_path:
            return {}
        return self.load_yaml(
            self.client_path / "inventory" / "services" / f"{service_name.lower()}.yaml"
        )

    def load_complete_config(
        self,
        vendor: str,
        technology: str,
        device_hostname: Optional[str] = None,
        service_name: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Carrega configuracao completa com todos os merges aplicados.

        Args:
            vendor: Nome do vendor
            technology: Nome da tecnologia
            device_hostname: Hostname do device (opcional)
            service_name: Nome do servico (opcional)

        Returns:
            Dicionario com configuracao completa merged
        """
        layers = []

        # 1. Global defaults (NOC_N3)
        layers.append(self.load_global_defaults())

        # 2. Vendor defaults (NOC_N3)
        layers.append(self.load_vendor_defaults(vendor))

        # 3. Technology defaults (NOC_N3)
        layers.append(self.load_technology_defaults(technology))

        # 4. Naming schema (NOC_N3)
        layers.append({"naming": self.load_naming_schema()})

        # 5. Client config
        layers.append({"client": self.load_client_config()})

        # 6. Client naming overrides
        naming_overrides = self.load_client_naming_overrides()
        if naming_overrides:
            layers.append({"naming": {"overrides": naming_overrides}})

        # 7. Client vendor override
        layers.append(self.load_client_defaults_override("vendors", vendor))

        # 8. Client technology override
        layers.append(self.load_client_defaults_override("technologies", technology))

        # 9. Service config
        if service_name:
            layers.append({"service": self.load_service(service_name)})

        # 10. Device config
        if device_hostname:
            device_config = self.load_device(device_hostname)
            if device_config:
                # Carregar site do device
                site_id = device_config.get("device", {}).get("site")
                if site_id:
                    layers.append({"site": self.load_site(site_id)})
                layers.append(device_config)

        return self.merge_layers(layers)

    def get_template_path(
        self,
        vendor: str,
        category: str,
        template_name: str
    ) -> Optional[Path]:
        """
        Retorna o caminho do template, priorizando override do cliente.

        Args:
            vendor: Nome do vendor
            category: Categoria do template (vpn, interfaces, routing, etc)
            template_name: Nome do template sem extensao

        Returns:
            Path do template ou None se nao encontrado
        """
        # Primeiro, verificar override do cliente
        if self.client_path:
            client_template = (
                self.client_path / "templates_override" /
                vendor / category / f"{template_name}.j2"
            )
            if client_template.exists():
                return client_template

        # Fallback para NOC_N3
        noc_template = (
            self.noc_n3_path / "templates" /
            vendor / category / f"{template_name}.j2"
        )
        if noc_template.exists():
            return noc_template

        return None

    def list_available_templates(
        self,
        vendor: str,
        category: Optional[str] = None
    ) -> List[str]:
        """
        Lista templates disponiveis para um vendor.

        Args:
            vendor: Nome do vendor
            category: Categoria (opcional, lista todas se None)

        Returns:
            Lista de nomes de templates
        """
        templates = []

        # Templates do NOC_N3
        vendor_path = self.noc_n3_path / "templates" / vendor
        if vendor_path.exists():
            if category:
                cat_path = vendor_path / category
                if cat_path.exists():
                    templates.extend([
                        f.stem for f in cat_path.glob("*.j2")
                    ])
            else:
                for cat_path in vendor_path.iterdir():
                    if cat_path.is_dir():
                        templates.extend([
                            f"{cat_path.name}/{f.stem}"
                            for f in cat_path.glob("*.j2")
                        ])

        # Templates override do cliente
        if self.client_path:
            override_path = self.client_path / "templates_override" / vendor
            if override_path.exists():
                if category:
                    cat_path = override_path / category
                    if cat_path.exists():
                        for f in cat_path.glob("*.j2"):
                            if f.stem not in templates:
                                templates.append(f.stem)
                else:
                    for cat_path in override_path.iterdir():
                        if cat_path.is_dir():
                            for f in cat_path.glob("*.j2"):
                                name = f"{cat_path.name}/{f.stem}"
                                if name not in templates:
                                    templates.append(name)

        return sorted(templates)

    def clear_cache(self):
        """Limpa o cache de arquivos carregados."""
        self._cache.clear()


# Funcao de conveniencia para uso simples
def load_config(
    noc_n3_path: str,
    client_path: Optional[str] = None,
    vendor: str = "huawei_vrp",
    technology: str = "l3vpn",
    device: Optional[str] = None,
    service: Optional[str] = None
) -> Dict[str, Any]:
    """
    Funcao de conveniencia para carregar configuracao completa.

    Args:
        noc_n3_path: Caminho para NOC_N3
        client_path: Caminho para cliente (opcional)
        vendor: Nome do vendor
        technology: Nome da tecnologia
        device: Hostname do device (opcional)
        service: Nome do servico (opcional)

    Returns:
        Dicionario com configuracao completa
    """
    loader = ConfigLoader(noc_n3_path, client_path)
    return loader.load_complete_config(vendor, technology, device, service)


if __name__ == "__main__":
    # Exemplo de uso
    import json

    # Carregar apenas defaults do NOC_N3
    loader = ConfigLoader(".")
    config = loader.load_complete_config("huawei_vrp", "l3vpn")

    print("=== Configuracao L3VPN Huawei ===")
    print(json.dumps(config, indent=2, default=str))
