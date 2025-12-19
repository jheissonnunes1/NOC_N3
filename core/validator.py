# core/validator.py
"""
ConfigValidator - Validacao de configuracoes YAML e templates
"""

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union


class ValidationError(Exception):
    """Erro de validacao."""
    def __init__(self, message: str, path: str = "", details: Optional[List[str]] = None):
        self.message = message
        self.path = path
        self.details = details or []
        super().__init__(self.message)


class ConfigValidator:
    """
    Validador de configuracoes.

    Uso:
        validator = ConfigValidator(schema_path)
        is_valid, errors = validator.validate(config)
    """

    def __init__(self, schema_path: Optional[Union[str, Path]] = None):
        """
        Inicializa o validador.

        Args:
            schema_path: Caminho para diretorio de schemas JSON
        """
        self.schema_path = Path(schema_path) if schema_path else None
        self._schemas: Dict[str, Any] = {}

    def load_schema(self, schema_name: str) -> Dict[str, Any]:
        """
        Carrega um schema JSON.

        Args:
            schema_name: Nome do schema (sem extensao)

        Returns:
            Dicionario com o schema
        """
        if schema_name in self._schemas:
            return self._schemas[schema_name]

        if not self.schema_path:
            raise FileNotFoundError("Schema path not configured")

        schema_file = self.schema_path / f"{schema_name}.schema.json"
        if not schema_file.exists():
            raise FileNotFoundError(f"Schema not found: {schema_file}")

        with open(schema_file, 'r') as f:
            schema = json.load(f)

        self._schemas[schema_name] = schema
        return schema

    def validate_ip_address(self, ip: str, version: int = 4) -> Tuple[bool, Optional[str]]:
        """
        Valida endereco IP.

        Args:
            ip: Endereco IP a validar
            version: Versao do IP (4 ou 6)

        Returns:
            Tupla (is_valid, error_message)
        """
        from ipaddress import ip_address, AddressValueError

        try:
            addr = ip_address(ip)
            if version == 4 and addr.version != 4:
                return False, f"Expected IPv4, got IPv6: {ip}"
            if version == 6 and addr.version != 6:
                return False, f"Expected IPv6, got IPv4: {ip}"
            return True, None
        except AddressValueError as e:
            return False, f"Invalid IP address: {ip} - {str(e)}"

    def validate_ip_prefix(self, prefix: str, version: int = 4) -> Tuple[bool, Optional[str]]:
        """
        Valida prefixo IP (CIDR).

        Args:
            prefix: Prefixo a validar (ex: 10.0.0.0/24)
            version: Versao do IP

        Returns:
            Tupla (is_valid, error_message)
        """
        from ipaddress import ip_network, NetmaskValueError, AddressValueError

        try:
            network = ip_network(prefix, strict=False)
            if version == 4 and network.version != 4:
                return False, f"Expected IPv4 prefix, got IPv6: {prefix}"
            if version == 6 and network.version != 6:
                return False, f"Expected IPv6 prefix, got IPv4: {prefix}"
            return True, None
        except (NetmaskValueError, AddressValueError) as e:
            return False, f"Invalid IP prefix: {prefix} - {str(e)}"

    def validate_asn(self, asn: int) -> Tuple[bool, Optional[str]]:
        """
        Valida ASN.

        Args:
            asn: Numero do AS

        Returns:
            Tupla (is_valid, error_message)
        """
        if not isinstance(asn, int):
            return False, f"ASN must be integer, got {type(asn).__name__}"

        if asn < 1:
            return False, f"ASN must be positive: {asn}"

        if asn > 4294967295:
            return False, f"ASN exceeds 4-byte limit: {asn}"

        # ASNs reservados
        reserved_ranges = [
            (0, 0, "Reserved"),
            (23456, 23456, "AS_TRANS"),
            (64496, 64511, "Documentation"),
            (65535, 65535, "Reserved"),
            (4200000000, 4294967294, "Private use"),
            (4294967295, 4294967295, "Reserved"),
        ]

        for start, end, name in reserved_ranges:
            if start <= asn <= end:
                return True, f"Warning: ASN {asn} is in {name} range"

        return True, None

    def validate_rd_rt(self, value: str) -> Tuple[bool, Optional[str]]:
        """
        Valida Route Distinguisher ou Route Target.

        Args:
            value: RD/RT a validar (ex: 64500:1001 ou 10.0.0.1:100)

        Returns:
            Tupla (is_valid, error_message)
        """
        # Formato ASN:NN
        pattern_asn = r'^(\d+):(\d+)$'
        # Formato IP:NN
        pattern_ip = r'^(\d+\.\d+\.\d+\.\d+):(\d+)$'

        match_asn = re.match(pattern_asn, value)
        match_ip = re.match(pattern_ip, value)

        if match_asn:
            asn = int(match_asn.group(1))
            nn = int(match_asn.group(2))

            if asn > 65535 and nn > 65535:
                return False, f"For 4-byte ASN, NN must be <= 65535: {value}"
            if asn <= 65535 and nn > 4294967295:
                return False, f"NN exceeds limit: {value}"

            return True, None

        if match_ip:
            ip = match_ip.group(1)
            nn = int(match_ip.group(2))

            is_valid, error = self.validate_ip_address(ip)
            if not is_valid:
                return False, f"Invalid IP in RD/RT: {error}"

            if nn > 65535:
                return False, f"NN must be <= 65535 for IP:NN format: {value}"

            return True, None

        return False, f"Invalid RD/RT format: {value}. Expected ASN:NN or IP:NN"

    def validate_vlan_id(self, vlan_id: int) -> Tuple[bool, Optional[str]]:
        """
        Valida VLAN ID.

        Args:
            vlan_id: ID da VLAN

        Returns:
            Tupla (is_valid, error_message)
        """
        if not isinstance(vlan_id, int):
            return False, f"VLAN ID must be integer, got {type(vlan_id).__name__}"

        if vlan_id < 1 or vlan_id > 4094:
            return False, f"VLAN ID must be between 1 and 4094: {vlan_id}"

        # VLANs reservadas
        if vlan_id == 1:
            return True, "Warning: VLAN 1 is default VLAN"
        if vlan_id >= 4000:
            return True, f"Warning: VLAN {vlan_id} is in reserved range"

        return True, None

    def validate_hostname(self, hostname: str) -> Tuple[bool, Optional[str]]:
        """
        Valida hostname.

        Args:
            hostname: Nome do device

        Returns:
            Tupla (is_valid, error_message)
        """
        if not hostname:
            return False, "Hostname cannot be empty"

        if len(hostname) > 63:
            return False, f"Hostname exceeds 63 characters: {len(hostname)}"

        # RFC 1123 compliant
        pattern = r'^[a-zA-Z][a-zA-Z0-9-]*[a-zA-Z0-9]$|^[a-zA-Z]$'
        if not re.match(pattern, hostname):
            return False, f"Hostname must start with letter and contain only alphanumeric and hyphens: {hostname}"

        if '--' in hostname:
            return False, f"Hostname cannot contain consecutive hyphens: {hostname}"

        return True, None

    def validate_l3vpn(self, config: Dict[str, Any]) -> Tuple[bool, List[str]]:
        """
        Valida configuracao de L3VPN.

        Args:
            config: Dicionario com configuracao L3VPN

        Returns:
            Tupla (is_valid, list_of_errors)
        """
        errors = []

        # Campos obrigatorios
        required_fields = ['name', 'rd', 'rt_import', 'rt_export']
        for field in required_fields:
            if field not in config:
                errors.append(f"Missing required field: {field}")

        if errors:
            return False, errors

        # Validar RD
        is_valid, error = self.validate_rd_rt(config['rd'])
        if not is_valid:
            errors.append(f"RD: {error}")

        # Validar RTs
        for rt in config.get('rt_import', []):
            is_valid, error = self.validate_rd_rt(rt)
            if not is_valid:
                errors.append(f"RT Import: {error}")

        for rt in config.get('rt_export', []):
            is_valid, error = self.validate_rd_rt(rt)
            if not is_valid:
                errors.append(f"RT Export: {error}")

        # Validar interfaces
        for intf in config.get('interfaces', []):
            if 'name' not in intf:
                errors.append("Interface missing 'name' field")
            if 'ipv4_address' in intf:
                is_valid, error = self.validate_ip_prefix(intf['ipv4_address'])
                if not is_valid:
                    errors.append(f"Interface {intf.get('name', '?')}: {error}")

        return len(errors) == 0, errors

    def validate_device(self, config: Dict[str, Any]) -> Tuple[bool, List[str]]:
        """
        Valida configuracao de device.

        Args:
            config: Dicionario com configuracao do device

        Returns:
            Tupla (is_valid, list_of_errors)
        """
        errors = []
        device = config.get('device', config)

        # Hostname
        if 'hostname' in device:
            is_valid, error = self.validate_hostname(device['hostname'])
            if not is_valid:
                errors.append(f"Hostname: {error}")
        else:
            errors.append("Missing required field: hostname")

        # Vendor
        valid_vendors = ['huawei_vrp', 'juniper_junos', 'cisco_iosxr', 'nokia_sr']
        if 'vendor' in device:
            if device['vendor'] not in valid_vendors:
                errors.append(f"Invalid vendor: {device['vendor']}. Valid: {valid_vendors}")

        # Loopbacks
        for lo in device.get('loopbacks', []):
            if 'ip' in lo:
                is_valid, error = self.validate_ip_prefix(lo['ip'])
                if not is_valid:
                    errors.append(f"Loopback {lo.get('name', '?')}: {error}")

        # Interfaces
        for intf in device.get('interfaces', []):
            if 'ip' in intf:
                is_valid, error = self.validate_ip_prefix(intf['ip'])
                if not is_valid:
                    errors.append(f"Interface {intf.get('name', '?')}: {error}")

        # BGP
        if 'routing' in device and 'bgp' in device['routing']:
            bgp = device['routing']['bgp']
            if 'asn' in bgp:
                is_valid, error = self.validate_asn(bgp['asn'])
                if not is_valid:
                    errors.append(f"BGP ASN: {error}")

        return len(errors) == 0, errors

    def validate_yaml_syntax(self, content: str) -> Tuple[bool, Optional[str]]:
        """
        Valida sintaxe YAML.

        Args:
            content: Conteudo YAML como string

        Returns:
            Tupla (is_valid, error_message)
        """
        import yaml

        try:
            yaml.safe_load(content)
            return True, None
        except yaml.YAMLError as e:
            return False, str(e)

    def validate_file(self, filepath: Union[str, Path]) -> Tuple[bool, List[str]]:
        """
        Valida um arquivo YAML.

        Args:
            filepath: Caminho para o arquivo

        Returns:
            Tupla (is_valid, list_of_errors)
        """
        import yaml

        filepath = Path(filepath)
        errors = []

        if not filepath.exists():
            return False, [f"File not found: {filepath}"]

        try:
            with open(filepath, 'r') as f:
                content = f.read()
        except Exception as e:
            return False, [f"Failed to read file: {e}"]

        # Validar sintaxe YAML
        is_valid, error = self.validate_yaml_syntax(content)
        if not is_valid:
            return False, [f"YAML syntax error: {error}"]

        # Carregar e validar conteudo
        try:
            data = yaml.safe_load(content)
        except yaml.YAMLError as e:
            return False, [f"YAML parse error: {e}"]

        # Detectar tipo de arquivo e validar
        if 'device' in data:
            return self.validate_device(data)
        elif 'l3vpn' in data:
            return self.validate_l3vpn(data['l3vpn'])
        elif 'l2vpn' in data:
            # TODO: implementar validate_l2vpn
            return True, []

        return True, []


if __name__ == "__main__":
    # Exemplo de uso
    validator = ConfigValidator()

    print("=== Validacao de IP ===")
    print(validator.validate_ip_address("10.0.0.1"))
    print(validator.validate_ip_address("300.0.0.1"))

    print("\n=== Validacao de RD/RT ===")
    print(validator.validate_rd_rt("64500:1001"))
    print(validator.validate_rd_rt("10.0.0.1:100"))
    print(validator.validate_rd_rt("invalid"))

    print("\n=== Validacao de L3VPN ===")
    l3vpn_config = {
        "name": "VRF_TEST",
        "rd": "64500:1001",
        "rt_import": ["64500:1001"],
        "rt_export": ["64500:1001"],
        "interfaces": [
            {"name": "GE0/0/1", "ipv4_address": "10.0.0.1/30"}
        ]
    }
    print(validator.validate_l3vpn(l3vpn_config))
