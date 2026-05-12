#!/usr/bin/env python3
"""
Pipefy MCP — Rotina de testes de integração
Autor: T2C Group

Uso:
    # Testes básicos (só precisa do token):
    PIPEFY_TOKEN=seu_token python3 test_server.py

    # Testes completos (com pipe e tabela reais):
    PIPEFY_TOKEN=seu_token \
    PIPEFY_TEST_PIPE_ID=304089588 \
    PIPEFY_TEST_TABLE_ID=o_t8MKDs \
    PIPEFY_TEST_ORG_ID=123456 \
    python3 test_server.py

Fases de teste:
    1. Autenticação       → pipefy_me, pipefy_graphql
    2. Pipe               → get_pipe, get_pipe_phases, all_cards, create/get/update/move/comment/search/delete card
    3. Tabela             → list/create/get/search/update/multi-search/delete record
    4. Organização        → get_organization
    Cada fase é ignorada automaticamente se o ID correspondente não for informado.
    Resources criados nos testes são deletados no final (cleanup automático).
"""

import json
import os
import sys
import time

# Forçar UTF-8 no stdout/stderr (necessário no Windows)
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

# ── Verificar token antes de importar server ───────────────────────────────────
TOKEN = os.environ.get("PIPEFY_TOKEN", "")
if not TOKEN:
    print("\n✗ PIPEFY_TOKEN não definido. Defina a variável de ambiente e tente novamente.")
    print("  Exemplo: PIPEFY_TOKEN=seu_token python3 test_server.py\n")
    sys.exit(1)

import server  # noqa: E402  (importa após garantir que TOKEN está definido)

# ── Configuração dos IDs de teste ──────────────────────────────────────────────
PIPE_ID  = os.environ.get("PIPEFY_TEST_PIPE_ID", "")
TABLE_ID = os.environ.get("PIPEFY_TEST_TABLE_ID", "")
ORG_ID   = os.environ.get("PIPEFY_TEST_ORG_ID", "")

# ── Utilitários de output ──────────────────────────────────────────────────────
GREEN  = "\033[92m"
RED    = "\033[91m"
YELLOW = "\033[93m"
CYAN   = "\033[96m"
RESET  = "\033[0m"
BOLD   = "\033[1m"

results = []   # (nome, passed, detalhes)


def ok(name: str, detail: str = ""):
    results.append((name, True, detail))
    suffix = f"  {YELLOW}{detail}{RESET}" if detail else ""
    print(f"  {GREEN}✔{RESET} {name}{suffix}")


def fail(name: str, detail: str = ""):
    results.append((name, False, detail))
    print(f"  {RED}✘{RESET} {name}  {RED}{detail}{RESET}")


def section(title: str):
    print(f"\n{BOLD}{CYAN}{'─'*50}{RESET}")
    print(f"{BOLD}{CYAN}  {title}{RESET}")
    print(f"{BOLD}{CYAN}{'─'*50}{RESET}")


def skip(name: str, reason: str):
    print(f"  {YELLOW}–{RESET} {name}  {YELLOW}(ignorado: {reason}){RESET}")


def parse(raw: str) -> dict:
    try:
        return json.loads(raw)
    except Exception:
        return {}


def has_error(data: dict) -> bool:
    return bool(data.get("error") or data.get("errors") or data.get("status") == "error")


# ── FASE 1: Autenticação ───────────────────────────────────────────────────────
section("Fase 1 — Autenticação")

# pipefy_me
try:
    r = parse(server.pipefy_me())
    if r.get("id") and r.get("email"):
        ok("pipefy_me", f"{r['name']} ({r['email']})")
    else:
        fail("pipefy_me", str(r))
except Exception as e:
    fail("pipefy_me", str(e))

# pipefy_graphql
try:
    r = parse(server.pipefy_graphql("{ me { id name } }"))
    me = r.get("data", {}).get("me", {})
    if me.get("id"):
        ok("pipefy_graphql", f"me.id={me['id']}")
    else:
        fail("pipefy_graphql", str(r))
except Exception as e:
    fail("pipefy_graphql", str(e))


