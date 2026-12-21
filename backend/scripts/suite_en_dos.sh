#!/usr/bin/env bash
# Corre la suite completa del backend en dos mitades a la vez, cada una con su base, y junta la
# cobertura con el umbral de pytest.ini (docs/backend/pruebas.md). Tarda la mitad que `pytest`.
#   docker compose up -d db-test
#   backend/scripts/suite_en_dos.sh [logs]
# La segunda base es un contenedor propio en el puerto 5436, que se borra al terminar.
R=$(cd "$(dirname "$0")/../.." && pwd); V=$R/backend/.venv/bin; BASE=timu-suite-en-dos
D=${1:-$(mktemp -d)}; mkdir -p "$D" && D=$(cd "$D" && pwd) || exit 2
cd "$R/backend" || exit 2
if ps -eo args | grep '[.]venv/bin/pytest' | grep -qv 'bash -c'; then
  echo "hay otro pytest en marcha: comparte db-test"; exit 2
fi
umbral=$(sed -n 's/.*--cov-fail-under=\([0-9]*\).*/\1/p' pytest.ini)
[ -n "$umbral" ] || { echo "pytest.ini sin --cov-fail-under"; exit 2; }
docker rm -f "$BASE" >/dev/null 2>&1
trap 'kill $(jobs -p) 2>/dev/null; docker rm -f "$BASE" >/dev/null 2>&1' EXIT
trap 'exit 143' TERM INT
docker run -d --name "$BASE" --tmpfs /var/lib/postgresql -e POSTGRES_USER=timu \
  -e POSTGRES_PASSWORD=timu -e POSTGRES_DB=timu_test -p 127.0.0.1:5436:5432 \
  postgres:18-alpine >/dev/null || exit 2
# Por TCP: el servidor temporal con que se inicializa la imagen solo escucha en el socket.
until docker exec -e PGPASSWORD=timu "$BASE" psql -h 127.0.0.1 -U timu -d timu_test -c 'select 1' \
  >/dev/null 2>&1; do sleep 1; done
# Todos los ficheros, repartidos por peso: una prueba de migracion cuesta unas ocho normales.
python3 - "$D" <<'PY' || exit 2
import pathlib
import re
import sys

pesos = []
for f in sorted(pathlib.Path("tests").rglob("test_*.py")):
    n = len(re.findall(r"^\s*(?:async )?def test_", f.read_text(), re.M))
    pesos.append((n * (8 if f.name == "test_migraciones.py" else 1), str(f)))
mitades = [[0, []], [0, []]]
for peso, f in sorted(pesos, reverse=True):
    m = min(mitades, key=lambda m: m[0])
    m[0] += peso
    m[1].append(f)
for i, (_, ficheros) in enumerate(mitades):
    pathlib.Path(sys.argv[1], f"mitad{i}.txt").write_text("\n".join(sorted(ficheros)))
print(f"{len(pesos)} ficheros en dos mitades; los registros, en {sys.argv[1]}")
PY
rm -f "$D"/cov.*
mapfile -t A < "$D/mitad0.txt"; mapfile -t B < "$D/mitad1.txt"
COVERAGE_FILE=$D/cov.0 "$V/pytest" --cov-report= --cov-fail-under=0 "${A[@]}" > "$D/mitad0.log" 2>&1 & pa=$!
COVERAGE_FILE=$D/cov.1 TEST_DATABASE_URL=postgresql+asyncpg://timu:timu@localhost:5436/timu_test \
  "$V/pytest" --cov-report= --cov-fail-under=0 "${B[@]}" > "$D/mitad1.log" 2>&1 & pb=$!
wait $pa; ra=$?; wait $pb; rb=$?
grep -hE '^(FAILED|ERROR) |(passed|failed|error).* in ' "$D/mitad0.log" "$D/mitad1.log"
export COVERAGE_FILE=$D/cov.total
"$V/coverage" combine --keep "$D/cov.0" "$D/cov.1" >/dev/null && \
  "$V/coverage" report --fail-under="$umbral" > "$D/cobertura.txt"; rc=$?
tail -1 "$D/cobertura.txt"
echo "mitades $ra y $rb, cobertura $rc (umbral $umbral)"
[ $ra -eq 0 ] && [ $rb -eq 0 ] && [ $rc -eq 0 ]
