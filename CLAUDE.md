# CLAUDE.md - NOC N3 Network Operations Guide

## Project Overview

**NOC_N3** e uma "Template Factory" para gerenciamento de configuracoes de rede multi-cliente.
Este repositorio serve como base para gerar configuracoes padronizadas de equipamentos de rede
para clientes ISP/Carrier, suportando multiplos vendors e tecnologias.

### Vendors Suportados
- **Huawei VRP** (NE series, ATN series)
- **Juniper Junos** (MX series)
- **Cisco IOS-XR** (ASR, NCS series)
- **Nokia SR OS** (7750 SR series)

### Tecnologias Suportadas
- L3VPN (MPLS VPN, VRF)
- L2VPN (VPLS, VPWS, VSI)
- SRv6 (Segment Routing IPv6)
- SR-MPLS (Segment Routing MPLS)
- Traffic Engineering (RSVP-TE, SR-TE)

### Arquitetura
```
NOC_N3 (Template Factory)
    |
    +-- git submodule --> cliente-alpha/
    +-- git submodule --> cliente-beta/
    +-- git submodule --> cliente-gamma/
```

Cada cliente tem seu proprio repositorio que importa NOC_N3 como submodule,
permitindo heranca de templates com override customizado.

---

## Quick Reference

### Comandos de Validacao
```bash
# Validar YAML
yamllint .

# Validar templates Jinja2
j2lint templates/ --extension j2

# Validar sintaxe Ansible
ansible-playbook playbooks/deploy.yml --syntax-check

# Validar schemas
python -m core.validator --schema schemas/ --data defaults/

# Executar validacao completa
./scripts/validate-all.sh

# Validar cliente especifico (no repo do cliente)
./scripts/validate-all.sh --client cliente-alpha
```

### Comandos de Geracao
```bash
# Gerar config de um device
python scripts/render.py \
  --device inventory/devices/pe01-brsp01.yaml \
  --output generated/pe01-brsp01/

# Gerar todas configs do cliente
python scripts/render.py --all --output generated/

# Preview sem salvar
python scripts/render.py --device pe01.yaml --dry-run
```

### Comandos Git
```bash
# Atualizar submodule NOC_N3 para nova versao
cd noc_n3
git fetch origin
git checkout v2.1.0
cd ..
git add noc_n3
git commit -m "chore: Update NOC_N3 to v2.1.0"

# Ver historico de arquivo
git log --oneline defaults/vendors/huawei_vrp.yaml
```

---

## Workflow de Deploy

### Fluxo Padrao (Feature Branch)

```
1. Criar branch feature
   git checkout -b feature/GMUD-1234-nova-vpn

2. Fazer alteracoes
   vim inventory/services/vpn-cliente-x.yaml

3. Validar localmente
   ./scripts/validate-all.sh

4. Commit com referencia GMUD
   git commit -m "feat(vpn): GMUD-1234 - Add VPN Cliente X"

5. Push e criar PR
   git push -u origin feature/GMUD-1234-nova-vpn
   gh pr create --base staging/cliente-alpha

6. CI valida automaticamente
   - YAML lint
   - Jinja2 validation
   - Batfish routing analysis
   - Security scan

7. Aprovacao e merge para staging
   - Deploy automatico em lab

8. Apos validacao em staging
   - PR para main
   - Deploy producao requer aprovacao manual
```

### Convencao de Commits
```
feat(scope): GMUD-XXXX - descricao    # Nova funcionalidade
fix(scope): INC-XXXX - descricao      # Correcao de bug
chore(scope): descricao                # Manutencao
docs(scope): descricao                 # Documentacao
refactor(scope): descricao             # Refatoracao
```

---

## Estrutura de Arquivos

### Repositorio Principal (NOC_N3)
```
NOC_N3/
├── core/                    # Motor Python
│   ├── loader.py           # Merge hierarquico YAML
│   ├── renderer.py         # Engine Jinja2
│   ├── naming.py           # Naming conventions
│   └── models/             # Pydantic models
│
├── defaults/               # Valores padrao
│   ├── _global.yaml       # Defaults universais
│   ├── vendors/           # Por vendor
│   ├── technologies/      # Por tecnologia
│   └── naming/            # Naming conventions
│
├── templates/              # Jinja2 templates
│   ├── _macros/           # Macros compartilhadas
│   ├── huawei_vrp/
│   ├── juniper_junos/
│   ├── cisco_iosxr/
│   └── nokia_sr/
│
├── schemas/                # JSON Schema
├── playbooks/              # Ansible base
└── scripts/                # Utilitarios
```

