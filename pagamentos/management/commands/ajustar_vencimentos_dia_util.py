from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from core.feriados import calculadora_da_escola
from core.models import ConfiguracaoEscola
from pagamentos.models import Mensalidade


class Command(BaseCommand):
    help = (
        'Move para o próximo dia útil o vencimento das mensalidades em aberto e ainda não vencidas. '
        'Sem --aplicar, apenas mostra o que mudaria.'
    )

    def add_arguments(self, parser):
        parser.add_argument('--aplicar', action='store_true', help='Grava as novas datas.')

    @transaction.atomic
    def handle(self, *args, **options):
        if not ConfiguracaoEscola.obter().cidade_ibge:
            self.stdout.write(self.style.WARNING(
                'Atenção: cidade não configurada. Só fins de semana e feriados nacionais serão considerados.'
            ))

        ajustar = calculadora_da_escola()
        abertas = Mensalidade.objects.filter(
            data_pagamento__isnull=True,
            status__in=['pendente', 'atrasado'],
            data_vencimento__gte=timezone.localdate(),
        ).select_related('aluna').order_by('data_vencimento', 'aluna__nome')

        total = 0
        for mensalidade in abertas:
            nova = ajustar(mensalidade.data_vencimento)
            if nova == mensalidade.data_vencimento:
                continue

            total += 1
            self.stdout.write(
                f'{mensalidade.aluna.nome} ({mensalidade.mes_referencia:%m/%Y}): '
                f'{mensalidade.data_vencimento:%d/%m/%Y} -> {nova:%d/%m/%Y}'
            )
            if options['aplicar']:
                mensalidade.data_vencimento = nova
                mensalidade.save(update_fields=['data_vencimento', 'status', 'atualizado_em'])

        if options['aplicar']:
            self.stdout.write(self.style.SUCCESS(f'{total} mensalidade(s) atualizada(s).'))
        else:
            self.stdout.write(f'{total} mensalidade(s) mudariam. Nada foi gravado; use --aplicar para gravar.')
