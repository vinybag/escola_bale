"""Telefone brasileiro: valida e deixa num formato único para o cadastro."""

import re


def formatar_telefone(texto):
    """
    '11999990000', '(11) 99999-0000', '+55 11 99999-0000' -> '(11) 99999-0000'.
    Vazio -> ''. Número que não parece telefone brasileiro (DDD + 8 ou 9 dígitos) -> ValueError.
    """
    digitos = re.sub(r'\D', '', texto or '')

    if not digitos:
        return ''

    if len(digitos) in (12, 13) and digitos.startswith('55'):
        digitos = digitos[2:]

    if len(digitos) not in (10, 11) or digitos[0] == '0' or digitos[1] == '0':
        raise ValueError(texto)

    if len(digitos) == 11:
        if digitos[2] != '9':
            raise ValueError(texto)
        return f'({digitos[:2]}) {digitos[2:7]}-{digitos[7:]}'

    return f'({digitos[:2]}) {digitos[2:6]}-{digitos[6:]}'
