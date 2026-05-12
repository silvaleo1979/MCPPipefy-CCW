#!/usr/bin/env python3
"""
Pipefy MCP Server — operações de leitura e escrita via GraphQL
Autor: T2C Group
Versão: 3.0

Ferramentas expostas:
  Cards:
    - pipefy_get_card                   → busca card completo por ID
    - pipefy_all_cards                  → lista cards com filtros e paginação
    - pipefy_create_card                → cria card em um pipe
    - pipefy_update_card                → atualiza metadados do card (título, due_date, assignees, labels)
    - pipefy_update_card_field          → atualiza campo específico de um card
    - pipefy_move_card_to_phase         → move card para outra fase
    - pipefy_delete_card                → deleta um card
    - pipefy_search_cards               → busca cards por título
    - pipefy_create_comment             → adiciona comentário em um card

  Tabelas:
    - pipefy_create_table_record        → cria registro em tabela
    - pipefy_update_record_field        → atualiza campo de registro
    - pipefy_get_table_record           → busca registro por ID
    - pipefy_search_table_records       → busca registros por qualquer campo
    - pipefy_search_table_records_multi → busca por múltiplos campos simultâneos
    - pipefy_list_table_records         → lista todos os registros (com paginação)
    - pipefy_delete_table_record        → deleta um registro de tabela

  Pipes / Contexto:
    - pipefy_get_pipe                   → detalhes completos de um pipe (fases, labels, membros)
    - pipefy_get_pipe_phases            → lista fases de um pipe
    - pipefy_get_organization           → pipes e tabelas de uma organização
    - pipefy_me                         → dados do usuário autenticado

  Webhooks (desabilitado — requer endpoint público):
    # pipefy_create_webhook             → cria webhook em um pipe ou tabela
    # pipefy_delete_webhook             → remove um webhook

  Avançado:
    - pipefy_graphql                    → GraphQL livre (debug/avançado)
"""

import json
import os
import sys
import httpx
from mcp.server.fastmcp import FastMCP

# ── Configuração ──────────────────────────────────────────────────────────────

PIPEFY_TOKEN = os.environ.get("PIPEFY_TOKEN", "")
if not PIPEFY_TOKEN:
    sys.stderr.write("Erro: variável de ambiente PIPEFY_TOKEN não definida.\n")
    sys.exit(1)

API_URL = "https://api.pipefy.com/graphql"

mcp = FastMCP("pipefy_rw")

# ── Helpers ────────────────────────────────────────────────────────────────────

def _gql(query: str) -> dict:
    try:
        with httpx.Client(timeout=30) as client:
            resp = client.post(
                API_URL,
                headers={
                    "Authorization": f"Bearer {PIPEFY_TOKEN}",
                    "Content-Type": "application/json",
                },
                json={"query": query},
            )
            resp.raise_for_status()
            return resp.json()
    except httpx.HTTPError as e:
        return {"error": str(e)}


def _fmt(data: dict) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2)


def _parse_record_edges(edges: list) -> list:
    return [
        {
            "id": e["node"]["id"],
            "title": e["node"]["title"],
            "fields": {
                f["field"]["id"]: f["value"]
                for f in e["node"].get("record_fields", [])
            },
        }
        for e in edges
    ]


def _parse_card_node(node: dict) -> dict:
    return {
        "id": node.get("id"),
        "title": node.get("title"),
        "current_phase": node.get("current_phase"),
        "due_date": node.get("due_date"),
        "done": node.get("done"),
        "late": node.get("late"),
        "expired": node.get("expired"),
        "assignees": node.get("assignees", []),
        "labels": node.get("labels", []),
        "fields": {
            f["name"]: f["value"]
            for f in node.get("fields", [])
        } if node.get("fields") else {},
        "created_at": node.get("created_at"),
        "updated_at": node.get("updated_at"),
    }


# ── CARDS ──────────────────────────────────────────────────────────────────────

