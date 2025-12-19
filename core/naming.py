# core/naming.py
"""
NamingConvention - Geracao de nomes padronizados para recursos de rede

Suporta:
- Sites
- Devices/Hostnames
- Interfaces
- VLANs
- VRFs/VPNs
- Tunnels
"""

import re
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple


@dataclass
class SiteCode:
    """Representa um codigo de site."""
    country_code: str
    city_code: str
    site_number: int

    def __str__(self) -> str:
        return f"{self.country_code}{self.city_code}{self.site_number:02d}"

    @classmethod
    def parse(cls, code: str) -> "SiteCode":
        """
        Parse um codigo de site.

        Args:
            code: Codigo do site (ex: BRSP01)

        Returns:
            SiteCode parsed
        """
        pattern = r"^([A-Z]{2})([A-Z]{2,4})(\d{2})$"
        match = re.match(pattern, code.upper())
        if not match:
            raise ValueError(f"Invalid site code format: {code}")

        return cls(
            country_code=match.group(1),
            city_code=match.group(2),
            site_number=int(match.group(3))
        )


@dataclass
class DeviceName:
    """Representa um nome de device."""
    role: str
    number: int
    site_code: str

    def __str__(self) -> str:
        return f"{self.role}{self.number:02d}-{self.site_code}"

    @classmethod
    def parse(cls, hostname: str) -> "DeviceName":
        """
        Parse um hostname.

        Args:
            hostname: Nome do device (ex: PE01-BRSP01)

        Returns:
            DeviceName parsed
        """
        pattern = r"^([A-Z]{2,3})(\d{2})-([A-Z]{2}[A-Z]{2,4}\d{2})$"
        match = re.match(pattern, hostname.upper())
        if not match:
            raise ValueError(f"Invalid hostname format: {hostname}")

        return cls(
            role=match.group(1),
            number=int(match.group(2)),
            site_code=match.group(3)
        )


