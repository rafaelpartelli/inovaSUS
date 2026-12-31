"""Atualiza aps/dados/sigtap.tsv com o arquivo oficial do mês.

Uso: python3 scripts/atualizar_sigtap.py TabelaUnificada_AAAAMM.zip
O arquivo vem do site do SIGTAP (DATASUS). Depois, rode docker compose up -d --build.
"""

import csv
import io
import sys
import zipfile
from pathlib import Path

DESTINO = Path(__file__).resolve().parent.parent / "aps" / "dados" / "sigtap.tsv"


def ler(arquivo):
    with zipfile.ZipFile(arquivo) as z:
        leiaute = csv.DictReader(io.StringIO(z.read("tb_procedimento_layout.txt").decode("latin-1")))
        posicoes = {x["Coluna"]: (int(x["Inicio"]) - 1, int(x["Fim"])) for x in leiaute}
        for linha in z.read("tb_procedimento.txt").decode("latin-1").splitlines():
            codigo = linha[slice(*posicoes["CO_PROCEDIMENTO"])].strip()
            nome = " ".join(linha[slice(*posicoes["NO_PROCEDIMENTO"])].split())
            if len(codigo) == 10 and codigo.isdigit() and nome:
                yield codigo, nome


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    linhas = sorted(ler(sys.argv[1]))
    if len(linhas) < 4000:
        sys.exit(f"Só {len(linhas)} procedimentos: arquivo incompleto, nada foi alterado.")
    DESTINO.write_text("".join(f"{c}\t{n}\n" for c, n in linhas), encoding="utf-8")
    print(f"{len(linhas)} procedimentos gravados em {DESTINO}")
