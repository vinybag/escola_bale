from calendar import monthrange
from datetime import date
from django.core.management.base import BaseCommand
from django.db import IntegrityError
from core.feriados import calculadora_da_escola
from pagamentos.models import Mensalidade
from precos import servico as precos_servico
from usuarios.models import Aluna


class Command(BaseCommand):
    help = 'Gera mensalidades para o mês atual (uso manual) ou mês específico via --mes e --ano'

    def add_arguments(self, parser):
        parser.add_argument('--ano', type=int)
        parser.add_argument('--mes', type=int)

    def handle(self, *args, **options):
        hoje = date.today()
        ano = options.get('ano')
        mes = options.get('mes')

        if ano and mes:
            mes_referencia = date(ano, mes, 1)
        else:
            # Padrão: mês atual (uso manual/botão)
            mes_referencia = date(hoje.year, hoje.month, 1)

        self.stdout.write(
            self.style.WARNING(
                f'Gerando mensalidades para: {mes_referencia.strftime("%m/%Y")}'
            )
        )

        alunas = Aluna.objects.filter(
            ativa=True,
            gerar_mensalidade_automatica=True,
            valor_mensalidade__isnull=False,
        ).select_related('responsavel').prefetch_related('grupos_desconto')

        ajustar_para_dia_util = calculadora_da_escola()

        criadas = 0
        ignoradas = 0
        erros = 0

        for aluna in alunas:
            try:
                # Login escolhido na ficha, representante do grupo de família ou responsável da ficha
                pagador = precos_servico.pagador_da_aluna(aluna, usar_login_proprio=False)

                if pagador is None:
                    ignoradas += 1
                    continue

                ja_existe = Mensalidade.objects.filter(
                    aluna=aluna,
                    mes_referencia=mes_referencia
                ).exists()

                if ja_existe:
                    ignoradas += 1
                    continue

                # Valor manual: o da ficha. Valor calculado: o cálculo do mês (campanhas valem só no período).
                valor_do_mes = precos_servico.valor_para_cobrar(aluna, mes_referencia)

                if valor_do_mes is None:
                    ignoradas += 1
                    continue

                ultimo_dia_mes = monthrange(mes_referencia.year, mes_referencia.month)[1]
                dia_vencimento = min(aluna.dia_vencimento or 10, ultimo_dia_mes)

                data_vencimento = ajustar_para_dia_util(date(
                    mes_referencia.year,
                    mes_referencia.month,
                    dia_vencimento
                ))

                Mensalidade.objects.create(
                    aluna=aluna,
                    responsavel=pagador,
                    mes_referencia=mes_referencia,
                    valor=valor_do_mes,
                    data_vencimento=data_vencimento,
                    status='pendente'
                )

                criadas += 1
                self.stdout.write(
                    self.style.SUCCESS(
                        f'Criada: {aluna.nome} - {mes_referencia.strftime("%m/%Y")} - vencimento {data_vencimento.strftime("%d/%m/%Y")}'
                    )
                )

            except IntegrityError:
                ignoradas += 1
            except Exception as e:
                erros += 1
                self.stdout.write(self.style.ERROR(f'Erro: {aluna.nome}: {e}'))

        self.stdout.write('')
        self.stdout.write(self.style.SUCCESS(f'Criadas: {criadas}'))
        self.stdout.write(self.style.WARNING(f'Ignoradas: {ignoradas}'))
        self.stdout.write(self.style.ERROR(f'Erros: {erros}'))