#!/usr/bin/env python3
"""
render.py - Script principal para renderizar configuracoes de rede

Uso:
    python scripts/render.py --device PE01-BRSP01 --output generated/
    python scripts/render.py --all --output generated/
    python scripts/render.py --service VRF_CUSTOMER_A --output generated/
"""

import argparse
import os
import sys
from pathlib import Path
from typing import Optional, List, Dict, Any

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from core.loader import ConfigLoader
from core.renderer import TemplateRenderer
from core.validator import ConfigValidator
from core.naming import NamingConvention


class NetworkConfigRenderer:
    """Renderizador principal de configuracoes de rede."""

    def __init__(self, base_path: Path, output_path: Path):
        self.base_path = base_path
        self.output_path = output_path
        self.loader = ConfigLoader(base_path)
        self.renderer = TemplateRenderer(base_path / "templates")
        self.validator = ConfigValidator()
        self.naming = NamingConvention()

    def render_device(
        self,
        device_file: Path,
        services: Optional[List[str]] = None,
        validate_only: bool = False
    ) -> Dict[str, Any]:
        """Renderiza configuracao completa de um device."""
        results = {
            "device": device_file.stem,
            "status": "success",
            "errors": [],
            "warnings": [],
            "files_generated": []
        }

        try:
            # Load device configuration
            device_config = self.loader.load_yaml(device_file)
            if not device_config:
                raise ValueError(f"Empty device configuration: {device_file}")

            device = device_config.get("device", device_config)
            vendor = device.get("vendor", "huawei_vrp")
            hostname = device.get("hostname", device_file.stem)

            print(f"\nRendering: {hostname} ({vendor})")

            # Load complete config with all layers
            full_config = self.loader.load_complete_config(
                vendor=vendor,
                technology="base",
                device_hostname=hostname,
                service_name=None
            )

            # Merge device-specific config
            full_config["device"] = device
            full_config["hostname"] = hostname
            full_config["vendor"] = vendor

            # Validate configuration
            validation_errors = self.validator.validate_device_config(device)
            if validation_errors:
                results["warnings"].extend(validation_errors)
                print(f"  Warnings: {len(validation_errors)}")

            if validate_only:
                results["status"] = "validated"
                return results

            # Create output directory
            device_output = self.output_path / hostname
            device_output.mkdir(parents=True, exist_ok=True)

            # Render base configuration
            base_templates = [
                ("routing/isis.j2", "isis.cfg"),
                ("routing/bgp.j2", "bgp.cfg"),
                ("interfaces/base.j2", "interfaces.cfg"),
            ]

            for template_path, output_file in base_templates:
                template_full_path = f"{vendor}/{template_path}"
                if (self.base_path / "templates" / template_full_path).exists():
                    try:
                        rendered = self.renderer.render(template_full_path, full_config)
                        output_path = device_output / output_file
                        output_path.write_text(rendered)
                        results["files_generated"].append(str(output_path))
                        print(f"  Generated: {output_file}")
                    except Exception as e:
                        results["warnings"].append(f"Template {template_path}: {e}")

            # Render service configurations (VPNs)
            services_path = self.base_path / "inventory" / "services"
            if services_path.exists():
                for service_file in services_path.glob("*.yaml"):
                    if services and service_file.stem not in services:
                        continue

                    service_config = self.loader.load_yaml(service_file)
                    if not service_config:
                        continue

                    # Check if service applies to this device
                    service_devices = service_config.get("devices", [])
                    if hostname not in service_devices and not services:
                        continue

                    self._render_service(
                        device_output,
                        full_config,
                        service_config,
                        vendor,
                        results
                    )

            # Generate combined running config
            self._generate_running_config(device_output, hostname, results)

        except Exception as e:
            results["status"] = "error"
            results["errors"].append(str(e))
            print(f"  ERROR: {e}")

        return results

    def _render_service(
        self,
        output_dir: Path,
        device_config: Dict,
        service_config: Dict,
        vendor: str,
        results: Dict
    ) -> None:
        """Renderiza configuracao de um servico (VPN)."""
        service_type = service_config.get("type", "l3vpn")
        service_name = service_config.get("name", "unknown")

        template_map = {
            "l3vpn": "vpn/l3vpn.j2",
            "l2vpn": "vpn/l2vpn.j2",
            "vpls": "vpn/vpls.j2",
            "vpws": "vpn/vpws.j2",
            "evpn": "vpn/evpn.j2",
        }

        template_path = template_map.get(service_type)
        if not template_path:
            results["warnings"].append(f"Unknown service type: {service_type}")
            return

        full_template = f"{vendor}/{template_path}"
        if not (self.base_path / "templates" / full_template).exists():
            results["warnings"].append(f"Template not found: {full_template}")
            return

        try:
            # Merge service config with device config
            render_context = {**device_config}
            render_context["vpn"] = service_config
            render_context["l2vpn"] = service_config  # For L2VPN templates
            render_context["customer"] = service_config.get("customer", {})

            rendered = self.renderer.render(full_template, render_context)

            output_file = output_dir / f"{service_type}_{service_name}.cfg"
            output_file.write_text(rendered)
            results["files_generated"].append(str(output_file))
            print(f"  Generated: {service_type}_{service_name}.cfg")

        except Exception as e:
            results["warnings"].append(f"Service {service_name}: {e}")

    def _generate_running_config(
        self,
        output_dir: Path,
        hostname: str,
        results: Dict
    ) -> None:
        """Gera arquivo de configuracao running combinado."""
        running_config = []
        running_config.append(f"# Running Configuration for {hostname}")
        running_config.append(f"# Generated by NOC N3")
        running_config.append(f"# {'-'*50}")
        running_config.append("")

        # Combine all generated files in order
        config_order = [
            "interfaces.cfg",
            "isis.cfg",
            "bgp.cfg",
        ]

        # Add base configs
        for cfg_file in config_order:
            cfg_path = output_dir / cfg_file
            if cfg_path.exists():
                running_config.append(f"# === {cfg_file} ===")
                running_config.append(cfg_path.read_text())
                running_config.append("")

        # Add service configs
        for cfg_file in sorted(output_dir.glob("l*vpn_*.cfg")):
            running_config.append(f"# === {cfg_file.name} ===")
            running_config.append(cfg_file.read_text())
            running_config.append("")

        for cfg_file in sorted(output_dir.glob("vpls_*.cfg")):
            running_config.append(f"# === {cfg_file.name} ===")
            running_config.append(cfg_file.read_text())
            running_config.append("")

        # Write combined config
        running_path = output_dir / "running.cfg"
        running_path.write_text("\n".join(running_config))
        results["files_generated"].append(str(running_path))
        print(f"  Generated: running.cfg")

    def render_all(self, validate_only: bool = False) -> List[Dict]:
        """Renderiza todos os devices encontrados no inventory."""
        results = []
        devices_path = self.base_path / "inventory" / "devices"

        if not devices_path.exists():
            print(f"No devices directory found at: {devices_path}")
            return results

        device_files = list(devices_path.glob("*.yaml"))
        device_files.extend(devices_path.glob("*.yml"))

        # Filter out example files
        device_files = [f for f in device_files if not f.name.endswith(".example")]

        print(f"Found {len(device_files)} device(s) to process")

        for device_file in sorted(device_files):
            result = self.render_device(device_file, validate_only=validate_only)
            results.append(result)

        return results