### Repositorio do Cliente
```
cliente-{nome}/
├── noc_n3/                 # SUBMODULE
├── config/
│   ├── client.yaml        # Dados do cliente
│   └── naming_overrides.yaml
├── defaults_override/      # Override de defaults
├── templates_override/     # Override de templates
├── inventory/
│   ├── sites/             # Definicao de sites
│   ├── devices/           # Definicao de devices
│   ├── services/          # VPNs e servicos
│   └── group_vars/
│       └── secrets.enc.yml # SOPS encrypted
└── generated/              # Configs geradas
```

---

## Naming Conventions

### Sites
```yaml
Pattern: {COUNTRY_CODE}{CITY_CODE}{SITE_NUMBER}
Examples:
  - BRSP01    # Brasil, Sao Paulo, Site 01
  - BRRJ02    # Brasil, Rio de Janeiro, Site 02
  - ARBA01    # Argentina, Buenos Aires, Site 01
```

### Hostnames (Devices)
```yaml
Pattern: {ROLE}{NUMBER}-{SITE_CODE}
Examples:
  - PE01-BRSP01     # Provider Edge 01, Sao Paulo
  - P02-BRRJ01      # Provider Core 02, Rio
  - RR01-BRSP01     # Route Reflector 01
  - AGG03-BRCTB01   # Aggregation 03, Curitiba

Roles:
  PE   - Provider Edge
  P    - Provider Core
  RR   - Route Reflector
  AGG  - Aggregation
  CE   - Customer Edge
  CPE  - Customer Premises Equipment
```

### Interfaces por Vendor
| Vendor | 100GE Physical | Bundle | Subinterface |
|--------|----------------|--------|--------------|
| Huawei | 100GE1/0/1 | Eth-Trunk1 | 100GE1/0/1.100 |
| Juniper | et-0/0/0 | ae0 | et-0/0/0.100 |
| Cisco | HundredGigE0/0/0/1 | Bundle-Ether1 | HundredGigE0/0/0/1.100 |
| Nokia | 1/1/1 | lag-1 | 1/1/1:100 |

### VLANs
```yaml
Ranges:
  1-99       # Management
  100-499    # Infrastructure
  500-999    # Peering/IX
  1000-3999  # Customers
  4000-4094  # Reserved
```

### VPNs/VRFs
```yaml
L3VPN:
  Name: VRF_{CUSTOMER}_{TYPE}
  RD:   {ASN}:{CUSTOMER_ID}
  RT:   {ASN}:{VPN_ID}
  Examples:
    - VRF_EMPRESA-XYZ_CORP
    - RD: 64500:1001
    - RT: 64500:1001

L2VPN:
  VPLS: VPLS_{CUSTOMER}_{SERVICE_ID}
  VPWS: VPWS_{CUSTOMER}_{CIRCUIT_ID}
  VSI:  VSI_{CUSTOMER}_{SERVICE_ID}
```

### Tunnels
```yaml
RSVP-TE: TE_{SOURCE}_{DESTINATION}_{PATH}
SR-Policy: SRP_{COLOR}_{ENDPOINT}_{INTENT}
SRv6: SRV6_{COLOR}_{TAIL_END}
Examples:
  - TE_PE01-BRSP01_PE02-BRRJ01_PRIMARY
  - SRP_100_PE02-BRRJ01_LOWLAT
```

---

## Procedimentos de Emergencia

### BGP Session Down

```bash
# 1. Verificar status atual
ansible -i inventory/hosts.yml pe01-brsp01 -m ios_command \
  -a "commands='show ip bgp summary'"

# 2. Verificar logs
ansible -i inventory/hosts.yml pe01-brsp01 -m ios_command \
  -a "commands='show logging last 100'"

# 3. Se necessario, rollback
gh workflow run rollback.yml \
  -f client=cliente-alpha \
  -f backup_run_number=XXX \
  -f incident_ticket=INC-123

# 4. Validar recuperacao
python scripts/validate_bgp.py --client cliente-alpha
```

