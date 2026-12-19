#!/usr/bin/env bash
# Verifica cada commit sobre su propio estado (CONTRIBUTING.md §2), en un worktree aparte:
#   git worktree add --detach ../timu-verif HEAD
#   ln -s "$PWD/frontend/node_modules" ../timu-verif/frontend/node_modules
#   backend/scripts/verificar_commits.sh ../timu-verif /tmp/logs <sha>...
# En cada commit corren a la vez el estilo y los tipos, la suite del backend y, si toca frontend/, la
# del panel. Para en el primero que falla. Un solo pytest por base: otra tanda a la vez pide otro
# worktree y otra base, en TEST_DATABASE_URL (docs/backend/pruebas.md).
[ $# -ge 3 ] || { echo "uso: $0 <worktree> <logs> <sha>..."; exit 2; }
R=$(cd "$(dirname "$0")/../.." && pwd); V=$R/backend/.venv/bin
W=$(cd "$1" && pwd) || exit 2
mkdir -p "$2" && D=$(cd "$2" && pwd) || exit 2
[ "$W" != "$R" ] || { echo "el worktree no puede ser la copia de trabajo"; exit 2; }
shift 2
# Dos tandas no corren a la vez la suite del panel: agota los tiempos de Vitest.
export CERROJO=${TMPDIR:-/tmp}/timu-panel.lock
trap 'kill $(jobs -p) 2>/dev/null; exit 143' TERM INT
for sha in "$@"; do
  c=$(git -C "$R" rev-parse --short "$sha"); t0=$SECONDS; fe=0; pf=
  git -C "$W" checkout -q --detach "$c" || { echo "$c checkout FALLA"; exit 1; }
  (cd "$W/backend" && "$V/ruff" format --check . && "$V/ruff" check . && "$V/mypy" app) > "$D/$c-est.log" 2>&1 & pe=$!
  if git -C "$R" diff --name-only "$c~1" "$c" | grep -q '^frontend/'; then
    (cd "$W/frontend" && exec flock "$CERROJO" npm run verificar) > "$D/$c-fe.log" 2>&1 & pf=$!
  fi
  (cd "$W/backend" && exec "$V/pytest" -q -p no:warnings) > "$D/$c-be.log" 2>&1 & pb=$!
  wait $pb; be=$?; wait $pe; est=$?; [ -n "$pf" ] && { wait $pf; fe=$?; }
  echo "$c estilo=$est backend=$be panel=$([ -n "$pf" ] && echo $fe || echo no-toca) $((SECONDS-t0))s $(grep -E '[0-9]+ (passed|failed)' "$D/$c-be.log" | tail -1)"
  [ $be -eq 0 ] && [ $fe -eq 0 ] && [ $est -eq 0 ] || { echo "PARA en $c"; exit 1; }
done
echo "TODOS EN VERDE"