def main():
    parser = argparse.ArgumentParser(
        description='Render network configurations from YAML inventory'
    )
    parser.add_argument(
        '--device', '-d',
        help='Device hostname or path to device YAML file'
    )
    parser.add_argument(
        '--service', '-s',
        action='append',
        help='Service name to render (can be specified multiple times)'
    )
    parser.add_argument(
        '--all', '-a',
        action='store_true',
        help='Render all devices in inventory'
    )
    parser.add_argument(
        '--output', '-o',
        required=True,
        help='Output directory for generated configurations'
    )
    parser.add_argument(
        '--base-path', '-b',
        default='.',
        help='Base path for NOC N3 repository (default: current directory)'
    )
    parser.add_argument(
        '--validate-only', '-v',
        action='store_true',
        help='Only validate configurations, do not generate files'
    )
    parser.add_argument(
        '--verbose',
        action='store_true',
        help='Enable verbose output'
    )

    args = parser.parse_args()

    base_path = Path(args.base_path).resolve()
    output_path = Path(args.output).resolve()

    if not base_path.exists():
        print(f"Error: Base path does not exist: {base_path}")
        sys.exit(1)

    # Create output directory
    output_path.mkdir(parents=True, exist_ok=True)

    renderer = NetworkConfigRenderer(base_path, output_path)

    if args.all:
        results = renderer.render_all(validate_only=args.validate_only)
    elif args.device:
        device_path = Path(args.device)
        if not device_path.exists():
            # Try to find device in inventory
            device_path = base_path / "inventory" / "devices" / f"{args.device}.yaml"
            if not device_path.exists():
                device_path = base_path / "inventory" / "devices" / f"{args.device}.yml"

        if not device_path.exists():
            print(f"Error: Device not found: {args.device}")
            sys.exit(1)

        results = [renderer.render_device(
            device_path,
            services=args.service,
            validate_only=args.validate_only
        )]
    else:
        parser.print_help()
        sys.exit(1)

    # Print summary
    print("\n" + "="*60)
    print("RENDERING SUMMARY")
    print("="*60)

    total_files = 0
    total_errors = 0
    total_warnings = 0

    for result in results:
        status = result["status"]
        device = result["device"]
        files_count = len(result["files_generated"])
        errors_count = len(result["errors"])
        warnings_count = len(result["warnings"])

        total_files += files_count
        total_errors += errors_count
        total_warnings += warnings_count

        status_icon = "✓" if status == "success" else "✗" if status == "error" else "○"
        print(f"{status_icon} {device}: {files_count} files, {errors_count} errors, {warnings_count} warnings")

        if args.verbose:
            for error in result["errors"]:
                print(f"    ERROR: {error}")
            for warning in result["warnings"]:
                print(f"    WARNING: {warning}")

    print("-"*60)
    print(f"Total: {total_files} files generated, {total_errors} errors, {total_warnings} warnings")

    if total_errors > 0:
        sys.exit(1)


if __name__ == "__main__":
    main()
