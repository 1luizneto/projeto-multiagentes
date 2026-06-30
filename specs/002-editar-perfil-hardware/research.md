# Research: Edição de Perfil de Hardware

## Decisão 1 — View para endpoint de detalhe (PUT/PATCH)

**Decision**: `generics.RetrieveUpdateAPIView`

**Rationale**: O projeto já usa `generics.ListCreateAPIView` para list/create. Seguir o mesmo padrão de generic views do DRF mantém consistência e evita boilerplate. `RetrieveUpdateAPIView` entrega GET (detalhe), PUT e PATCH sem código extra.

**Alternatives considered**:
- `ViewSet` com router: mais poderoso, mas overkill para um único recurso sem ações customizadas extras nesta US.
- View customizada (`APIView`): mais verbosa sem ganho real.

---

## Decisão 2 — Validação de unicidade de nome no serializer (update)

**Decision**: Usar `self.instance` no `validate_name` para excluir o próprio perfil da consulta de unicidade.

**Rationale**: O DRF passa `self.instance` ao serializer durante updates. A verificação `HardwareProfile.objects.filter(name=value).exclude(pk=self.instance.pk)` garante que renomear para o mesmo nome (sem mudança real) não falha, enquanto ainda bloqueia colisão com outros perfis.

**Alternatives considered**:
- Validator de nível de `Meta` com `UniqueValidator(queryset=..., message=...)`: suporta `exclude` via `instance`, mas requer mais configuração e o projeto já tem o `validate_name` custom — manter o padrão existente é mais simples.

---

## Decisão 3 — Conversão ram_value/ram_unit → ram_mb no update

**Decision**: Implementar método `update()` no serializer com a mesma lógica do `create()`: `ram_mb = ram_value * 1024 if ram_unit == "GB" else ram_value`.

**Rationale**: O campo `ram_mb` é armazenado em MB no model, mas a API expõe `ram_value` + `ram_unit` para o usuário. O serializer já faz essa conversão no `create`; o `update` precisa replicar. Sem isso o DRF tentaria salvar `ram_value`/`ram_unit` diretamente no model (que não os possui) e lançaria erro.

**Alternatives considered**:
- Alterar o model para armazenar `ram_value` e `ram_unit` separadamente: muda schema desnecessariamente e quebra US-01.
- Fazer a conversão na view: viola separação de responsabilidades; o serializer já é dono dessa lógica.

---

## Decisão 4 — Validação de hardware do host no update

**Decision**: Reutilizar `get_host_hardware()` do `services.py` diretamente na view (`perform_update`), com o mesmo padrão de `perform_create`.

**Rationale**: A lógica é idêntica — chamar `get_host_hardware()`, comparar com os campos validados, levantar `ValidationError` com os valores disponíveis se exceder. Extrair para um helper comum seria possível, mas com apenas dois call sites a duplicação controlada é mais simples (YAGNI).

**Alternatives considered**:
- Helper `_validate_against_host(serializer)` compartilhado entre `perform_create` e `perform_update`: válido para 3+ call sites; com 2, o custo da abstração supera o benefício.

---

## Decisão 5 — PATCH parcial (atualização de campos individuais)

**Decision**: Usar o suporte nativo de PATCH do DRF com `partial=True` — já habilitado por `RetrieveUpdateAPIView`.

**Rationale**: DRF marca automaticamente todos os campos como não-obrigatórios quando `partial=True`. Não é necessário nenhum código extra no serializer.

**Note**: No PATCH, se `ram_value` é enviado sem `ram_unit` (ou vice-versa), a validação deve rejeitar — os dois campos são interdependentes para a conversão. Isso será coberto por um teste explícito.