@mcp.tool()
def pipefy_get_card(card_id: str) -> str:
    """Busca um card completo pelo ID, incluindo campos, fase, assignees, labels e comentários.

    Args:
        card_id: ID do card (ex: "987654321")

    Returns:
        JSON com todos os dados do card.
    """
    query = f"""
    {{
        card(id: {json.dumps(card_id)}) {{
            id
            title
            done
            late
            expired
            due_date
            created_at
            updated_at
            current_phase {{ id name }}
            assignees {{ id name email }}
            labels {{ id name color }}
            fields {{ name value field {{ id label type }} }}
            comments {{ id text created_at author {{ id name }} }}
            attachments {{ url }}
        }}
    }}
    """
    result = _gql(query)
    card = result.get("data", {}).get("card")
    if card is None:
        return _fmt({"status": "error", "raw": result})
    return _fmt(card)


@mcp.tool()
def pipefy_all_cards(
    pipe_id: str,
    phase_id: str = "",
    assignee_id: str = "",
    label_id: str = "",
    done: str = "",
    page_size: int = 50,
    after: str = "",
) -> str:
    """Lista cards de um pipe com filtros opcionais e paginação.

    Args:
        pipe_id: ID do pipe
        phase_id: Filtra por fase (opcional)
        assignee_id: Filtra por responsável (opcional)
        label_id: Filtra por label (opcional)
        done: Filtra por cards finalizados: "true" ou "false" (opcional)
        page_size: Quantidade por página (padrão: 50)
        after: Cursor para próxima página (opcional)

    Returns:
        JSON com lista de cards e next_cursor para paginação.
    """
    filter_parts = []
    if phase_id:
        filter_parts.append(f"phase_id: {json.dumps(phase_id)}")
    if assignee_id:
        filter_parts.append(f"assignee_id: {json.dumps(assignee_id)}")
    if label_id:
        filter_parts.append(f"label_id: {json.dumps(label_id)}")
    if done in ("true", "false"):
        filter_parts.append(f"done: {done}")

    filter_clause = f"filter: {{ {', '.join(filter_parts)} }}" if filter_parts else ""
    after_clause = f", after: {json.dumps(after)}" if after else ""

    query = f"""
    {{
        allCards(
            pipeId: {json.dumps(pipe_id)}
            {filter_clause}
            first: {page_size}
            {after_clause}
        ) {{
            pageInfo {{ hasNextPage endCursor }}
            edges {{
                node {{
                    id
                    title
                    done
                    late
                    due_date
                    current_phase {{ id name }}
                    assignees {{ id name email }}
                    labels {{ id name color }}
                }}
            }}
        }}
    }}
    """
    result = _gql(query)
    data = result.get("data", {}).get("allCards", {})
    edges = data.get("edges", [])
    page_info = data.get("pageInfo", {})
    cards = [_parse_card_node(e["node"]) for e in edges]
    return _fmt({
        "count": len(cards),
        "next_cursor": page_info.get("endCursor") if page_info.get("hasNextPage") else None,
        "cards": cards,
    })


@mcp.tool()
def pipefy_create_card(pipe_id: str, phase_id: str, title: str, fields: str) -> str:
    """Cria um novo card em um pipe do Pipefy.

    Args:
        pipe_id: ID do pipe (ex: "304089588")
        phase_id: ID da fase onde o card será criado
        title: Título do card
        fields: JSON com lista de {"field_id": "...", "value": "..."}
                Exemplo: [{"field_id":"nome","value":"João Silva"},
                          {"field_id":"empresa","value":"Acme"}]

    Returns:
        JSON com id e title do card criado, ou mensagem de erro.
    """
    try:
        fields_list = json.loads(fields)
    except json.JSONDecodeError as e:
        return json.dumps({"error": f"JSON inválido em 'fields': {e}"})

    attrs = "\n            ".join(
        f'{{ field_id: {json.dumps(f["field_id"])}, value: {json.dumps(str(f["value"]))} }}'
        for f in fields_list
    )
    query = f"""
    mutation {{
        createCard(input: {{
            pipe_id: {json.dumps(pipe_id)}
            phase_id: {json.dumps(phase_id)}
            title: {json.dumps(title)}
            fields_attributes: [
                {attrs}
            ]
        }}) {{
            card {{ id title current_phase {{ id name }} }}
        }}
    }}
    """
    result = _gql(query)
    card = result.get("data", {}).get("createCard", {}).get("card", {})
    if card.get("id"):
        return _fmt({"status": "created", "id": card["id"], "title": card.get("title"), "phase": card.get("current_phase")})
    return _fmt({"status": "error", "raw": result})


