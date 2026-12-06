from django.test import TestCase
from datetime import date, timedelta
from django.conf import settings
from django.utils import timezone
from apps.core.models import EstadoReserva, EstadoVisita, EstadoUsuario, Rol, TipoDocumento, TipoResidente, TipoVisita, Usuario
from apps.core.seguridad.autenticacion_esquema import set_schema_password
from apps.personas.models import Persona
from apps.residentes.models import Apartamento, ApartamentoPersona, Torre
from apps.reservas.models import ZonaComun
from apps.visitas.models import Visita


class BasePruebasResidenciales(TestCase):
    def login_schema_user(self, usuario):

        session = self.client.session

        session['_schema_user_id'] = usuario.pk

        session.save()

        self.client.cookies[settings.SESSION_COOKIE_NAME] = session.session_key

    def crear_visita(self, *, autorizada=False):

        return Visita.objects.create(

            tipo_visita=self.tipo_visita,

            tipo_documento=self.tipo_doc,

            nombre_visitante='Visitante de prueba',

            documento_visitante='12345678',

            motivo_visita='Prueba funcional',

            fecha_ingreso=timezone.now() - timedelta(days=1),

            estado_visita=self.estado_visita_pendiente,

            autorizada=autorizada,

            apartamento=self.a1,

        )

    def setUp(self):

        self.tipo_doc = TipoDocumento.objects.create(nombre='CC', abreviatura='CC')

        self.estado_activo = EstadoUsuario.objects.create(nombre='Activo')

        self.rol_admin = Rol.objects.create(nombre='Administrador')

        self.rol_residente = Rol.objects.create(nombre='Residente')

        self.tipo_prop = TipoResidente.objects.create(nombre='Propietario')

        self.tipo_arr = TipoResidente.objects.create(nombre='Arrendatario')

        self.tipo_fam = TipoResidente.objects.create(nombre='Familiar')

        self.tipo_visita = TipoVisita.objects.create(nombre='Visitante')

        self.estado_visita_pendiente = EstadoVisita.objects.create(nombre='Pendiente')

        self.estado_visita_finalizada = EstadoVisita.objects.create(nombre='Finalizada')

        self.estado_visita_cancelada = EstadoVisita.objects.create(nombre='Cancelada')

        self.estado_reserva_pendiente = EstadoReserva.objects.create(nombre='Pendiente')

        self.estado_reserva_aprobada = EstadoReserva.objects.create(nombre='Aprobada')

        self.estado_reserva_cancelada = EstadoReserva.objects.create(nombre='Cancelada')

        self.zona_comun = ZonaComun.objects.create(nombre='Salón social', descripcion='Zona de prueba')



        torre = Torre.objects.create(nombre_torre='Torre pruebas')

        self.a1 = Apartamento.objects.create(torre=torre, numero_apartamento='101', piso=1)

        self.a2 = Apartamento.objects.create(torre=torre, numero_apartamento='102', piso=1)



        self.propietario = Persona.objects.create(

            tipo_documento=self.tipo_doc, numero_documento='100000001', nombres='Propietario', apellidos='Uno'

        )

        self.arrendatario = Persona.objects.create(

            tipo_documento=self.tipo_doc, numero_documento='100000002', nombres='Arrendatario', apellidos='Dos'

        )

        self.familiar = Persona.objects.create(

            tipo_documento=self.tipo_doc, numero_documento='100000003', nombres='Familiar', apellidos='Tres'

        )

        self.admin_persona = Persona.objects.create(

            tipo_documento=self.tipo_doc, numero_documento='100000099', nombres='Admin', apellidos='Sistema'

        )



        self.owner_user = Usuario.objects.create(

            username='propietario_test', password=set_schema_password('prueba-segura-123'),

            estado_usuario=self.estado_activo, persona=self.propietario, rol=self.rol_residente,

        )

        self.tenant_user = Usuario.objects.create(

            username='arrendatario_test', password=set_schema_password('prueba-segura-123'),

            estado_usuario=self.estado_activo, persona=self.arrendatario, rol=self.rol_residente,

        )

        self.admin_user = Usuario.objects.create(

            username='admin_test', password=set_schema_password('prueba-segura-123'),

            estado_usuario=self.estado_activo, persona=self.admin_persona, rol=self.rol_admin,

        )



        ApartamentoPersona.objects.create(persona=self.propietario, apartamento=self.a1, tipo_residente=self.tipo_prop, fecha_ingreso=date(2024, 1, 1))

        ApartamentoPersona.objects.create(persona=self.propietario, apartamento=self.a2, tipo_residente=self.tipo_prop, fecha_ingreso=date(2024, 1, 1))

        ApartamentoPersona.objects.create(persona=self.arrendatario, apartamento=self.a1, tipo_residente=self.tipo_arr, fecha_ingreso=date(2024, 2, 1))

        ApartamentoPersona.objects.create(persona=self.familiar, apartamento=self.a2, tipo_residente=self.tipo_fam, fecha_ingreso=date(2024, 3, 1))
