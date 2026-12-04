"""
main.py -- Executa o monitor contra todos os cenarios sinteticos (2 circuitos
x 11 cenarios + 1 bonus estrutural) e imprime um relatorio legivel + metricas
agregadas.

Uso:
    python main.py
"""

from __future__ import annotations

from config import load_circuit_config
from monitor import run_monitor, tempo_transit_informativo
from propriedades import rotulo   # catalogo (Fase 1): imprime nome do codigo + nome do artigo
from scenarios import (
    CIRCUITOS,
    cenario_fase_desativada_aparece,
    cenarios_do_circuito,
)


def _fmt(x, casas=2):
    """Formata float para o relatorio; '-' para None."""
    if x is None:
        return "-"
    return f"{x:.{casas}f}"


def _status(r):
    if not r.aplicavel:
        return "N/A"
    return "OK" if r.satisfeita else "VIOLADA"


def imprime_relatorio_cenario(nome_curto, trace, resultados):
    print()
    print("=" * 96)
    print(f"CENARIO [{nome_curto}]  --  {trace.descricao}")
    print(f"  fases no trace: {len(trace.records)}  |  "
          f"sequencia: {' -> '.join(trace.nomes_das_fases())}")
    transit = tempo_transit_informativo(trace)
    if transit is not None:
        print(f"  info (nao formal): TRANSIT durou {transit:.2f} s -- fora do escopo de phi5")
    print("=" * 96)
    print(f"{'Prop (codigo / artigo)':<24} {'Status':<9} {'Fase da violacao':<26} "
          f"{'Observado':>13} {'Limite':>10} {'Atraso(s)':>10}")
    print("-" * 96)
    for r in resultados:
        casas = 3 if r.unidade == "s" else 2
        if r.prop_id == "phi4" and not r.satisfeita and r.valor_observado < 0:
            observado = "sem saida"
        elif r.prop_id == "phi6":
            observado = _fmt(r.valor_observado, 0)
        else:
            observado = f"{r.valor_observado:.{casas}f} {r.unidade}"
        limite = _fmt(r.limite, 0) if r.prop_id == "phi6" else f"{r.limite:.{casas}f}"
        print(f"{rotulo(r.prop_id, 'sintetico'):<24} {_status(r):<9} {r.fase_violacao:<26} "
              f"{observado:>13} {limite:>10} {_fmt(r.atraso_deteccao_s):>10}")
    print("-" * 96)
    for r in resultados:
        if (not r.satisfeita) or (not r.aplicavel):
            print(f"  * {rotulo(r.prop_id, 'sintetico')}: {r.detalhe}")


def _roda_lote(cenarios, cfg, linhas_resumo, contadores):
    """Roda uma lista de (nome, gerador, esperado) e acumula metricas."""
    for nome_curto, gerar_trace, esperado_ids in cenarios:
        trace = gerar_trace()
        resultados = run_monitor(trace, cfg)
        imprime_relatorio_cenario(nome_curto, trace, resultados)

        violadas = {r.prop_id for r in resultados if r.aplicavel and not r.satisfeita}
        esperado = set(esperado_ids)

        if esperado:
            contadores["com_falha"] += 1
            if esperado.issubset(violadas):
                contadores["detectados"] += 1
                extra = violadas - esperado
                veredito = "FALHA DETECTADA"
                obs_extra = f" (+ tambem: {sorted(extra)})" if extra else ""
            else:
                veredito = "FALHA NAO DETECTADA"
                obs_extra = f" (esperava {sorted(esperado)}, obteve {sorted(violadas)})"
            atrasos = [
                r.atraso_deteccao_s for r in resultados
                if r.prop_id in esperado and not r.satisfeita and r.atraso_deteccao_s is not None
            ]
            atraso_txt = f"{min(atrasos):.1f} s" if atrasos else "-"
            print(f"\n  >>> {veredito}{obs_extra}  |  atraso de deteccao: {atraso_txt}")
            linhas_resumo.append((nome_curto, veredito, sorted(esperado), sorted(violadas), atraso_txt))
        else:
            if violadas:
                contadores["falsos_positivos"] += len(violadas)
                print(f"\n  >>> FALSO POSITIVO: {sorted(violadas)}")
                linhas_resumo.append((nome_curto, "FALSO POSITIVO", [], sorted(violadas), "-"))
            else:
                print("\n  >>> OK: nenhuma violacao no cenario nominal")
                linhas_resumo.append((nome_curto, "OK (limpo)", [], [], "-"))


def main():
    contadores = {"com_falha": 0, "detectados": 0, "falsos_positivos": 0}
    linhas_resumo = []

    for circuito in CIRCUITOS:
        cfg = load_circuit_config(circuito)
        print()
        print("#" * 96)
        print(f"CIRCUITO: {circuito.upper()}  (receita 13 'Recipe A', banco dump_sintetico.sql)")
        janelas_txt = "   ".join(f"{fase}: {cfg.janelas[fase]} mbar" for fase in sorted(cfg.janelas))
        print(f"  janelas: {janelas_txt}")
        print(f"  sequencia ativa: {' -> '.join(p.name for p in cfg.active_sequence)}")
        print(f"  T_ciclo_max (phi5, P20->PROCESS_END) = {cfg.t_ciclo_max:.1f} s")
        print("#" * 96)
        _roda_lote(cenarios_do_circuito(circuito), cfg, linhas_resumo, contadores)

    # Cenario bonus: fase desativada aparecendo -- roda contra a config frontal
    # (o circuito nao importa para testar phi6).
    cfg_frontal = load_circuit_config("frontal")
    _roda_lote(
        [("fase_desativada", cenario_fase_desativada_aparece, ["phi6"])],
        cfg_frontal, linhas_resumo, contadores,
    )

    # ------------------------------------------------------------------ #
    # Metricas agregadas                                                 #
    # ------------------------------------------------------------------ #
    print()
    print("#" * 96)
    print("METRICAS AGREGADAS")
    print("#" * 96)
    print(f"{'Cenario':<18} {'Veredito':<22} {'Esperado':<22} {'Detectado':<22} {'Atraso':>8}")
    print("-" * 96)
    for nome_curto, veredito, esp, det, atraso_txt in linhas_resumo:
        print(f"{nome_curto:<18} {veredito:<22} {str(esp):<22} {str(det):<22} {atraso_txt:>8}")
    print("-" * 96)

    total_com_falha = contadores["com_falha"]
    total_detectados = contadores["detectados"]
    taxa = (100.0 * total_detectados / total_com_falha) if total_com_falha else 0.0
    print(f"Cenarios com falha injetada          : {total_com_falha}")
    print(f"Falhas corretamente detectadas       : {total_detectados}")
    print(f"Taxa de deteccao                     : {taxa:.1f}%")
    print(f"Falsos positivos (cenarios nominais)  : {contadores['falsos_positivos']}  (esperado: 0)")


if __name__ == "__main__":
    main()
