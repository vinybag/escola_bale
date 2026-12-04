"""Pequenos textos em português usados em telas e cobranças."""


def juntar_nomes(nomes):
    """['Ana'] -> 'Ana' · ['Ana', 'Bia'] -> 'Ana e Bia' · ['Ana', 'Bia', 'Cléo'] -> 'Ana, Bia e Cléo'."""
    nomes = [n for n in nomes if n]

    if len(nomes) <= 1:
        return ''.join(nomes)

    return ', '.join(nomes[:-1]) + ' e ' + nomes[-1]
