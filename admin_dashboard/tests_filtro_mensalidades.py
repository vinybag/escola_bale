from datetime import date
from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from pagamentos.models import Mensalidade
from usuarios.models import Aluna


@override_settings(STORAGES={
    'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
})
class FiltroAnoTests(TestCase):
    def setUp(self):
        adm = User.objects.create_user('adm', password='x', is_staff=True)
        aluna = Aluna.objects.create(nome='Ana', ativa=True, responsavel=adm)
        self.hoje = timezone.localdate().replace(day=1)
        self.proximo = date(self.hoje.year + 1, 1, 1)
        self.anterior = date(self.hoje.year - 1, 1, 1)
        for mes in (self.hoje, self.proximo, self.anterior):
            Mensalidade.objects.create(
                aluna=aluna, responsavel=adm, mes_referencia=mes,
                valor=Decimal('100'), data_vencimento=mes.replace(day=15),
            )
        self.client.login(username='adm', password='x')

    def meses(self, **filtros):
        resposta = self.client.get(reverse('admin_dashboard:mensalidades_list'), filtros, secure=True)
        return {m.mes_referencia for m in resposta.context['mensalidades']}

    def test_filtros_de_mes_e_ano(self):
        self.assertEqual(self.meses(), {self.hoje})
        self.assertEqual(self.meses(mes='1', ano=str(self.proximo.year)), {self.proximo})
        self.assertEqual(self.meses(mes='', ano=str(self.anterior.year)), {self.anterior})
        self.assertEqual(self.meses(mes='', ano=''), {self.hoje, self.proximo, self.anterior})