class NamingConvention:
    """
    Gerenciador de naming conventions.

    Uso:
        naming = NamingConvention(schema)
        hostname = naming.generate_hostname(role="PE", number=1, site="BRSP01")
        vrf_name = naming.generate_vrf_name(customer="EMPRESA-XYZ", type="CORP")
    """

    # Roles validos
    VALID_ROLES = ["PE", "P", "RR", "AGG", "ACC", "CE", "CPE"]

    # Codigos de pais
    COUNTRY_CODES = {
        "BR": "Brasil",
        "AR": "Argentina",
        "CL": "Chile",
        "CO": "Colombia",
        "MX": "Mexico",
        "US": "Estados Unidos",
        "EU": "Europa",
    }

    # Interface naming por vendor
    INTERFACE_PATTERNS = {
        "huawei_vrp": {
            "100g": "100GE{slot}/{subslot}/{port}",
            "40g": "40GE{slot}/{subslot}/{port}",
            "10g": "10GE{slot}/{subslot}/{port}",
            "1g": "GigabitEthernet{slot}/{subslot}/{port}",
            "bundle": "Eth-Trunk{id}",
            "loopback": "LoopBack{id}",
            "subinterface": "{interface}.{vlan}",
        },
        "juniper_junos": {
            "100g": "et-{fpc}/{pic}/{port}",
            "40g": "et-{fpc}/{pic}/{port}",
            "10g": "xe-{fpc}/{pic}/{port}",
            "1g": "ge-{fpc}/{pic}/{port}",
            "bundle": "ae{id}",
            "loopback": "lo{id}",
            "subinterface": "{interface}.{unit}",
        },
        "cisco_iosxr": {
            "100g": "HundredGigE{rack}/{slot}/{instance}/{port}",
            "40g": "FortyGigE{rack}/{slot}/{instance}/{port}",
            "10g": "TenGigE{rack}/{slot}/{instance}/{port}",
            "1g": "GigabitEthernet{rack}/{slot}/{instance}/{port}",
            "bundle": "Bundle-Ether{id}",
            "loopback": "Loopback{id}",
            "subinterface": "{interface}.{subif}",
        },
        "nokia_sr": {
            "physical": "{slot}/{mda}/{port}",
            "connector": "{slot}/{mda}/{connector}/{port}",
            "lag": "lag-{id}",
            "loopback": "loopback{id}",
            "subinterface": "{port}:{vlan}",
        },
    }

    def __init__(self, schema: Optional[Dict[str, Any]] = None):
        """
        Inicializa NamingConvention.

        Args:
            schema: Schema de naming (do defaults/naming/_schema.yaml)
        """
        self.schema = schema or {}
        self._overrides: Dict[str, Any] = {}

    def apply_overrides(self, overrides: Dict[str, Any]):
        """
        Aplica overrides de naming do cliente.

        Args:
            overrides: Dicionario com overrides (do naming_overrides.yaml)
        """
        self._overrides = overrides

    def _get_pattern(self, category: str, key: str) -> str:
        """Retorna pattern com override aplicado se existir."""
        # Primeiro verificar overrides
        if category in self._overrides:
            override_cat = self._overrides[category]
            if isinstance(override_cat, dict) and "pattern" in override_cat:
                return override_cat["pattern"]

        # Fallback para schema
        if category in self.schema:
            schema_cat = self.schema[category]
            if isinstance(schema_cat, dict) and "pattern" in schema_cat:
                return schema_cat["pattern"]

        return ""

    # =========================================================================
    # SITE NAMING
    # =========================================================================

    def generate_site_code(
        self,
        country_code: str,
        city_code: str,
        site_number: int
    ) -> str:
        """
        Gera codigo de site.

        Args:
            country_code: Codigo do pais (BR, AR, etc)
            city_code: Codigo da cidade (SP, RJ, etc)
            site_number: Numero do site

        Returns:
            Codigo do site (ex: BRSP01)
        """
        if country_code.upper() not in self.COUNTRY_CODES:
            raise ValueError(f"Invalid country code: {country_code}")

        return f"{country_code.upper()}{city_code.upper()}{site_number:02d}"

    def parse_site_code(self, code: str) -> SiteCode:
        """Parse um codigo de site."""
        return SiteCode.parse(code)

    def validate_site_code(self, code: str) -> bool:
        """Valida formato do codigo de site."""
        try:
            SiteCode.parse(code)
            return True
        except ValueError:
            return False

    # =========================================================================
    # DEVICE/HOSTNAME NAMING
    # =========================================================================

    def generate_hostname(
        self,
        role: str,
        number: int,
        site_code: str,
        prefix: Optional[str] = None
    ) -> str:
        """
        Gera hostname de device.

        Args:
            role: Funcao do device (PE, P, RR, AGG, etc)
            number: Numero sequencial
            site_code: Codigo do site
            prefix: Prefixo customizado (opcional, do cliente)

        Returns:
            Hostname (ex: PE01-BRSP01)
        """
        role = role.upper()
        if role not in self.VALID_ROLES:
            raise ValueError(f"Invalid role: {role}. Valid: {self.VALID_ROLES}")

        if not self.validate_site_code(site_code):
            raise ValueError(f"Invalid site code: {site_code}")

        if prefix:
            return f"{prefix}-{role}{number:02d}-{site_code.upper()}"

        return f"{role}{number:02d}-{site_code.upper()}"

    def parse_hostname(self, hostname: str) -> DeviceName:
        """Parse um hostname."""
        return DeviceName.parse(hostname)

    def validate_hostname(self, hostname: str) -> bool:
        """Valida formato do hostname."""
        try:
            DeviceName.parse(hostname)
            return True
        except ValueError:
            return False

    # =========================================================================
    # INTERFACE NAMING
    # =========================================================================

    def generate_interface_name(
        self,
        vendor: str,
        interface_type: str,
        **kwargs
    ) -> str:
        """
        Gera nome de interface para vendor especifico.

        Args:
            vendor: Nome do vendor (huawei_vrp, juniper_junos, etc)
            interface_type: Tipo de interface (100g, 10g, bundle, loopback, etc)
            **kwargs: Parametros da interface (slot, port, id, etc)

        Returns:
            Nome da interface formatado

        Exemplo:
            >>> naming.generate_interface_name("huawei_vrp", "100g", slot=1, subslot=0, port=1)
            '100GE1/0/1'
        """
        if vendor not in self.INTERFACE_PATTERNS:
            raise ValueError(f"Unknown vendor: {vendor}")

        vendor_patterns = self.INTERFACE_PATTERNS[vendor]

        if interface_type not in vendor_patterns:
            raise ValueError(
                f"Unknown interface type '{interface_type}' for {vendor}. "
                f"Valid types: {list(vendor_patterns.keys())}"
            )

        pattern = vendor_patterns[interface_type]
        return pattern.format(**kwargs)

    def generate_subinterface_name(
        self,
        vendor: str,
        parent_interface: str,
        vlan_or_unit: int
    ) -> str:
        """
        Gera nome de subinterface.

        Args:
            vendor: Nome do vendor
            parent_interface: Interface pai
            vlan_or_unit: VLAN ID ou unit number
        """
        if vendor == "huawei_vrp":
            return f"{parent_interface}.{vlan_or_unit}"
        elif vendor == "juniper_junos":
            return f"{parent_interface}.{vlan_or_unit}"
        elif vendor == "cisco_iosxr":
            return f"{parent_interface}.{vlan_or_unit}"
        elif vendor == "nokia_sr":
            return f"{parent_interface}:{vlan_or_unit}"
        else:
            return f"{parent_interface}.{vlan_or_unit}"

    def generate_interface_description(
        self,
        interface_type: str,
        peer: str,
        circuit_id: Optional[str] = None,
        bandwidth: Optional[str] = None
    ) -> str:
        """
        Gera descricao padronizada de interface.

        Args:
            interface_type: Tipo (CORE, PEERING, CUSTOMER, L3VPN, etc)
            peer: Peer/destino
            circuit_id: ID do circuito (opcional)
            bandwidth: Bandwidth (opcional)

        Returns:
            Descricao formatada

        Exemplo:
            >>> naming.generate_interface_description("CORE", "P01-BRRJ01", "CKT-12345", "100G")
            'CORE:P01-BRRJ01:CKT-12345:100G'
        """
        parts = [interface_type.upper(), peer]
        if circuit_id:
            parts.append(circuit_id)
        if bandwidth:
            parts.append(bandwidth)
        return ":".join(parts)

    # =========================================================================
    # VLAN NAMING
    # =========================================================================

    def generate_vlan_name(
        self,
        vlan_type: str,
        identifier: str,
        site: Optional[str] = None
    ) -> str:
        """
        Gera nome de VLAN.

        Args:
            vlan_type: Tipo (MGMT, PEER, CUST, INFRA)
            identifier: Identificador
            site: Codigo do site (opcional)

        Returns:
            Nome da VLAN (ex: MGMT_ROUTERS_BRSP01)
        """
        parts = [vlan_type.upper(), identifier.upper()]
        if site:
            parts.append(site.upper())
        return "_".join(parts)

    def get_vlan_range(self, range_type: str) -> Tuple[int, int]:
        """
        Retorna range de VLANs para um tipo.

        Args:
            range_type: Tipo (management, infrastructure, peering, customers, reserved)

        Returns:
            Tupla (start, end)
        """
        ranges = {
            "management": (1, 99),
            "infrastructure": (100, 499),
            "peering": (500, 999),
            "customers": (1000, 3999),
            "reserved": (4000, 4094),
        }
        return ranges.get(range_type, (1, 4094))

    # =========================================================================
    # VPN/VRF NAMING
    # =========================================================================

    def generate_vrf_name(
        self,
        customer: str,
        service_type: str = "CORP"
    ) -> str:
        """
        Gera nome de VRF.

        Args:
            customer: Nome do cliente
            service_type: Tipo do servico (CORP, INTERNET, MPLS, etc)

        Returns:
            Nome do VRF (ex: VRF_EMPRESA-XYZ_CORP)
        """
        customer_clean = self._sanitize_name(customer)
        return f"VRF_{customer_clean}_{service_type.upper()}"

    def generate_rd(self, asn: int, customer_id: int) -> str:
        """
        Gera Route Distinguisher.

        Args:
            asn: ASN do provedor
            customer_id: ID do cliente

        Returns:
            RD (ex: 64500:1001)
        """
        return f"{asn}:{customer_id}"

    def generate_rt(self, asn: int, vpn_id: int) -> str:
        """
        Gera Route Target.

        Args:
            asn: ASN do provedor
            vpn_id: ID da VPN

        Returns:
            RT (ex: 64500:1001)
        """
        return f"{asn}:{vpn_id}"

    def generate_vpls_name(
        self,
        customer: str,
        service_id: str
    ) -> str:
        """Gera nome de VPLS."""
        customer_clean = self._sanitize_name(customer)
        return f"VPLS_{customer_clean}_{service_id}"

    def generate_vpws_name(
        self,
        customer: str,
        circuit_id: str
    ) -> str:
        """Gera nome de VPWS."""
        customer_clean = self._sanitize_name(customer)
        return f"VPWS_{customer_clean}_{circuit_id}"

    def generate_vsi_name(
        self,
        customer: str,
        service_id: str
    ) -> str:
        """Gera nome de VSI (Huawei)."""
        customer_clean = self._sanitize_name(customer)
        return f"VSI_{customer_clean}_{service_id}"

    # =========================================================================
    # TUNNEL NAMING
    # =========================================================================

    def generate_te_tunnel_name(
        self,
        source: str,
        destination: str,
        path_option: str = "PRIMARY"
    ) -> str:
        """
        Gera nome de tunel TE.

        Args:
            source: Device de origem
            destination: Device de destino
            path_option: Opcao de path (PRIMARY, BACKUP, LATENCY)

        Returns:
            Nome do tunel (ex: TE_PE01-BRSP01_PE02-BRRJ01_PRIMARY)
        """
        return f"TE_{source}_{destination}_{path_option.upper()}"

    def generate_sr_policy_name(
        self,
        color: int,
        endpoint: str,
        intent: str = "DEFAULT"
    ) -> str:
        """
        Gera nome de SR Policy.

        Args:
            color: Color value
            endpoint: Endpoint address/name
            intent: Intent (LOWLAT, HIGHBW, etc)

        Returns:
            Nome da policy (ex: SRP_100_PE02-BRRJ01_LOWLAT)
        """
        return f"SRP_{color}_{endpoint}_{intent.upper()}"

    def generate_srv6_policy_name(
        self,
        color: int,
        tail_end: str
    ) -> str:
        """Gera nome de SRv6 Policy."""
        return f"SRV6_{color}_{tail_end}"

    # =========================================================================
    # POLICY NAMING
    # =========================================================================

    def generate_route_policy_name(
        self,
        direction: str,
        scope: str,
        purpose: str = "DEFAULT"
    ) -> str:
        """
        Gera nome de route policy.

        Args:
            direction: Direcao (IMPORT, EXPORT)
            scope: Escopo (CUSTOMER, UPSTREAM, PEER)
            purpose: Proposito

        Returns:
            Nome (ex: IMPORT-CUSTOMER-DEFAULT)
        """
        return f"{direction.upper()}-{scope.upper()}-{purpose.upper()}"

    def generate_prefix_list_name(
        self,
        direction: str,
        scope: str
    ) -> str:
        """Gera nome de prefix-list."""
        return f"PL-{direction.upper()}-{scope.upper()}"

    def generate_community_list_name(self, purpose: str) -> str:
        """Gera nome de community-list."""
        return f"CL-{purpose.upper()}"

    # =========================================================================
    # HELPERS
    # =========================================================================

    def _sanitize_name(self, name: str) -> str:
        """Sanitiza nome removendo caracteres invalidos."""
        # Remove espacos e converte para uppercase
        sanitized = name.strip().upper()
        # Substitui espacos por hifens
        sanitized = re.sub(r'\s+', '-', sanitized)
        # Remove caracteres especiais (mantem letras, numeros e hifens)
        sanitized = re.sub(r'[^A-Z0-9-]', '', sanitized)
        return sanitized

    def validate_name(self, name: str, name_type: str) -> Tuple[bool, Optional[str]]:
        """
        Valida um nome conforme o tipo.

        Args:
            name: Nome a validar
            name_type: Tipo (site, hostname, vrf, vlan)

        Returns:
            Tupla (is_valid, error_message)
        """
        validators = {
            "site": self.validate_site_code,
            "hostname": self.validate_hostname,
        }

        if name_type in validators:
            is_valid = validators[name_type](name)
            if is_valid:
                return True, None
            return False, f"Invalid {name_type} format: {name}"

        return True, None


