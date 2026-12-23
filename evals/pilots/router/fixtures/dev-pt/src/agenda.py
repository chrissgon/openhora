"""Agenda da Oficina Pedal Norte."""

VAGAS_POR_DIA = 6


def pode_agendar(agendados, dia):
    """Diz se ainda cabe mais um conserto no dia."""
    return sum(1 for item in agendados if item["dia"] == dia) < VAGAS_POR_DIA