@mcp.tool()
def pipefy_update_card(
    card_id: str,
    title: str = "",
    due_date: str = "",
    assignee_ids: str = "",
    label_ids: str = "",
) -> str:
    """Atualiza metadados de um card (título, due_date, assignees, labels).

    Args:
        card_id: ID do card
        title: Novo título (opcional)
        due_date: Data de vencimento no formato "YYYY-MM-DDTHH:MM:SS-HH:MM" (opcional)
        assignee_ids: JSON com lista de IDs de usuários, ex: ["123","456"] (opcional)
        label_ids: JSON com lista de IDs de labels, ex: ["789"] (opcional)

    Returns:
        JSON com dados atualizados do card.
    """
    input_parts = [f"id: {json.dumps(card_id)}"]
    if title:
        input_parts.append(f"title: {json.dumps(title)}")
    if due_date:
        input_parts.append(f"due_date: {json.dumps(due_date)}")
    if assignee_ids:
        try:
            ids = json.loads(assignee_ids)
            input_parts.append(f"assignee_ids: {json.dumps(ids)}")
        except json.JSONDecodeError:
            return json.dumps({"error": "JSON inválido em 'assignee_ids'"})
    if label_ids:
        try:
            ids = json.loads(label_ids)
            input_parts.append(f"label_ids: {json.dumps(ids)}")
        except json.JSONDecodeError:
            return json.dumps({"error": "JSON inválido em 'label_ids'"})

    query = f"""
    mutation {{
        updateCard(input: {{
            {chr(10).join(input_parts)}
        }}) {{
            card {{
                id title due_date
                assignees {{ id name email }}
                labels {{ id name color }}
                current_phase {{ id name }}
            }}
        }}
    }}
    """
    result = _gql(query)
    card = result.get("data", {}).get("updateCard", {}).get("card", {})
    if card.get("id"):
        return _fmt({"status": "updated", **card})
    return _fmt({"status": "error", "raw": result})


@mcp.tool()
def pipefy_update_card_field(card_id: str, field_id: str, value: str) -> str:
    """Atualiza o valor de um campo específico de um card.

    Args:
        card_id: ID do card
        field_id: ID do campo (ex: "nome", "empresa", "telefone")
        value: Novo valor como string

    Returns:
        JSON com resultado da atualização.
    """
    query = f"""
    mutation {{
        updateCardField(input: {{
            card_id: {json.dumps(card_id)}
            field_id: {json.dumps(field_id)}
            new_value: [{json.dumps(value)}]
        }}) {{
            success
            card {{ id title }}
        }}
    }}
    """
    result = _gql(query)
    data = (result.get("data") or {}).get("updateCardField") or {}
    if data.get("success") or data.get("card"):
        return _fmt({"status": "updated", "card": data.get("card"), "field_id": field_id, "value": value})
    return _fmt({"status": "error", "raw": result})


@mcp.tool()
def pipefy_move_card_to_phase(card_id: str, destination_phase_id: str) -> str:
    """Move um card para outra fase do pipe.

    Args:
        card_id: ID do card
        destination_phase_id: ID da fase de destino

    Returns:
        JSON com id, título e nova fase do card.
    """
    query = f"""
    mutation {{
        moveCardToPhase(input: {{
            card_id: {json.dumps(card_id)}
            destination_phase_id: {json.dumps(destination_phase_id)}
        }}) {{
            card {{
                id
                title
                current_phase {{ id name }}
            }}
        }}
    }}
    """
    result = _gql(query)
    card = result.get("data", {}).get("moveCardToPhase", {}).get("card", {})
    if card.get("id"):
        return _fmt({"status": "moved", "id": card["id"], "title": card["title"], "current_phase": card.get("current_phase")})
    return _fmt({"status": "error", "raw": result})


