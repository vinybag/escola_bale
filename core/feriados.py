"""
Feriados e dias úteis, usados no vencimento das mensalidades.

Nacionais (mais Carnaval, Sexta-feira Santa e Corpus Christi) são calculados para
qualquer ano. Estaduais saem do estado escolhido nas configurações. Municipais são
a lista que a escola confere nas configurações (preenchida ao escolher a cidade).
"""
import re
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path

ARQUIVO_MUNICIPIOS = Path(__file__).resolve().parent / 'dados' / 'municipios.tsv'

NACIONAIS = ('01/01', '21/04', '01/05', '07/09', '12/10', '02/11', '15/11', '20/11', '25/12')

# Feriados estaduais de data fixa que não são nacionais.
ESTADUAIS = {
    'AC': ('23/01', '08/03', '15/06', '06/08', '05/09'),
    'AL': ('24/06', '29/06', '16/09', '30/11'),
    'AM': ('05/09', '08/12'),
    'AP': ('19/03', '15/05', '25/07', '13/09', '30/11', '08/12'),
    'BA': ('02/07',),
    'CE': ('25/03',),
    'DF': ('30/11',),
    'ES': ('28/04',),
    'MA': ('28/07',),
    'MS': ('11/10',),
    'PA': ('15/08', '08/12'),
    'PB': ('26/07', '05/08'),
    'PE': ('06/03', '24/06'),
    'PI': ('19/10',),
    'RJ': ('23/04',),
    'RN': ('03/10',),
    'RO': ('04/01', '18/06'),
    'RR': ('05/10',),
    'RS': ('20/09',),
    'SC': ('11/08',),
    'SE': ('08/07',),
    'SP': ('09/07',),
    'TO': ('08/09', '05/10'),
}

UFS = (
    'AC', 'AL', 'AM', 'AP', 'BA', 'CE', 'DF', 'ES', 'GO', 'MA', 'MG', 'MS', 'MT', 'PA',
    'PB', 'PE', 'PI', 'PR', 'RJ', 'RN', 'RO', 'RR', 'RS', 'SC', 'SE', 'SP', 'TO',
)


@lru_cache(maxsize=1)
def _municipios():
    """{código IBGE: (UF, nome, [(dd/mm, nome do feriado)])}"""
    cidades = {}
    with open(ARQUIVO_MUNICIPIOS, encoding='utf-8') as arquivo:
        for linha in arquivo:
            if linha.startswith('#'):
                continue
            uf, nome, codigo, feriados = linha.rstrip('\n').split('\t')
            lista = [tuple(f.split(' ', 1)) for f in feriados.split('|') if f != '-']
            cidades[int(codigo)] = (uf, nome, lista)
    return cidades


def cidades_da_uf(uf):
    """Cidades do estado, com a sugestão de feriados municipais de cada uma."""
    return sorted(
        (
            {'codigo': codigo, 'nome': nome, 'feriados': '\n'.join(' '.join(f) for f in lista)}
            for codigo, (estado, nome, lista) in _municipios().items() if estado == uf
        ),
        key=lambda c: c['nome'],
    )


def cidade_valida(codigo, uf):
    cidade = _municipios().get(codigo)
    return bool(cidade) and cidade[0] == uf


def ler_feriados_municipais(texto):
    """
    Uma linha por feriado: "dd/mm Nome" (repete todo ano) ou "dd/mm/aaaa Nome"
    (só naquele ano, para os de data móvel). Devolve o conjunto de datas em texto.
    Levanta ValueError apontando a primeira linha inválida.
    """
    datas = set()
    for linha in (texto or '').splitlines():
        linha = linha.strip()
        if not linha:
            continue
        achado = re.match(r'^(\d{1,2})/(\d{1,2})(?:/(\d{4}))?(?:\s|$)', linha)
        try:
            if not achado:
                raise ValueError
            dia, mes, ano = achado.groups()
            # 2028 é bissexto, então 29/02 é aceito sem ano.
            date(int(ano or 2028), int(mes), int(dia))
        except ValueError:
            raise ValueError(f'Feriado municipal inválido: "{linha}". Use dd/mm Nome.')
        chave = f'{int(dia):02d}/{int(mes):02d}'
        datas.add(f'{chave}/{ano}' if ano else chave)
    return datas


def pascoa(ano):
    """Domingo de Páscoa (algoritmo de Meeus/Jones/Butcher)."""
    a, (b, c) = ano % 19, divmod(ano, 100)
    d, e = divmod(b, 4)
    g = (8 * b + 13) // 25
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 19 * l) // 433
    mes = (h + l - 7 * m + 90) // 25
    return date(ano, mes, (h + l - 7 * m + 33 * mes + 19) % 32)


def eh_feriado(dia, uf='', municipais=frozenset()):
    curta = f'{dia:%d/%m}'
    if curta in NACIONAIS or curta in ESTADUAIS.get(uf, ()):
        return True
    if curta in municipais or f'{dia:%d/%m/%Y}' in municipais:
        return True
    # Carnaval (segunda e terça), Sexta-feira Santa e Corpus Christi
    return (dia - pascoa(dia.year)).days in (-48, -47, -2, 60)


def proximo_dia_util(dia, uf='', municipais=frozenset()):
    """O próprio dia, se for útil; senão o primeiro dia útil seguinte."""
    while dia.weekday() >= 5 or eh_feriado(dia, uf, municipais):
        dia += timedelta(days=1)
    return dia


def calculadora_da_escola():
    """Função data -> próximo dia útil, já com o local configurado pela escola."""
    from core.models import ConfiguracaoEscola

    config = ConfiguracaoEscola.obter()
    municipais = ler_feriados_municipais(config.feriados_municipais)
    return lambda dia: proximo_dia_util(dia, config.estado, municipais)
