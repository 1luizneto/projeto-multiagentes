# Research: Validação de Perfil contra Hardware Real

**Feature**: US-04 — Validar Perfil de Hardware contra Hardware Real
**Date**: 2026-06-26
**Status**: Complete

---

## Decision 1: Biblioteca para detecção de hardware

**Decision**: `psutil` (Python)

**Rationale**: Biblioteca padrão de facto para leitura de recursos do sistema em Python. Retorna `cpu_count()` para vCPUs lógicas e `virtual_memory().total` para RAM total em bytes. Cross-platform (Linux/macOS/Windows), amplamente testada, e fácil de mockar em testes com `unittest.mock.patch`.

**Alternatives considered**:
- `os` + `platform` modules: não expõem RAM de forma portátil
- Leitura direta de `/proc/cpuinfo` e `/proc/meminfo`: Linux-only, mais frágil, sem benefício para este projeto

**New dependency**: `psutil` — adicionar em `Backend/requirements.txt`

---

## Decision 2: Onde fica a lógica de validação

**Decision**: Dentro do app `hardware_profiles` existente, em novo arquivo `services.py`

**Rationale**: US-04 é parte do EP-01 (Gerenciamento de Perfis de Hardware). A constituição estabelece o padrão "um app por épico" — criar um novo app para US-04 violaria Princípio VI (Simplicidade). A lógica de detecção e validação pertence naturalmente ao mesmo domínio dos perfis de hardware.

**Alternatives considered**:
- Novo app `host_info`: overhead desnecessário, cria dependência circular (host_info precisaria de hardware_profiles ou vice-versa)
- Lógica inline na view: dificulta testes unitários e viola separação de responsabilidades

**Structure**:
```
Backend/hardware_profiles/
├── services.py    ← detecção de hardware + constantes + lógica de validação (NEW)
├── views.py       ← add HostInfoView; modify perform_create (MODIFIED)
├── serializers.py ← add HostHardwareSerializer (MODIFIED)
└── urls.py        ← add host-info/ route (MODIFIED)
```

---

## Decision 3: Localização das constantes de reserva

**Decision**: Constantes nomeadas no topo de `hardware_profiles/services.py`

**Rationale**: Centraliza as constantes junto à lógica que as usa. Qualquer membro da equipe que leia `services.py` encontra imediatamente os valores e pode alterá-los. Alternativa seria `settings.py` (mais visível globalmente), mas valores de domínio de negócio não pertencem à configuração de framework.

```python
OS_RESERVE_PERCENT = 0.10   # 10% da RAM total
OS_RESERVE_MIN_MB = 512     # mínimo de 512 MB reservados
```

**Alternatives considered**:
- `settings.py`: mistura configuração de framework com regra de negócio
- `constants.py` separado: fragmentação desnecessária para apenas 2 constantes

---

## Decision 4: URL do endpoint de consulta de hardware

**Decision**: `GET /api/v1/hardware-profiles/host-info/`

**Rationale**: O endpoint está semanticamente ligado ao domínio de hardware profiles (é a base de validação deles). Manter sob o mesmo prefixo `/api/v1/hardware-profiles/` evita criar um novo prefixo de rota em `config/urls.py`.

**Alternatives considered**:
- `GET /api/v1/host-info/`: requer novo `include()` em `config/urls.py` e novo prefixo sem benefício real
- `GET /api/v1/hardware-profiles/hardware/`: redundante no nome

---

## Decision 5: Estratégia de testes para detecção de hardware

**Decision**: Mockar `psutil.cpu_count()` e `psutil.virtual_memory()` nos testes

**Rationale**: Testes não podem depender do hardware real da máquina de CI — o número de vCPUs e RAM varia por ambiente. Mockar psutil garante testes determinísticos e isolados. A função `get_host_hardware()` em `services.py` serve como ponto único de mock.

**Pattern**:
```python
@patch("hardware_profiles.services.psutil.cpu_count", return_value=4)
@patch("hardware_profiles.services.psutil.virtual_memory")
def test_...(mock_vm, mock_cpu):
    mock_vm.return_value.total = 8 * 1024 * 1024 * 1024  # 8 GB em bytes
```

---

## Decision 6: Serializer para HostHardware

**Decision**: `HostHardwareSerializer` read-only em `serializers.py`

**Rationale**: Segue o padrão já estabelecido no projeto. Campos de saída:
- `vcpus`: int
- `ram_total_mb`: int (RAM total em MB)
- `ram_reserve_mb`: int (margem calculada)
- `ram_usable_mb`: int (ram_total_mb - ram_reserve_mb)

Sem campos de entrada — endpoint é GET apenas.

---

## Decision 7: Comportamento na falha de detecção

**Decision**: HTTP 503 com mensagem clara; nenhum perfil é criado

**Rationale**: Decisão do usuário na fase de clarificação (fail-closed). Implementado capturando exceções do psutil em `services.py` e propagando como `ServiceUnavailable` do DRF, que o Django converte automaticamente em HTTP 503.