@mcp.tool()
def pipefy_delete_card(card_id: str) -> str:
    """Deleta permanentemente um card.

    Args:
        card_id: ID do card a deletar

    Returns:
        JSON com status da operação.
    """
    query = f"""
    mutation {{
        deleteCard(input: {{ id: {json.dumps(card_id)} }}) {{
            success
        }}
    }}
    """
    result = _gql(query)
    success = result.get("data", {}).get("deleteCard", {}).get("success")
    if success:
        return _fmt({"status": "deleted", "card_id": card_id})
    return _fmt({"status": "error", "raw": result})


@mcp.tool()
def pipefy_search_cards(pipe_id: str, title: str) -> str:
    """Busca cards em um pipe pelo título.

    Args:
        pipe_id: ID do pipe
        title: Título para buscar

    Returns:
        JSON com lista de cards encontrados.
    """
    query = f"""
    {{
        cards(
            pipe_id: {json.dumps(pipe_id)}
            search: {{ title: {json.dumps(title)} }}
        ) {{
            edges {{
                node {{
                    id
                    title
                    current_phase {{ id name }}
                    done
                    due_date
                }}
            }}
        }}
    }}
    """
    result = _gql(query)
    edges = result.get("data", {}).get("cards", {}).get("edges", [])
    cards = [e["node"] for e in edges]
    return _fmt({"count": len(cards), "cards": cards})


@mcp.tool()
def pipefy_create_comment(card_id: str, text: str) -> str:
    """Adiciona um comentário em um card.

    Args:
        card_id: ID do card
        text: Texto do comentário (suporta markdown)

    Returns:
        JSON com id, texto e autor do comentário criado.
    """
    query = f"""
    mutation {{
        createComment(input: {{
            card_id: {json.dumps(card_id)}
            text: {json.dumps(text)}
        }}) {{
            comment {{
                id
                text
                created_at
                author {{ id name email }}
            }}
        }}
    }}
    """
    result = _gql(query)
    comment = result.get("data", {}).get("createComment", {}).get("comment", {})
    if comment.get("id"):
        return _fmt({"status": "created", **comment})
    return _fmt({"status": "error", "raw": result})


# ── TABELAS ────────────────────────────────────────────────────────────────────

@mcp.tool()
def pipefy_create_table_record(table_id: str, fields: str) -> str:
    """Cria um novo registro em uma tabela (database) do Pipefy.

    Args:
        table_id: ID da tabela (ex: "o_t8MKDs")
        fields: JSON com lista de objetos {"field_id": "...", "field_value": "..."}
                Exemplo: [{"field_id":"nome","field_value":"João Silva"},
                          {"field_id":"empresa","field_value":"Acme"}]

    Returns:
        JSON com id e title do registro criado, ou mensagem de erro.
    """
    try:
        fields_list = json.loads(fields)
    except json.JSONDecodeError as e:
        return json.dumps({"error": f"JSON inválido em 'fields': {e}"})

    attrs = "\n            ".join(
        f'{{ field_id: {json.dumps(f["field_id"])}, field_value: {json.dumps(str(f["field_value"]))} }}'
        for f in fields_list
    )
    query = f"""
    mutation {{
        createTableRecord(input: {{
            table_id: {json.dumps(table_id)}
            fields_attributes: [
                {attrs}
            ]
        }}) {{
            table_record {{ id title }}
        }}
    }}
    """
    result = _gql(query)
    record = result.get("data", {}).get("createTableRecord", {}).get("table_record", {})
    if record.get("id"):
        return _fmt({"status": "created", "id": record["id"], "title": record.get("title")})
    return _fmt({"status": "error", "raw": result})


@mcp.tool()
def pipefy_update_record_field(record_id: str, field_id: str, value: str) -> str:
    """Atualiza o valor de um campo específico de um registro de tabela.

    Args:
        record_id: ID do registro (ex: "12345678")
        field_id: ID do campo (ex: "est_gio", "data_da_mensagem")
        value: Novo valor como string

    Returns:
        JSON com resultado da atualização ou mensagem de erro.
    """
    query = f"""
    mutation {{
        setTableRecordFieldValue(input: {{
            table_record_id: {json.dumps(record_id)}
            field_id: {json.dumps(field_id)}
            value: [{json.dumps(value)}]
        }}) {{
            table_record {{ id title }}
        }}
    }}
    """
    result = _gql(query)
    record = result.get("data", {}).get("setTableRecordFieldValue", {}).get("table_record", {})
    if record.get("id"):
        return _fmt({"status": "updated", "id": record["id"], "field_id": field_id, "value": value})
    return _fmt({"status": "error", "raw": result})