# ── FASE 2: Pipe e Cards ───────────────────────────────────────────────────────
section("Fase 2 — Pipe e Cards")

if not PIPE_ID:
    for name in [
        "pipefy_get_pipe", "pipefy_get_pipe_phases", "pipefy_all_cards",
        "pipefy_create_card", "pipefy_get_card", "pipefy_update_card",
        "pipefy_update_card_field", "pipefy_move_card_to_phase",
        "pipefy_create_comment", "pipefy_search_cards", "pipefy_delete_card",
    ]:
        skip(name, "PIPEFY_TEST_PIPE_ID não definido")
else:
    test_card_id   = None
    test_phase_ids = []
    test_field_id  = None

    # pipefy_get_pipe_phases (roda primeiro para garantir test_phase_ids)
    try:
        r = parse(server.pipefy_get_pipe_phases(PIPE_ID))
        phases = r.get("phases", [])
        if phases:
            test_phase_ids = [p["id"] for p in phases]
            ok("pipefy_get_pipe_phases", f"{len(phases)} fases")
        else:
            fail("pipefy_get_pipe_phases", str(r))
    except Exception as e:
        fail("pipefy_get_pipe_phases", str(e))

    # pipefy_get_pipe (aproveita para pegar um field_id real do pipe)
    try:
        r = parse(server.pipefy_get_pipe(PIPE_ID))
        if r.get("id"):
            for phase in r.get("phases", []):
                for f in phase.get("fields", []):
                    if f.get("type") in ("short_text", "long_text", "statement") and not f.get("required"):
                        test_field_id = f["id"]
                        break
                if test_field_id:
                    break
            ok("pipefy_get_pipe", f"{r['name']} — {len(r.get('phases', []))} fases, {len(r.get('labels', []))} labels")
        else:
            fail("pipefy_get_pipe", str(r))
    except Exception as e:
        fail("pipefy_get_pipe", str(e))

    # pipefy_all_cards
    try:
        r = parse(server.pipefy_all_cards(PIPE_ID, page_size=5))
        ok("pipefy_all_cards", f"{r.get('count', 0)} cards (5 por página)")
    except Exception as e:
        fail("pipefy_all_cards", str(e))

    # pipefy_create_card (usa a primeira fase disponível)
    if test_phase_ids:
        try:
            first_phase = test_phase_ids[0]
            fields = json.dumps([{"field_id": "title", "value": "[TESTE MCP] Card de Teste"}])
            r = parse(server.pipefy_create_card(PIPE_ID, first_phase, "[TESTE MCP] Card de Teste", "[]"))
            if r.get("id"):
                test_card_id = r["id"]
                ok("pipefy_create_card", f"id={test_card_id}")
            else:
                fail("pipefy_create_card", str(r))
        except Exception as e:
            fail("pipefy_create_card", str(e))
    else:
        skip("pipefy_create_card", "nenhuma fase encontrada")

    # pipefy_get_card
    if test_card_id:
        try:
            r = parse(server.pipefy_get_card(test_card_id))
            if r.get("id") == test_card_id:
                ok("pipefy_get_card", f"title='{r.get('title')}'")
            else:
                fail("pipefy_get_card", str(r))
        except Exception as e:
            fail("pipefy_get_card", str(e))
    else:
        skip("pipefy_get_card", "card de teste não criado")

    # pipefy_update_card
    if test_card_id:
        try:
            r = parse(server.pipefy_update_card(test_card_id, title="[TESTE MCP] Card Atualizado"))
            if r.get("status") == "updated" or r.get("id"):
                ok("pipefy_update_card", "título atualizado")
            else:
                fail("pipefy_update_card", str(r))
        except Exception as e:
            fail("pipefy_update_card", str(e))
    else:
        skip("pipefy_update_card", "card de teste não criado")

    # pipefy_update_card_field — usa o primeiro campo de texto não-obrigatório do pipe
    if test_card_id and test_field_id:
        try:
            r = parse(server.pipefy_update_card_field(test_card_id, test_field_id, "[TESTE MCP]"))
            if r.get("status") == "updated":
                ok("pipefy_update_card_field", f"campo '{test_field_id}' atualizado")
            else:
                fail("pipefy_update_card_field", str(r))
        except Exception as e:
            fail("pipefy_update_card_field", str(e))
    elif test_card_id:
        skip("pipefy_update_card_field", "nenhum campo de texto livre encontrado no pipe")
    else:
        skip("pipefy_update_card_field", "card de teste não criado")

    # pipefy_move_card_to_phase (move para a segunda fase, se existir)
    if test_card_id and len(test_phase_ids) >= 2:
        try:
            second_phase = test_phase_ids[1]
            r = parse(server.pipefy_move_card_to_phase(test_card_id, second_phase))
            if r.get("status") == "moved":
                ok("pipefy_move_card_to_phase", f"movido para fase {second_phase}")
            else:
                fail("pipefy_move_card_to_phase", str(r))
        except Exception as e:
            fail("pipefy_move_card_to_phase", str(e))
    elif test_card_id:
        skip("pipefy_move_card_to_phase", "pipe tem menos de 2 fases")
    else:
        skip("pipefy_move_card_to_phase", "card de teste não criado")

    # pipefy_create_comment
    if test_card_id:
        try:
            r = parse(server.pipefy_create_comment(test_card_id, "Comentário de teste — rotina MCP ✓"))
            if r.get("id") or r.get("status") == "created":
                ok("pipefy_create_comment", f"id={r.get('id')}")
            else:
                fail("pipefy_create_comment", str(r))
        except Exception as e:
            fail("pipefy_create_comment", str(e))
    else:
        skip("pipefy_create_comment", "card de teste não criado")

    # pipefy_search_cards
    try:
        r = parse(server.pipefy_search_cards(PIPE_ID, "TESTE MCP"))
        ok("pipefy_search_cards", f"{r.get('count', 0)} card(s) encontrado(s)")
    except Exception as e:
        fail("pipefy_search_cards", str(e))

    # pipefy_delete_card (cleanup)
    if test_card_id:
        try:
            r = parse(server.pipefy_delete_card(test_card_id))
            if r.get("status") == "deleted":
                ok("pipefy_delete_card", f"id={test_card_id} removido")
            else:
                fail("pipefy_delete_card", str(r))
        except Exception as e:
            fail("pipefy_delete_card", str(e))
    else:
        skip("pipefy_delete_card", "card de teste não criado")