### MPLS LSP Down

```bash
# 1. Verificar LSPs
ansible -m ios_command -a "commands='display mpls lsp'"

# 2. Verificar ISIS/OSPF adjacencies
ansible -m ios_command -a "commands='display isis peer'"

# 3. Trace LSP path
ansible -m ios_command -a "commands='tracert lsp'"
```

### Rollback Manual

```bash
# 1. Listar backups disponiveis
ls -la backups/

# 2. Verificar conteudo do backup
cat backups/2024-01-15T10:30:00/pe01-brsp01.cfg

# 3. Executar rollback
ansible-playbook playbooks/rollback.yml \
  -i inventory/hosts.yml \
  -e "backup_dir=backups/2024-01-15T10:30:00/" \
  -l pe01-brsp01

# 4. Validar
python scripts/validate_all.py --post-rollback
```

### Contatos de Emergencia
```
NOC L1/L2:    noc@empresa.com         | +55 11 1234-5678
NOC L3:       noc-l3@empresa.com      | Slack #noc-l3-alerts
Security:     security@empresa.com
Escalation:   oncall@empresa.com
```

---

## Regras de Seguranca

### NUNCA FAZER
- Expor secrets em logs, outputs ou commits
- Commitar arquivos `.enc.yml` descriptografados
- Executar comandos em producao sem GMUD/CHG aprovada
- Modificar playbooks de rollback sem revisao tripla
- Usar credenciais de producao em ambiente staging
- Rodar comandos com `--force` sem validacao previa
- Ignorar pre-commit hooks
- Push direto para main ou staging branches

### SEMPRE FAZER
- Verificar se arquivos sensiveis estao criptografados antes de commit
- Incluir validacao pos-mudanca em todos os playbooks
- Documentar razao de mudancas no commit message
- Referenciar GMUD/CHG/INC em commits de producao
- Validar com `--check --diff` antes de aplicar
- Fazer backup antes de qualquer mudanca
- Revisar diff de configs antes de deploy
- Testar em staging antes de producao

---

## Scripts de Validacao

| Script | Proposito | Quando Usar |
|--------|-----------|-------------|
| `validate-all.sh` | Validacao completa | Antes de PR |
| `validate_templates.py` | Valida syntax Jinja2 | Apos editar templates |
| `validate_bgp.py` | Verifica sessoes BGP | Pos-deploy |
| `validate_mpls.py` | Verifica LSPs MPLS | Pos-deploy |
| `validate_reachability.py` | Testes de ping | Pos-deploy |
| `security_audit.py` | Auditoria seguranca | Semanal |
| `batfish_validate.py` | Analise de routing | Pre-deploy |

### Uso dos Scripts
```bash
# Validacao completa
./scripts/validate-all.sh

# Apenas templates
python scripts/validate_templates.py --templates templates/

# BGP pos-deploy
python scripts/validate_bgp.py \
  --inventory inventory/hosts.yml \
  --expected config/expected-bgp-sessions.yml

# Security audit
python scripts/security_audit.py \
  --check-bogons \
  --check-prefix-lists \
  --check-max-prefix \
  --check-md5-auth
```

---

## Templates e Exemplos

### Definicao de Site
```yaml
# inventory/sites/brsp01.yaml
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
```

### Definicao de Device
```yaml
# inventory/devices/pe01-brsp01.yaml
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
```

### Definicao de L3VPN
```yaml
# inventory/services/vpn-empresa-xyz.yaml
l3vpn:
  name: "VRF_EMPRESA-XYZ_CORP"
  customer_id: 1001
  rd: "64500:1001"
  rt_import:
    - "64500:1001"
  rt_export:
    - "64500:1001"

  srv6:
    enabled: true
    locator: "CORP_LOC"

  sites:
    - site_id: "BRSP01"
      pe_device: "PE01-BRSP01"
      interface: "10GE1/0/10.100"
      ip: "172.16.100.1/30"
      ce_bgp:
        neighbor: "172.16.100.2"
        remote_as: 65100
```

### Override de Naming (Cliente)
```yaml
# config/naming_overrides.yaml
naming_overrides:
  sites:
    pattern: "ACME-{region}-{number}"
    examples:
      - "ACME-SUL-001"

  hostnames:
    pattern: "ACME-{role}{number}-{site}"
    examples:
      - "ACME-PE01-SUL001"

  vpn:
    l3vpn:
      vrf_pattern: "L3-{customer}-{region}"
```

