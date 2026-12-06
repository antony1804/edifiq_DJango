from apps.core.pruebas.base import BasePruebasResidenciales
from django.utils import timezone
from apps.core.models import EstadoPaquete, Rol, Usuario
from apps.core.seguridad.autenticacion_esquema import set_schema_password
from apps.personas.models import Persona
from apps.residentes.models import Apartamento


class PaquetesTests(BasePruebasResidenciales):
    def test_paquetes_admin_y_vigilante_solo_permiten_apartamentos_asignados(self):

        apartamento_sin_residentes = Apartamento.objects.create(

            torre=self.a1.torre,

            numero_apartamento='998',

            piso=1,

        )

        estado_recibido = EstadoPaquete.objects.create(nombre='Recibido')

        persona_vigilante = Persona.objects.create(

            tipo_documento=self.tipo_doc,

            numero_documento='100000095',

            nombres='Vigilante',

            apellidos='Paquetes',

        )

        vigilante = Usuario.objects.create(

            username='vigilante_paquetes_test',

            password=set_schema_password('prueba-segura-123'),

            estado_usuario=self.estado_activo,

            persona=persona_vigilante,

            rol=Rol.objects.create(nombre='Vigilante'),

        )

        datos = {

            'modal': '1',

            'descripcion': 'Paquete de prueba',

            'remitente': 'Mensajería',

            'apartamento': str(apartamento_sin_residentes.pk),

            'estado_paquete': str(estado_recibido.pk),

            'fecha_recepcion': timezone.localtime(

                timezone.now()

            ).strftime('%Y-%m-%dT%H:%M'),

        }



        for usuario, prefijo in (

            (self.admin_user, '/administrador'),

            (vigilante, '/vigilante'),

        ):

            self.login_schema_user(usuario)

            url = f'{prefijo}/modulo/paquetes/nuevo/?modal=1'

            listing = self.client.get(url)

            self.assertEqual(listing.status_code, 200)

            apartamentos = listing.context['form'].fields['apartamento'].queryset

            self.assertEqual(

                set(apartamentos.values_list('pk', flat=True)),

                {self.a1.pk, self.a2.pk},

            )



            response = self.client.post(url, datos)

            self.assertEqual(response.status_code, 400)

            self.assertIn('apartamento', response.context['form'].errors)
