from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name='SolicitudRecuperacion',
            fields=[
                (
                    'id',
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name='ID',
                    ),
                ),
                ('username', models.CharField(max_length=50)),
                ('tipo_documento', models.CharField(max_length=50)),
                ('numero_documento', models.CharField(max_length=10)),
                ('nombres', models.CharField(max_length=100)),
                ('apellidos', models.CharField(max_length=100)),
                ('apartamento', models.CharField(max_length=80)),
                ('apartamento_id', models.PositiveBigIntegerField()),
                ('correo', models.EmailField(max_length=100)),
                (
                    'usuario_id',
                    models.PositiveBigIntegerField(blank=True, null=True),
                ),
                ('fecha_solicitud', models.DateTimeField(auto_now_add=True)),
                (
                    'contrasena_expira',
                    models.DateTimeField(blank=True, null=True),
                ),
                ('completada_en', models.DateTimeField(blank=True, null=True)),
            ],
            options={
                'verbose_name': 'solicitud de recuperación',
                'verbose_name_plural': 'solicitudes de recuperación',
                'db_table': 'recuperacion_solicitud',
                'ordering': ['-fecha_solicitud'],
            },
        ),
    ]
