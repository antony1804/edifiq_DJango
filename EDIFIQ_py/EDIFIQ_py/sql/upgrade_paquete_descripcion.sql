-- Ejecutar sobre una base existente para admitir descripciones de paquetes de hasta 255 caracteres.
ALTER TABLE paquete MODIFY descripcion VARCHAR(255) NOT NULL;
