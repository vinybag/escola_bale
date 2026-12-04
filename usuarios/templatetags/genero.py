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
