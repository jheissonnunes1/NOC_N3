#!/usr/bin/env python3
"""
init_client.py - Script para inicializar repositorio de novo cliente

Uso:
    python scripts/init_client.py --name "ISP-ACME" --vendors huawei,juniper --output ../cliente-isp-acme
"""

import argparse
import os
import subprocess
from pathlib import Path
from typing import List


def create_directory_structure(base_path: Path, vendors: List[str]) -> None:
    """Cria estrutura de diretorios para o cliente."""

    directories = [
        "config",
        "inventory/sites",
        "inventory/devices",
        "inventory/services",
        "inventory/group_vars",
        "defaults_override/vendors",
        "defaults_override/technologies",
        "defaults_override/naming",
        "generated",
        "scripts",
        "playbooks",
    ]

    # Diretorios de override por vendor
    for vendor in vendors:
        directories.extend([
            f"templates_override/{vendor}/vpn",
            f"templates_override/{vendor}/srv6",
            f"templates_override/{vendor}/routing",
        ])

    for d in directories:
        (base_path / d).mkdir(parents=True, exist_ok=True)
        print(f"  Created: {d}/")


def create_client_config(base_path: Path, name: str, vendors: List[str]) -> None:
    """Cria arquivo de configuracao do cliente."""

    # Gerar codigo curto a partir do nome
    short_name = name.lower().replace(" ", "-").replace("_", "-")
    code = "".join([w[0:3].upper() for w in name.split("-")[:2]])

    config = f'''# config/client.yaml
# Configuracao do cliente {name}
---
meta:
  schema_version: "1.0"
  created_by: "init_client.py"

client:
  name: "{name}"
  code: "{code}"
  short_name: "{short_name}"
  country: "BR"

vendors_enabled:
{chr(10).join(f"  - {v}" for v in vendors)}

technologies_enabled:
  - l3vpn
  - l2vpn
  - sr_mpls
  - vpls

noc_n3_version: "v1.0.0"

naming:
  use_overrides: false

rendering:
  output_format: "directory"
  include_comments: true
  validate_before_save: true

bgp:
  our_asn: 64500  # ALTERAR para ASN real
  customer_asn: null

contacts:
  technical: "noc@{short_name}.local"
  commercial: "comercial@{short_name}.local"
'''

    config_file = base_path / "config" / "client.yaml"
    config_file.write_text(config)
    print(f"  Created: config/client.yaml")


def create_naming_overrides(base_path: Path, name: str) -> None:
    """Cria arquivo de overrides de naming."""

    code = "".join([w[0:3].upper() for w in name.split("-")[:2]])

    content = f'''# config/naming_overrides.yaml
# Customizacoes de naming convention para {name}
# Descomente e edite conforme necessario
---
naming_overrides:
  # Sites - descomente para usar padrao customizado
  # sites:
  #   pattern: "{code}-{{region}}-{{number}}"
  #   examples:
  #     - "{code}-SUL-001"
  #     - "{code}-SE-002"

  # Hostnames - descomente para usar padrao customizado
  # hostnames:
  #   pattern: "{code}-{{role}}{{number}}-{{site}}"
  #   examples:
  #     - "{code}-PE01-SUL001"

  # VRFs - descomente para usar padrao customizado
  # vpn:
  #   l3vpn:
  #     vrf_pattern: "L3-{{customer}}-{{region}}"
  #     examples:
  #       - "L3-CLIENTEA-SUL"
'''

    file_path = base_path / "config" / "naming_overrides.yaml"
    file_path.write_text(content)
    print(f"  Created: config/naming_overrides.yaml")


def create_gitignore(base_path: Path) -> None:
    """Cria arquivo .gitignore."""

    content = '''# .gitignore

# Arquivos gerados
generated/

# Secrets descriptografados
*.decrypted.yml
*.decrypted.yaml
secrets.yml
secrets.yaml

# Arquivos temporarios
*.tmp
*.bak
*.swp
*~

# Python
__pycache__/
*.py[cod]
.pytest_cache/
.coverage
htmlcov/

# IDE
.vscode/
.idea/
*.sublime-*

# OS
.DS_Store
Thumbs.db

# Logs
*.log
logs/

# Ansible
*.retry

# Keys (NUNCA commitar chaves!)
*.key
*.pem
age-key*.txt
'''

    file_path = base_path / ".gitignore"
    file_path.write_text(content)
    print(f"  Created: .gitignore")