# ── FASE 3: Tabela ─────────────────────────────────────────────────────────────
section("Fase 3 — Tabelas")

if not TABLE_ID:
    for name in [
        "pipefy_list_table_records", "pipefy_create_table_record",
        "pipefy_get_table_record", "pipefy_search_table_records",
        "pipefy_search_table_records_multi", "pipefy_update_record_field",
        "pipefy_delete_table_record",
    ]:
        skip(name, "PIPEFY_TEST_TABLE_ID não definido")
else:
    test_record_id = None

    # pipefy_list_table_records
    try:
        r = parse(server.pipefy_list_table_records(TABLE_ID, page_size=5))
        ok("pipefy_list_table_records", f"{r.get('count', 0)} registros (5 por página)")
    except Exception as e:
        fail("pipefy_list_table_records", str(e))

    # pipefy_create_table_record
    try:
        fields = json.dumps([{"field_id": "nome", "field_value": "[TESTE MCP]"}])
        r = parse(server.pipefy_create_table_record(TABLE_ID, fields))
        if r.get("id"):
            test_record_id = r["id"]
            ok("pipefy_create_table_record", f"id={test_record_id}")
        else:
            fail("pipefy_create_table_record", str(r))
    except Exception as e:
        fail("pipefy_create_table_record", str(e))

    # pipefy_get_table_record
    if test_record_id:
        try:
            r = parse(server.pipefy_get_table_record(test_record_id))
            if r.get("id") == test_record_id:
                ok("pipefy_get_table_record", f"title='{r.get('title')}'")
            else:
                fail("pipefy_get_table_record", str(r))
        except Exception as e:
            fail("pipefy_get_table_record", str(e))
    else:
        skip("pipefy_get_table_record", "registro de teste não criado")

    # pipefy_search_table_records (por nome)
    try:
        r = parse(server.pipefy_search_table_records(TABLE_ID, "[TESTE MCP]"))
        ok("pipefy_search_table_records", f"{r.get('count', 0)} registro(s) encontrado(s)")
    except Exception as e:
        fail("pipefy_search_table_records", str(e))

    # pipefy_search_table_records_multi
    try:
        filters = json.dumps([{"field_id": "nome", "value": "[TESTE MCP]"}])
        r = parse(server.pipefy_search_table_records_multi(TABLE_ID, filters))
        ok("pipefy_search_table_records_multi", f"{r.get('count', 0)} registro(s) com filtro múltiplo")
    except Exception as e:
        fail("pipefy_search_table_records_multi", str(e))

    # pipefy_update_record_field
    if test_record_id:
        try:
            r = parse(server.pipefy_update_record_field(test_record_id, "nome", "[TESTE MCP] Atualizado"))
            if r.get("status") == "updated":
                ok("pipefy_update_record_field", "campo 'nome' atualizado")
            else:
                fail("pipefy_update_record_field", str(r))
        except Exception as e:
            fail("pipefy_update_record_field", str(e))
    else:
        skip("pipefy_update_record_field", "registro de teste não criado")

    # pipefy_delete_table_record (cleanup)
    if test_record_id:
        try:
            r = parse(server.pipefy_delete_table_record(test_record_id))
            if r.get("status") == "deleted":
                ok("pipefy_delete_table_record", f"id={test_record_id} removido")
            else:
                fail("pipefy_delete_table_record", str(r))
        except Exception as e:
            fail("pipefy_delete_table_record", str(e))
    else:
        skip("pipefy_delete_table_record", "registro de teste não criado")