@mcp.tool()
def pipefy_get_table_record(record_id: str) -> str:
    """Busca um registro de tabela diretamente pelo ID.

    Args:
        record_id: ID do registro (ex: "12345678")

    Returns:
        JSON com id, title e todos os campos do registro.
    """
    query = f"""
    {{
        table_record(id: {json.dumps(record_id)}) {{
            id
            title
            created_at
            updated_at
            record_fields {{
                field {{ id label type }}
                value
            }}
        }}
    }}
    """
    result = _gql(query)
    record = result.get("data", {}).get("table_record")
    if record is None:
        return _fmt({"status": "error", "raw": result})
    return _fmt({
        "id": record["id"],
        "title": record["title"],
        "created_at": record.get("created_at"),
        "updated_at": record.get("updated_at"),
        "fields": {
            f["field"]["id"]: f["value"]
            for f in record.get("record_fields", [])
        },
    })


@mcp.tool()
def pipefy_search_table_records(table_id: str, value: str, field_id: str = "nome") -> str:
    """Busca registros em uma tabela pelo valor de qualquer campo.

    Args:
        table_id: ID da tabela
        value: Valor a buscar
        field_id: ID do campo onde buscar (padrão: "nome").
                  Exemplos: "nome", "email", "empresa", "cpf", "est_gio"

    Returns:
        JSON com lista de registros encontrados (id, title, fields).
    """
    query = f"""
    {{
        tableRecords(
            tableId: {json.dumps(table_id)}
            filters: [{{ fieldId: {json.dumps(field_id)}, fieldValue: {json.dumps(value)} }}]
        ) {{
            edges {{
                node {{
                    id
                    title
                    record_fields {{
                        field {{ id label }}
                        value
                    }}
                }}
            }}
        }}
    }}
    """
    result = _gql(query)
    edges = result.get("data", {}).get("tableRecords", {}).get("edges", [])
    records = _parse_record_edges(edges)
    return _fmt({"count": len(records), "records": records})


@mcp.tool()
def pipefy_search_table_records_multi(table_id: str, filters: str) -> str:
    """Busca registros em uma tabela aplicando múltiplos filtros simultâneos (AND).

    Args:
        table_id: ID da tabela
        filters: JSON com lista de {"field_id": "...", "value": "..."}
                 Exemplo: [{"field_id":"empresa","value":"Acme"},
                           {"field_id":"est_gio","value":"Ativo"}]

    Returns:
        JSON com lista de registros que satisfazem todos os filtros.
    """
    try:
        filters_list = json.loads(filters)
    except json.JSONDecodeError as e:
        return json.dumps({"error": f"JSON inválido em 'filters': {e}"})

    gql_filters = ", ".join(
        f'{{ fieldId: {json.dumps(f["field_id"])}, fieldValue: {json.dumps(str(f["value"]))} }}'
        for f in filters_list
    )
    query = f"""
    {{
        tableRecords(
            tableId: {json.dumps(table_id)}
            filters: [{gql_filters}]
        ) {{
            edges {{
                node {{
                    id
                    title
                    record_fields {{
                        field {{ id label }}
                        value
                    }}
                }}
            }}
        }}
    }}
    """
    result = _gql(query)
    edges = result.get("data", {}).get("tableRecords", {}).get("edges", [])
    records = _parse_record_edges(edges)
    return _fmt({"count": len(records), "records": records})


