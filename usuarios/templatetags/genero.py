"""
Concordância de gênero nas telas.

No geral o sistema fala "alunas". Quando a tela é sobre UMA pessoa em particular,
o texto segue o campo "gênero" dela:

    {{ aluna|mf:"aluno,aluna" }}          -> aluno (masculino) ou aluna (qualquer outro caso)
    Detalhes d{{ aluna|mf:"o,a" }} {{ aluna|mf:"aluno,aluna" }}

O primeiro texto é o masculino e o segundo o feminino. Gênero feminino, "outro",
em branco ou pessoa não informada ficam sempre no feminino, que é o padrão da escola.
"""

from django import template

register = template.Library()


@register.filter
def mf(pessoa, opcoes):
    masculino, _, feminino = str(opcoes).partition(',')

    if getattr(pessoa, 'genero', None) == 'M':
        return masculino

    return feminino


FAIXAS = {
    'infantil': 'aluno infantil,aluna infantil',
    'menor': 'aluno menor de idade,aluna menor de idade',
    'adulto': 'aluno adulto,aluna adulta',
}

FAIXAS_CURTAS = {
    'infantil': 'Infantil,Infantil',
    'menor': 'Menor de idade,Menor de idade',
    'adulto': 'Adulto,Adulta',
}


@register.filter
def rotulo_faixa(aluna):
    """'Aluna infantil' · 'Aluno menor de idade' · 'Aluna adulta' (pela idade e pelo gênero)."""
    texto = mf(aluna, FAIXAS[aluna.faixa_etaria])

    return texto[:1].upper() + texto[1:]


@register.filter
def faixa_curta(aluna):
    """'Infantil' · 'Menor de idade' · 'Adulto'/'Adulta'."""
    return mf(aluna, FAIXAS_CURTAS[aluna.faixa_etaria])


@register.filter
def faixa_slug(aluna):
    """'infantil' · 'menor' · 'adulto' (para classes de CSS)."""
    return aluna.faixa_etaria