def create_readme(base_path: Path, name: str) -> None:
    """Cria README do cliente."""

    content = f'''# {name}

Repositorio de configuracoes de rede para {name}.

## Estrutura

```
├── config/
│   ├── client.yaml          # Configuracao do cliente
│   └── naming_overrides.yaml # Customizacoes de naming
├── inventory/
│   ├── sites/                # Definicoes de sites
│   ├── devices/              # Definicoes de devices
│   ├── services/             # Definicoes de VPNs
│   └── group_vars/
│       └── secrets.enc.yml   # Secrets (SOPS encrypted)
├── defaults_override/        # Overrides de defaults
├── templates_override/       # Overrides de templates
├── generated/                # Configs geradas (gitignore)
├── noc_n3/                   # Submodule NOC_N3
└── playbooks/                # Playbooks especificos
```

## Uso

### Gerar configuracoes

```bash
# Gerar config de um device
python noc_n3/scripts/render.py \\
  --device inventory/devices/pe01.yaml \\
  --output generated/pe01/

# Gerar todas as configs
python noc_n3/scripts/render.py --all --output generated/
```

### Validar

```bash
./noc_n3/scripts/validate-all.sh
```

### Atualizar NOC_N3

```bash
cd noc_n3
git fetch origin
git checkout v2.0.0
cd ..
git add noc_n3
git commit -m "chore: Update NOC_N3 to v2.0.0"
```

## Documentacao

Ver documentacao completa em `noc_n3/CLAUDE.md`.
'''

    file_path = base_path / "README.md"
    file_path.write_text(content)
    print(f"  Created: README.md")


def create_sops_config(base_path: Path) -> None:
    """Cria configuracao SOPS para o cliente."""

    content = '''# .sops.yaml
# Configuracao SOPS para encryption de secrets
# IMPORTANTE: Substitua as chaves Age abaixo pelas chaves reais

creation_rules:
  # Arquivos de secrets
  - path_regex: .*\.enc\.(yml|yaml)$
    age:
      # Chave dos operadores
      - age1xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
      # Chave do CI/CD
      - age1yyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyy
      # Chave de backup (admin)
      - age1zzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzz
'''

    file_path = base_path / ".sops.yaml"
    file_path.write_text(content)
    print(f"  Created: .sops.yaml")


def create_example_files(base_path: Path, name: str) -> None:
    """Cria arquivos de exemplo."""

    # Exemplo de site
    site_content = '''# inventory/sites/brsp01.yaml
# Exemplo de definicao de site
---
site:
  id: "BRSP01"
  name: "Sao Paulo Datacenter 01"

  location:
    country: "BR"
    city: "Sao Paulo"
    datacenter: "Equinix SP4"

  pe_devices:
    - hostname: "PE01-BRSP01"
      vendor: "huawei_vrp"
      model: "NE40E-X8"
      loopback: "10.255.0.1"
'''

    (base_path / "inventory" / "sites" / "brsp01.yaml.example").write_text(site_content)
    print(f"  Created: inventory/sites/brsp01.yaml.example")

    # Exemplo de device
    device_content = '''# inventory/devices/pe01-brsp01.yaml
# Exemplo de definicao de device
---
device:
  hostname: "PE01-BRSP01"
  vendor: "huawei_vrp"
  model: "NE40E-X8"
  site: "BRSP01"

  loopbacks:
    - name: "LoopBack0"
      ip: "10.255.0.1/32"
      description: "Router-ID / BGP"

  interfaces:
    - name: "100GE1/0/1"
      description: "CORE:P01-BRSP01:CKT-001:100G"
      type: "core"
      peer: "P01-BRSP01"
      ip: "10.0.0.0/31"
      isis: true
      mpls: true

  routing:
    isis:
      instance: "CORE"
      net: "49.0001.0102.5500.0001.00"

    bgp:
      asn: 64500
      router_id: "10.255.0.1"
'''

    (base_path / "inventory" / "devices" / "pe01-brsp01.yaml.example").write_text(device_content)
    print(f"  Created: inventory/devices/pe01-brsp01.yaml.example")

    # Exemplo de secrets
    secrets_content = '''# inventory/group_vars/secrets.enc.yml
# Este arquivo deve ser criptografado com SOPS antes de commitar
# Use: sops -e secrets.yml > secrets.enc.yml
---
network_credentials:
    tacacs_key: "CHANGEME"
    snmp_community_rw: "CHANGEME"

    bgp_md5_keys:
        upstream: "CHANGEME"

access_credentials:
    ssh_password: "CHANGEME"
'''

    (base_path / "inventory" / "group_vars" / "secrets.yml.example").write_text(secrets_content)
    print(f"  Created: inventory/group_vars/secrets.yml.example")