@mcp.tool()
def pipefy_list_table_records(table_id: str, page_size: int = 50, after: str = "") -> str:
    """Lista registros de uma tabela com suporte a paginação.

    Args:
        table_id: ID da tabela
        page_size: Quantidade de registros por página (padrão: 50)
        after: Cursor da última página para buscar a próxima (deixe vazio para começar do início)

    Returns:
        JSON com lista de registros e next_cursor. Se next_cursor for null, não há mais páginas.
    """
    after_clause = f", after: {json.dumps(after)}" if after else ""
    query = f"""
    {{
        tableRecords(
            tableId: {json.dumps(table_id)}
            first: {page_size}
            {after_clause}
        ) {{
            pageInfo {{ hasNextPage endCursor }}
            edges {{
                node {{
                    id
                    title
                    record_fields {{
                        field {{ id label }}
                        value
                    }}
                }}
            }}
        }}
    }}
    """
    result = _gql(query)
    data = result.get("data", {}).get("tableRecords", {})
    edges = data.get("edges", [])
    page_info = data.get("pageInfo", {})
    records = _parse_record_edges(edges)
    return _fmt({
        "count": len(records),
        "next_cursor": page_info.get("endCursor") if page_info.get("hasNextPage") else None,
        "records": records,
    })


@mcp.tool()
def pipefy_delete_table_record(record_id: str) -> str:
    """Deleta permanentemente um registro de tabela.

    Args:
        record_id: ID do registro a deletar

    Returns:
        JSON com status da operação.
    """
    query = f"""
    mutation {{
        deleteTableRecord(input: {{ id: {json.dumps(record_id)} }}) {{
            success
        }}
    }}
    """
    result = _gql(query)
    success = result.get("data", {}).get("deleteTableRecord", {}).get("success")
    if success:
        return _fmt({"status": "deleted", "record_id": record_id})
    return _fmt({"status": "error", "raw": result})


# ── PIPES / CONTEXTO ───────────────────────────────────────────────────────────

@mcp.tool()
def pipefy_get_pipe(pipe_id: str) -> str:
    """Retorna detalhes completos de um pipe: fases, labels, membros e campos do formulário inicial.

    Args:
        pipe_id: ID do pipe

    Returns:
        JSON com estrutura completa do pipe.
    """
    query = f"""
    {{
        pipe(id: {json.dumps(pipe_id)}) {{
            id
            name
            color
            cards_count
            opened_cards_count
            phases {{
                id
                name
                cards_count
                fields {{ id label type required }}
            }}
            labels {{ id name color }}
            members {{ user {{ id name email }} }}
            start_form_fields {{ id label type required }}
        }}
    }}
    """
    result = _gql(query)
    pipe = result.get("data", {}).get("pipe")
    if pipe is None:
        return _fmt({"status": "error", "raw": result})
    return _fmt(pipe)


@mcp.tool()
def pipefy_get_pipe_phases(pipe_id: str) -> str:
    """Retorna as fases de um pipe do Pipefy.

    Args:
        pipe_id: ID do pipe (ex: "304089588")

    Returns:
        JSON com lista de {id, name} de cada fase.
    """
    query = f"""
    {{
        pipe(id: {json.dumps(pipe_id)}) {{
            phases {{ id name cards_count }}
        }}
    }}
    """
    result = _gql(query)
    phases = result.get("data", {}).get("pipe", {}).get("phases", [])
    return _fmt({"phases": phases})


@mcp.tool()
def pipefy_get_organization(organization_id: str) -> str:
    """Retorna pipes, tabelas e membros de uma organização.

    Args:
        organization_id: ID da organização

    Returns:
        JSON com pipes, tabelas e membros da organização.
    """
    query = f"""
    {{
        organization(id: {json.dumps(organization_id)}) {{
            id
            name
            pipes {{ id name cards_count opened_cards_count color }}
            tables {{ edges {{ node {{ id name }} }} }}
            members {{ user {{ id name email }} }}
        }}
    }}
    """
    result = _gql(query)
    org = result.get("data", {}).get("organization")
    if org is None:
        return _fmt({"status": "error", "raw": result})
    # Normalizar tabelas
    tables = [e["node"] for e in org.get("tables", {}).get("edges", [])]
    return _fmt({
        "id": org["id"],
        "name": org["name"],
        "pipes": org.get("pipes", []),
        "tables": tables,
        "members": org.get("members", []),
    })