---

## Integracao com Ferramentas

### Batfish (Validacao Pre-Deploy)
```bash
# Iniciar container Batfish
docker run -d -p 9997:9997 -p 9996:9996 batfish/allinone

# Validar configs
python scripts/batfish_validate.py \
  --snapshot generated/ \
  --checks routing,acl,reachability
```

### pyATS (Parsing Multi-Vendor)
```python
# Usar pyATS para validar configs
from genie.testbed import load

testbed = load('tests/testbed.yaml')
device = testbed.devices['pe01-brsp01']
device.connect()
output = device.parse('show ip bgp summary')
```

### SOPS (Encryption)
```bash
# Criptografar secrets
sops -e secrets.yml > secrets.enc.yml

# Descriptografar (automatico no CI)
sops -d secrets.enc.yml > secrets.yml

# Editar in-place
sops secrets.enc.yml
```

---

## CI/CD Workflows

### validate-pr.yml
Executado em todo PR:
1. YAML lint
2. Jinja2 syntax
3. Ansible syntax
4. Batfish analysis
5. Security scan
6. SOPS encryption check

### deploy-staging.yml
Executado ao merge em staging/*:
1. Decrypt secrets
2. Dry-run (--check --diff)
3. Apply em lab
4. Testes de conectividade

### deploy-production.yml
Executado manualmente:
1. Validar GMUD
2. Backup atual
3. Aprovacao manual
4. Deploy
5. Validacao pos-deploy
6. Rollback automatico se falhar

### Trigger Manual
```bash
# Deploy producao
gh workflow run deploy-production.yml \
  -f client=cliente-alpha \
  -f change_ticket=GMUD-1234

# Rollback
gh workflow run rollback.yml \
  -f client=cliente-alpha \
  -f backup_run_number=123 \
  -f incident_ticket=INC-456
```

---

## Hierarquia de Override

A configuracao final e resultado do merge de multiplas camadas:

```
1. defaults/_global.yaml              # Base universal
2. defaults/vendors/{vendor}.yaml     # Especifico do vendor
3. defaults/technologies/{tech}.yaml  # Especifico da tecnologia
4. cliente/defaults_override/         # Override do cliente
5. cliente/inventory/sites/           # Dados do site
6. cliente/inventory/devices/         # Dados do device
7. cliente/inventory/services/        # Dados do servico
```

Valores em camadas superiores sobrescrevem inferiores.

---

## Troubleshooting

### Template nao renderiza
```bash
# Verificar syntax
j2lint templates/huawei_vrp/vpn/l3vpn.j2

# Testar com dados mock
python -c "
from jinja2 import Environment, FileSystemLoader
env = Environment(loader=FileSystemLoader('templates'))
template = env.get_template('huawei_vrp/vpn/l3vpn.j2')
print(template.render(vpn={'name': 'TEST'}, customer={'id': 1}))
"
```

### Secrets nao descriptografam
```bash
# Verificar chave Age
echo $SOPS_AGE_KEY | head -c 50

# Testar descriptografia manual
sops -d --verbose secrets.enc.yml

# Verificar .sops.yaml
cat .sops.yaml
```

### CI falha em Batfish
```bash
# Rodar Batfish local
docker run -d -p 9997:9997 batfish/allinone

# Debugar
python scripts/batfish_validate.py --debug --snapshot generated/
```

---

## Versionamento

### NOC_N3 (Template Factory)
- Semantic versioning: MAJOR.MINOR.PATCH
- MAJOR: Breaking changes em YAML ou API
- MINOR: Novos templates, vendors, tecnologias
- PATCH: Bug fixes, melhorias

### Atualizando Submodule no Cliente
```bash
cd noc_n3
git fetch origin
git checkout v2.1.0  # Nova versao
cd ..
git add noc_n3
git commit -m "chore: Update NOC_N3 to v2.1.0"
git push
```

### Changelog
Ver `CHANGELOG.md` para historico de mudancas.

---

## Suporte

- **Documentacao**: `/docs/`
- **Issues**: GitHub Issues
- **Slack**: #noc-n3-support
- **Email**: noc-n3@empresa.com
