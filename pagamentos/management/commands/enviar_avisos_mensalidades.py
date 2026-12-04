from datetime import date, timedelta
from django.conf import settings
from django.core.management.base import BaseCommand
from pagamentos.cobranca import agrupar
from pagamentos.link_pagamento import url_pagamento
from pagamentos.models import Mensalidade
from pagamentos.services_whatsapp import enviar_whatsapp_template


REGRA_ATRASO = {
    1: 'atraso_1',
    3: 'atraso_3',
    7: 'atraso_7',
    15: 'atraso_15',
    30: 'atraso_30',
}


class Command(BaseCommand):
    help = 'Envia avisos automáticos de vencimento e atraso de mensalidades via WhatsApp'

    def handle(self, *args, **options):
        hoje = date.today()
        amanha = hoje + timedelta(days=1)

        enviados = 0
        erros = 0

        mensalidades_amanha = Mensalidade.objects.filter(
            data_vencimento=amanha,
            data_pagamento__isnull=True
        ).exclude(status='cancelado').exclude(
            ultimo_aviso_enviado='vencimento_amanha',
            data_ultimo_aviso=hoje
        ).select_related('aluna', 'responsavel__perfil')

        # Filhas (e mãe aluna) do mesmo login, mês e vencimento recebem UM aviso só.
        for m in agrupar(mensalidades_amanha):
            if self._enviar_vencimento(m, 'aviso_vencimento_amanha', 'vencimento_amanha'):
                enviados += 1
            else:
                erros += 1

        mensalidades_hoje = Mensalidade.objects.filter(
            data_vencimento=hoje,
            data_pagamento__isnull=True
        ).exclude(status='cancelado').exclude(
            ultimo_aviso_enviado='vencimento_hoje',
            data_ultimo_aviso=hoje
        ).select_related('aluna', 'responsavel__perfil')

        for m in agrupar(mensalidades_hoje):
            if self._enviar_vencimento(m, 'aviso_vencimento_hoje', 'vencimento_hoje'):
                enviados += 1
            else:
                erros += 1

        mensalidades_atrasadas = Mensalidade.objects.filter(
            data_vencimento__lt=hoje,
            data_pagamento__isnull=True
        ).exclude(status='cancelado').select_related('aluna', 'responsavel__perfil')

        for m in agrupar(mensalidades_atrasadas):
            dias = m.dias_atraso

            if dias in REGRA_ATRASO:
                codigo = REGRA_ATRASO[dias]

                if all(i.ultimo_aviso_enviado == codigo and i.data_ultimo_aviso == hoje for i in m.itens):
                    continue

                if self._enviar_atraso(m, codigo):
                    enviados += 1
                else:
                    erros += 1

        self.stdout.write(f'Avisos enviados: {enviados} | Erros: {erros}')

    def _disparar(self, numero, nome_template, parametros, cobranca):
        """
        Envia o aviso. Com WHATSAPP_AVISOS_COM_LINK ligado, usa o template "<nome>_link", que
        leva como último parâmetro o link da página de pagamento (Pix, sem login). Se esse
        template não existir/não for aprovado ou o link não puder ser gerado, o aviso de
        sempre é enviado, para ninguém ficar sem aviso.
        """
        if settings.WHATSAPP_AVISOS_COM_LINK:
            try:
                link = url_pagamento(cobranca.principal)
            except Exception:
                link = ''

            if link:
                resultado = enviar_whatsapp_template(numero, f'{nome_template}_link', list(parametros) + [link])

                if resultado[0] == 200:
                    return resultado

        return enviar_whatsapp_template(numero, nome_template, parametros)

    def _telefone_valido(self, mensalidade):
        responsavel = mensalidade.responsavel

        if not responsavel or not hasattr(responsavel, 'perfil'):
            return None

        telefone = responsavel.perfil.telefone

        if not telefone:
            return None

        numero = ''.join(filter(str.isdigit, telefone))
        if not numero.startswith('55'):
            numero = '55' + numero

        return numero

    def _enviar_vencimento(self, mensalidade, nome_template, codigo_aviso):
        numero = self._telefone_valido(mensalidade)
        if not numero:
            return False

        nome_responsavel = mensalidade.responsavel.get_full_name() or mensalidade.responsavel.username

        # Ordem dos parâ�ıetros conforme template aprovado na Meta:
        # {{1}} nome do responsável
        # {{2}} data de vencimento
        # {{3}} mês/ano de referência
        # {{4}} nome da aluna
        # {{5}} valor
        parametros = [
            nome_responsavel,
            mensalidade.data_vencimento.strftime('%d/%m/%Y'),
            mensalidade.mes_referencia.strftime('%m/%Y'),
            mensalidade.nomes_alunas,
            f'{mensalidade.valor:.2f}'.replace('.', ','),
        ]

        status, _ = self._disparar(numero, nome_template, parametros, mensalidade)

        if status == 200:
            for item in mensalidade.itens:
                item.ultimo_aviso_enviado = codigo_aviso
                item.data_ultimo_aviso = date.today()
                item.save(update_fields=['ultimo_aviso_enviado', 'data_ultimo_aviso'])
            return True

        return False

    def _enviar_atraso(self, mensalidade, codigo_aviso):
        numero = self._telefone_valido(mensalidade)
        if not numero:
            return False

        nome_responsavel = mensalidade.responsavel.get_full_name() or mensalidade.responsavel.username

        # Ordem dos parâıımetros conforme template aprovado na Meta (verifique no WhatsApp Manager):
        # {{1}} nome do responsável
        # {{2}} mês/ano de referência
        # {{3}} nome da aluna
        # {{4}} dias de atraso
        # {{5}} data de vencimento
        # {{6}} valor atualizado
        parametros = [
            nome_responsavel,
            mensalidade.mes_referencia.strftime('%m/%Y'),
            mensalidade.nomes_alunas,
            str(mensalidade.dias_atraso),
            mensalidade.data_vencimento.strftime('%d/%m/%Y'),
            f'{mensalidade.valor_atualizado:.2f}'.replace('.', ','),
        ]

        status, _ = self._disparar(numero, 'aviso_atraso', parametros, mensalidade)

        if status == 200:
            for item in mensalidade.itens:
                item.ultimo_aviso_enviado = codigo_aviso
                item.data_ultimo_aviso = date.today()
                item.save(update_fields=['ultimo_aviso_enviado', 'data_ultimo_aviso'])
            return True

        return False