def init_git_repo(base_path: Path, noc_n3_repo: str) -> None:
    """Inicializa repositorio Git e adiciona submodule."""

    print("\nInitializing Git repository...")

    # Init
    subprocess.run(["git", "init"], cwd=base_path, check=True)
    print("  Git initialized")

    # Add submodule
    print(f"  Adding NOC_N3 submodule from: {noc_n3_repo}")
    try:
        subprocess.run(
            ["git", "submodule", "add", noc_n3_repo, "noc_n3"],
            cwd=base_path,
            check=True
        )
        print("  Submodule added successfully")
    except subprocess.CalledProcessError as e:
        print(f"  Warning: Could not add submodule: {e}")
        print("  You can add it manually later with:")
        print(f"    git submodule add {noc_n3_repo} noc_n3")


def main():
    parser = argparse.ArgumentParser(
        description='Initialize a new client repository'
    )
    parser.add_argument(
        '--name', '-n',
        required=True,
        help='Client name (e.g., "ISP-ACME")'
    )
    parser.add_argument(
        '--vendors', '-v',
        required=True,
        help='Comma-separated list of vendors (huawei_vrp,juniper_junos,cisco_iosxr,nokia_sr)'
    )
    parser.add_argument(
        '--output', '-o',
        required=True,
        help='Output directory for the client repository'
    )
    parser.add_argument(
        '--noc-n3-repo',
        default='https://github.com/your-org/NOC_N3.git',
        help='URL of the NOC_N3 repository'
    )
    parser.add_argument(
        '--no-git',
        action='store_true',
        help='Skip Git initialization'
    )

    args = parser.parse_args()

    # Parse vendors
    vendors = [v.strip() for v in args.vendors.split(',')]
    valid_vendors = ['huawei_vrp', 'juniper_junos', 'cisco_iosxr', 'nokia_sr']
    for v in vendors:
        if v not in valid_vendors:
            print(f"Warning: Unknown vendor '{v}'. Valid vendors: {valid_vendors}")

    # Create output directory
    output_path = Path(args.output).resolve()

    print(f"\n{'='*60}")
    print(f"Initializing client repository: {args.name}")
    print(f"Output: {output_path}")
    print(f"Vendors: {', '.join(vendors)}")
    print(f"{'='*60}\n")

    # Create directory structure
    print("Creating directory structure...")
    output_path.mkdir(parents=True, exist_ok=True)
    create_directory_structure(output_path, vendors)

    # Create files
    print("\nCreating configuration files...")
    create_client_config(output_path, args.name, vendors)
    create_naming_overrides(output_path, args.name)
    create_gitignore(output_path)
    create_readme(output_path, args.name)
    create_sops_config(output_path)
    create_example_files(output_path, args.name)

    # Initialize Git
    if not args.no_git:
        init_git_repo(output_path, args.noc_n3_repo)

    print(f"\n{'='*60}")
    print("Client repository created successfully!")
    print(f"{'='*60}")
    print(f"\nNext steps:")
    print(f"  1. cd {output_path}")
    print(f"  2. Edit config/client.yaml with real ASN and contact info")
    print(f"  3. Edit .sops.yaml with real Age keys")
    print(f"  4. Create inventory files in inventory/")
    print(f"  5. Run: git add . && git commit -m 'Initial commit'")
    print()


if __name__ == "__main__":
    main()