# Instancia global para uso simplificado
_default_naming = NamingConvention()


def generate_hostname(role: str, number: int, site_code: str) -> str:
    """Funcao de conveniencia para gerar hostname."""
    return _default_naming.generate_hostname(role, number, site_code)


def generate_vrf_name(customer: str, service_type: str = "CORP") -> str:
    """Funcao de conveniencia para gerar nome de VRF."""
    return _default_naming.generate_vrf_name(customer, service_type)


if __name__ == "__main__":
    # Exemplos de uso
    naming = NamingConvention()

    print("=== Site Codes ===")
    print(naming.generate_site_code("BR", "SP", 1))  # BRSP01
    print(naming.generate_site_code("BR", "RJ", 2))  # BRRJ02

    print("\n=== Hostnames ===")
    print(naming.generate_hostname("PE", 1, "BRSP01"))  # PE01-BRSP01
    print(naming.generate_hostname("P", 2, "BRRJ01"))   # P02-BRRJ01
    print(naming.generate_hostname("RR", 1, "BRSP01")) # RR01-BRSP01

    print("\n=== Interfaces ===")
    print(naming.generate_interface_name("huawei_vrp", "100g", slot=1, subslot=0, port=1))
    print(naming.generate_interface_name("juniper_junos", "10g", fpc=0, pic=0, port=0))
    print(naming.generate_interface_name("cisco_iosxr", "100g", rack=0, slot=0, instance=0, port=1))

    print("\n=== VPN Names ===")
    print(naming.generate_vrf_name("Empresa XYZ", "CORP"))
    print(naming.generate_rd(64500, 1001))
    print(naming.generate_rt(64500, 1001))
    print(naming.generate_vpls_name("Banco ABC", "001"))
    print(naming.generate_vpws_name("Empresa XYZ", "CKT12345"))

    print("\n=== Descriptions ===")
    print(naming.generate_interface_description("CORE", "P01-BRRJ01", "CKT-12345", "100G"))