@mcp.tool()
def pipefy_me() -> str:
    """Retorna dados do usuário autenticado pelo token atual.

    Returns:
        JSON com id, nome, email, username e timezone do usuário.
    """
    query = """
    {
        me {
            id
            name
            email
            username
            avatar_url
            created_at
            locale
            time_zone
        }
    }
    """
    result = _gql(query)
    me = result.get("data", {}).get("me")
    if me is None:
        return _fmt({"status": "error", "raw": result})
    return _fmt(me)


# ── WEBHOOKS ───────────────────────────────────────────────────────────────────
# Desabilitado: requer endpoint público para receber payloads.
# Para habilitar, descomente as funções abaixo e reinicie o servidor.

# @mcp.tool()
# def pipefy_create_webhook(
#     url: str,
#     actions: str,
#     name: str = "",
#     pipe_id: str = "",
#     table_id: str = "",
#     headers: str = "",
# ) -> str:
#     """Cria um webhook em um pipe ou tabela para receber eventos em tempo real.
#
#     Args:
#         url: URL que receberá os payloads (ex: "https://meuservidor.com/webhook")
#         actions: JSON com lista de eventos a monitorar.
#                  Eventos de pipe: ["card.create","card.move","card.field_update",
#                                    "card.done","card.delete","card.late","card.overdue"]
#                  Eventos de tabela: ["table_record.create","table_record.update","table_record.delete"]
#                  Exemplo: ["card.create","card.move","card.done"]
#         name: Nome do webhook (opcional)
#         pipe_id: ID do pipe (informar pipe_id OU table_id)
#         table_id: ID da tabela (informar pipe_id OU table_id)
#         headers: JSON com headers HTTP adicionais, ex: {"Authorization": "Bearer TOKEN"} (opcional)
#
#     Returns:
#         JSON com id, url e actions do webhook criado.
#     """
#     if not pipe_id and not table_id:
#         return json.dumps({"error": "Informe pipe_id ou table_id."})
#
#     try:
#         actions_list = json.loads(actions)
#     except json.JSONDecodeError as e:
#         return json.dumps({"error": f"JSON inválido em 'actions': {e}"})
#
#     input_parts = [f"url: {json.dumps(url)}", f"actions: {json.dumps(actions_list)}"]
#     if name:
#         input_parts.append(f"name: {json.dumps(name)}")
#     if pipe_id:
#         input_parts.append(f"pipe_id: {json.dumps(pipe_id)}")
#     if table_id:
#         input_parts.append(f"table_id: {json.dumps(table_id)}")
#     if headers:
#         input_parts.append(f"headers: {json.dumps(headers)}")
#
#     query = f"""
#     mutation {{
#         createWebhook(input: {{
#             {chr(10).join(input_parts)}
#         }}) {{
#             webhook {{ id name url actions }}
#         }}
#     }}
#     """
#     result = _gql(query)
#     webhook = result.get("data", {}).get("createWebhook", {}).get("webhook", {})
#     if webhook.get("id"):
#         return _fmt({"status": "created", **webhook})
#     return _fmt({"status": "error", "raw": result})


# @mcp.tool()
# def pipefy_delete_webhook(webhook_id: str) -> str:
#     """Remove um webhook existente.
#
#     Args:
#         webhook_id: ID do webhook a remover
#
#     Returns:
#         JSON com status da operação.
#     """
#     query = f"""
#     mutation {{
#         deleteWebhook(input: {{ id: {json.dumps(webhook_id)} }}) {{
#             success
#         }}
#     }}
#     """
#     result = _gql(query)
#     success = result.get("data", {}).get("deleteWebhook", {}).get("success")
#     if success:
#         return _fmt({"status": "deleted", "webhook_id": webhook_id})
#     return _fmt({"status": "error", "raw": result})


# ── AVANÇADO ───────────────────────────────────────────────────────────────────

@mcp.tool()
def pipefy_graphql(query: str) -> str:
    """Executa uma query ou mutation GraphQL diretamente na API do Pipefy.
    Use para operações avançadas não cobertas pelas outras ferramentas.

    Args:
        query: Query ou mutation GraphQL completa

    Returns:
        JSON com a resposta bruta da API.
    """
    result = _gql(query)
    return _fmt(result)


# ── Entry point ────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    mcp.run()
