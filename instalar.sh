#!/bin/bash
# ════════════════════════════════════════════════════════════════
#  Pipefy MCP — Script de instalação automática
#  Executa a partir da pasta onde está este script
# ════════════════════════════════════════════════════════════════

set -e
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

echo "────────────────────────────────────────────────────────────"
echo "  Pipefy MCP — Instalação"
echo "────────────────────────────────────────────────────────────"

# 1. Token Pipefy
echo ""
echo "▶ Token da API do Pipefy"
echo "  Cole seu token pessoal do Pipefy e pressione ENTER."
echo "  (Encontre em: Pipefy → Perfil → Token de API)"
echo ""
read -r -p "  Token: " PIPEFY_TOKEN

if [ -z "$PIPEFY_TOKEN" ]; then
    echo ""
    echo "✗ Token não informado. Instalação cancelada."
    exit 1
fi

echo "  ✅ Token recebido."

# 2. Instalar dependências Python
echo ""
echo "▶ Instalando dependências Python..."
pip3 install mcp httpx "httpx[socks]" --break-system-packages --quiet \
  || pip install mcp httpx "httpx[socks]" --quiet

echo "  ✅ Dependências instaladas."

# 3. Testar conexão com a API do Pipefy
echo ""
echo "▶ Testando conexão com a API do Pipefy..."
PIPEFY_TOKEN="$PIPEFY_TOKEN" python3 - <<'PYEOF'
import os, sys, httpx
token = os.environ["PIPEFY_TOKEN"]
try:
    r = httpx.post(
        "https://api.pipefy.com/graphql",
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        json={"query": "{ me { id name email } }"},
        timeout=15,
    )
    r.raise_for_status()
    data = r.json()
    me = data.get("data", {}).get("me", {})
    if me.get("id"):
        print(f"  ✅ API OK — conectado como: {me.get('name')} ({me.get('email')})")
    else:
        print(f"  ✗ Token inválido ou sem permissão. Resposta: {data}")
        sys.exit(1)
except Exception as e:
    print(f"  ✗ Falha na conexão: {e}")
    sys.exit(1)
PYEOF

# 4. Registrar o MCP no Claude (claude_desktop_config.json)
echo ""
echo "▶ Atualizando configuração do Claude..."

# Detectar caminho do config
CONFIG_PATH=""
for candidate in \
  "$HOME/Library/Application Support/Claude/claude_desktop_config.json" \
  "$HOME/.config/Claude/claude_desktop_config.json" \
  "$HOME/AppData/Roaming/Claude/claude_desktop_config.json"; do
  if [ -f "$candidate" ]; then
    CONFIG_PATH="$candidate"
    break
  fi
done

if [ -z "$CONFIG_PATH" ]; then
    # Criar no caminho padrão do sistema
    if [[ "$OSTYPE" == "darwin"* ]]; then
        CONFIG_PATH="$HOME/Library/Application Support/Claude/claude_desktop_config.json"
    else
        CONFIG_PATH="$HOME/.config/Claude/claude_desktop_config.json"
    fi
    mkdir -p "$(dirname "$CONFIG_PATH")"
    echo '{"mcpServers":{}}' > "$CONFIG_PATH"
    echo "  -> Arquivo de configuração criado em: $CONFIG_PATH"
fi

# Atualizar o JSON usando Python (garantido estar disponível)
PIPEFY_TOKEN="$PIPEFY_TOKEN" SCRIPT_DIR="$SCRIPT_DIR" CONFIG_PATH="$CONFIG_PATH" python3 - <<'PYEOF'
import json, os, sys

token       = os.environ["PIPEFY_TOKEN"]
script_dir  = os.environ["SCRIPT_DIR"]
config_path = os.environ["CONFIG_PATH"]

with open(config_path, "r", encoding="utf-8") as f:
    config = json.load(f)

config.setdefault("mcpServers", {})

config["mcpServers"]["pipefy_rw"] = {
    "command": "python3",
    "args": [f"{script_dir}/server.py"],
    "env": {
        "PIPEFY_TOKEN": token
    }
}

with open(config_path, "w", encoding="utf-8") as f:
    json.dump(config, f, ensure_ascii=False, indent=2)

print(f"  ✅ claude_desktop_config.json atualizado em: {config_path}")
PYEOF

# 5. Atualizar skills (se disponível)
CLAUDE_SKILLS_DIR=""
for candidate in \
  "$HOME/.claude/skills" \
  "$HOME/Library/Application Support/Claude/skills" \
  "$HOME/AppData/Roaming/Claude/skills"; do
  if [ -d "$candidate" ]; then
    CLAUDE_SKILLS_DIR="$candidate"
    break
  fi
done

if [ -n "$CLAUDE_SKILLS_DIR" ]; then
  echo ""
  echo "▶ Atualizando skills em: $CLAUDE_SKILLS_DIR"
  for skill in linkedin-novas-conexoes linkedin-novas-mensagens linkedin-validacao-respostas; do
    src="${SCRIPT_DIR}/skills_atualizadas/${skill}/SKILL.md"
    dst="${CLAUDE_SKILLS_DIR}/${skill}/SKILL.md"
    if [ -f "$src" ] && [ -f "$dst" ]; then
      cp "$src" "$dst"
      echo "  ✅ $skill/SKILL.md atualizado"
    fi
  done
fi

# 6. Resumo final
echo ""
echo "════════════════════════════════════════════════════════════"
echo "  ✅ Instalação concluída com sucesso!"
echo "════════════════════════════════════════════════════════════"
echo ""
echo "  Servidor : ${SCRIPT_DIR}/server.py"
echo "  Config   : ${CONFIG_PATH}"
echo ""
echo "  Ferramentas disponíveis:"
echo "    • pipefy_create_table_record"
echo "    • pipefy_update_record_field"
echo "    • pipefy_search_table_records       (qualquer campo)"
echo "    • pipefy_search_table_records_multi (múltiplos filtros)"
echo "    • pipefy_list_table_records         (paginação)"
echo "    • pipefy_get_pipe_phases"
echo "    • pipefy_create_card"
echo "    • pipefy_search_cards"
echo "    • pipefy_graphql"
echo ""
echo "  PRÓXIMO PASSO: Feche e reabra o Claude Desktop."
echo "════════════════════════════════════════════════════════════"