# ── FASE 4: Organização ────────────────────────────────────────────────────────
section("Fase 4 — Organização")

if not ORG_ID:
    skip("pipefy_get_organization", "PIPEFY_TEST_ORG_ID não definido")
else:
    try:
        r = parse(server.pipefy_get_organization(ORG_ID))
        if r.get("id"):
            ok("pipefy_get_organization",
               f"{r['name']} — {len(r.get('pipes', []))} pipe(s), {len(r.get('tables', []))} tabela(s)")
        else:
            fail("pipefy_get_organization", str(r))
    except Exception as e:
        fail("pipefy_get_organization", str(e))


# ── RESUMO FINAL ───────────────────────────────────────────────────────────────
section("Resumo")

passed  = [n for n, p, _ in results if p]
failed  = [n for n, p, _ in results if not p]
skipped = sum(1 for name in [
    "pipefy_get_pipe", "pipefy_get_pipe_phases", "pipefy_all_cards",
    "pipefy_create_card", "pipefy_get_card", "pipefy_update_card",
    "pipefy_update_card_field", "pipefy_move_card_to_phase",
    "pipefy_create_comment", "pipefy_search_cards", "pipefy_delete_card",
    "pipefy_list_table_records", "pipefy_create_table_record",
    "pipefy_get_table_record", "pipefy_search_table_records",
    "pipefy_search_table_records_multi", "pipefy_update_record_field",
    "pipefy_delete_table_record", "pipefy_get_organization",
] if name not in [n for n, _, _ in results])

print(f"\n  {GREEN}✔ Passaram : {len(passed)}{RESET}")
if skipped:
    print(f"  {YELLOW}– Ignorados: {skipped}  (defina PIPEFY_TEST_PIPE_ID / TABLE_ID / ORG_ID para testar){RESET}")
if failed:
    print(f"  {RED}✘ Falharam : {len(failed)}{RESET}")
    for name in failed:
        detail = next(d for n, p, d in results if n == name and not p)
        print(f"      {RED}• {name}: {detail}{RESET}")

print()
if not failed:
    print(f"  {GREEN}{BOLD}Todos os testes passaram!{RESET}\n")
    sys.exit(0)
else:
    print(f"  {RED}{BOLD}{len(failed)} teste(s) falharam. Verifique os erros acima.{RESET}\n")
    sys.exit(1)
