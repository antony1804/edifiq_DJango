from django.db import models
from django.utils import timezone


class SolicitudRecuperacion(models.Model):
    username = models.CharField(max_length=50)
    tipo_documento = models.CharField(max_length=50)
    numero_documento = models.CharField(max_length=10)
    nombres = models.CharField(max_length=100)
    apellidos = models.CharField(max_length=100)
    apartamento = models.CharField(max_length=80)
    apartamento_id = models.PositiveBigIntegerField()
    correo = models.EmailField(max_length=100)
    usuario_id = models.PositiveBigIntegerField(null=True, blank=True)
    fecha_solicitud = models.DateTimeField(auto_now_add=True)
    contrasena_expira = models.DateTimeField(null=True, blank=True)
    completada_en = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'recuperacion_solicitud'
        ordering = ['-fecha_solicitud']
        verbose_name = 'solicitud de recuperación'
        verbose_name_plural = 'solicitudes de recuperación'

    @property
    def estado(self):
        if self.completada_en:
            return 'Completada'
        if self.usuario_id is None:
            return 'Datos por verificar'
        if self.contrasena_expira is None:
            return 'Pendiente'
        if timezone.now() >= self.contrasena_expira:
            return 'Vencida'
        return 'Contraseña enviada'

    def __str__(self):
        return f'{self.username} - {self.fecha_solicitud:%Y-%m-%d %H:%M}'
