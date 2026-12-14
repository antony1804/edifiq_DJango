-- =====================================================================
-- EDIFIQ - Base de datos completa (MySQL 8.4)
-- Esquema final + datos iniciales de prueba.
-- ADVERTENCIA: borra y vuelve a crear la base `edifiq`. Haz un respaldo antes
-- si tienes datos que quieras conservar.
-- Ejecutar el archivo COMPLETO (Workbench: icono del rayo).
-- =====================================================================
SET NAMES utf8mb4;
DROP DATABASE IF EXISTS edifiq;
CREATE DATABASE edifiq CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE edifiq;

-- ---------------------------------------------------------------------
-- CATALOGOS
-- ---------------------------------------------------------------------
CREATE TABLE tipo_documento(
    id_tipo_documento INT AUTO_INCREMENT,
    nombre VARCHAR(50) NOT NULL,
    abreviatura VARCHAR(10) NOT NULL,
    PRIMARY KEY(id_tipo_documento)
);
INSERT INTO tipo_documento(nombre,abreviatura) VALUES
('Cédula de Ciudadanía','CC'),('Tarjeta de Identidad','TI'),('Cédula de Extranjería','CE'),
('Pasaporte','PA'),('NIT','NIT');

CREATE TABLE tipo_residente(
    id_tipo_residente INT AUTO_INCREMENT,
    nombre VARCHAR(50) NOT NULL,
    PRIMARY KEY(id_tipo_residente)
);
INSERT INTO tipo_residente(nombre) VALUES ('Propietario'),('Arrendatario'),('Familiar');

CREATE TABLE tipo_visita(
    id_tipo_visita INT AUTO_INCREMENT,
    nombre VARCHAR(50) NOT NULL,
    PRIMARY KEY(id_tipo_visita)
);
INSERT INTO tipo_visita(nombre) VALUES ('Visitante'),('Familiar'),('Domiciliario'),('Proveedor'),('Técnico');

CREATE TABLE tipo_servicio(
    id_tipo_servicio INT AUTO_INCREMENT,
    nombre VARCHAR(50) NOT NULL,
    PRIMARY KEY(id_tipo_servicio)
);
INSERT INTO tipo_servicio(nombre) VALUES ('Administración'),('Agua'),('Luz'),('Gas'),('Internet');

CREATE TABLE estado_usuario(
    id_estado_usuario INT AUTO_INCREMENT,
    nombre VARCHAR(30) NOT NULL,
    PRIMARY KEY(id_estado_usuario)
);
INSERT INTO estado_usuario(nombre) VALUES ('Activo'),('Inactivo'),('Pendiente de validación');

CREATE TABLE estado_visita(
    id_estado_visita INT AUTO_INCREMENT,
    nombre VARCHAR(30) NOT NULL,
    PRIMARY KEY(id_estado_visita)
);
INSERT INTO estado_visita(nombre) VALUES ('Pendiente'),('Ingresó'),('Finalizada'),('Cancelada');

CREATE TABLE estado_paquete(
    id_estado_paquete INT AUTO_INCREMENT,
    nombre VARCHAR(30) NOT NULL,
    PRIMARY KEY(id_estado_paquete)
);
INSERT INTO estado_paquete(nombre) VALUES ('Recibido'),('Entregado');

CREATE TABLE estado_recibo(
    id_estado_recibo INT AUTO_INCREMENT,
    nombre VARCHAR(30) NOT NULL,
    PRIMARY KEY(id_estado_recibo)
);
INSERT INTO estado_recibo(nombre) VALUES ('Pendiente'),('Pagado'),('Pendiente por revisar');

CREATE TABLE estado_reserva(
    id_estado_reserva INT AUTO_INCREMENT,
    nombre VARCHAR(30) NOT NULL,
    PRIMARY KEY(id_estado_reserva)
);
INSERT INTO estado_reserva(nombre) VALUES ('Pendiente'),('Aprobada'),('Cancelada');

CREATE TABLE rol(
    id_rol INT AUTO_INCREMENT,
    nombre VARCHAR(30) NOT NULL,
    PRIMARY KEY(id_rol)
);
INSERT INTO rol(nombre) VALUES ('Administrador'),('Vigilante'),('Residente');

CREATE TABLE permiso(
    id_permiso INT AUTO_INCREMENT,
    nombre VARCHAR(100) NOT NULL,
    descripcion VARCHAR(255),
    PRIMARY KEY(id_permiso)
);

CREATE TABLE rol_permiso(
    id_rol INT NOT NULL,
    id_permiso INT NOT NULL,
    PRIMARY KEY(id_rol,id_permiso),
    FOREIGN KEY(id_rol) REFERENCES rol(id_rol),
    FOREIGN KEY(id_permiso) REFERENCES permiso(id_permiso)
);

-- ---------------------------------------------------------------------
-- TORRES Y APARTAMENTOS
-- ---------------------------------------------------------------------
CREATE TABLE torre(
    id_torre INT AUTO_INCREMENT,
    nombre_torre VARCHAR(20) NOT NULL,
    fecha_creacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY(id_torre),
    UNIQUE KEY uk_torre_nombre(nombre_torre)
);

CREATE TABLE apartamento(
    id_apartamento INT AUTO_INCREMENT,
    numero_apartamento VARCHAR(10) NOT NULL,
    piso INT NOT NULL,
    activo BOOLEAN DEFAULT TRUE,
    fecha_creacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_actualizacion DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    id_torre INT NOT NULL,
    PRIMARY KEY(id_apartamento),
    UNIQUE KEY uk_apartamento_torre_numero(id_torre, numero_apartamento),
    FOREIGN KEY(id_torre) REFERENCES torre(id_torre)
);

-- ---------------------------------------------------------------------
-- PERSONAS, VINCULOS Y USUARIOS
-- ---------------------------------------------------------------------
CREATE TABLE persona(
    id_persona INT AUTO_INCREMENT,
    id_tipo_documento INT NOT NULL,
    numero_documento VARCHAR(20) NOT NULL,
    nombres VARCHAR(100) NOT NULL,
    apellidos VARCHAR(100) NOT NULL,
    telefono VARCHAR(20),
    correo VARCHAR(100),
    activo BOOLEAN DEFAULT TRUE,
    fecha_creacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_actualizacion DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY(id_persona),
    UNIQUE(id_tipo_documento, numero_documento),
    FOREIGN KEY(id_tipo_documento) REFERENCES tipo_documento(id_tipo_documento)
);

CREATE TABLE apartamento_persona(
    id_apartamento INT NOT NULL,
    id_persona INT NOT NULL,
    id_tipo_residente INT NOT NULL,
    fecha_ingreso DATE NOT NULL,
    fecha_salida DATE,
    PRIMARY KEY(id_apartamento, id_persona),
    FOREIGN KEY(id_apartamento) REFERENCES apartamento(id_apartamento),
    FOREIGN KEY(id_persona) REFERENCES persona(id_persona),
    FOREIGN KEY(id_tipo_residente) REFERENCES tipo_residente(id_tipo_residente)
);

CREATE TABLE usuario(
    id_usuario INT AUTO_INCREMENT,
    username VARCHAR(50) NOT NULL,
    password VARCHAR(255) NOT NULL,
    id_estado_usuario INT NOT NULL DEFAULT 1,
    id_persona INT NOT NULL,
    id_rol INT NOT NULL,
    fecha_creacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_actualizacion DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY(id_usuario),
    UNIQUE(username),
    UNIQUE KEY uk_usuario_persona(id_persona),
    FOREIGN KEY(id_persona) REFERENCES persona(id_persona),
    FOREIGN KEY(id_rol) REFERENCES rol(id_rol),
    FOREIGN KEY(id_estado_usuario) REFERENCES estado_usuario(id_estado_usuario)
);

-- ---------------------------------------------------------------------
-- VISITAS, PAQUETES, RECIBOS
-- ---------------------------------------------------------------------
CREATE TABLE visita(
    id_visita INT AUTO_INCREMENT,
    id_tipo_visita INT NOT NULL,
    id_tipo_documento INT NOT NULL,
    nombre_visitante VARCHAR(100) NOT NULL,
    documento_visitante VARCHAR(30) NOT NULL,
    motivo_visita VARCHAR(150),
    fecha_ingreso DATETIME NOT NULL,
    fecha_salida DATETIME,
    id_estado_visita INT NOT NULL DEFAULT 1,
    autorizada BOOLEAN NOT NULL DEFAULT FALSE,
    id_apartamento INT NOT NULL,
    fecha_creacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_actualizacion DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY(id_visita),
    FOREIGN KEY(id_tipo_visita) REFERENCES tipo_visita(id_tipo_visita),
    FOREIGN KEY(id_tipo_documento) REFERENCES tipo_documento(id_tipo_documento),
    FOREIGN KEY(id_estado_visita) REFERENCES estado_visita(id_estado_visita),
    FOREIGN KEY(id_apartamento) REFERENCES apartamento(id_apartamento)
);

CREATE TABLE paquete(
    id_paquete INT AUTO_INCREMENT,
    descripcion VARCHAR(255) NOT NULL,
    remitente VARCHAR(100) NOT NULL,
    fecha_recepcion DATETIME NOT NULL,
    fecha_entrega DATETIME,
    id_estado_paquete INT NOT NULL DEFAULT 1,
    id_apartamento INT NOT NULL,
    id_persona INT NULL,              -- A quién se entregó (residente del apartamento)
    fecha_creacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_actualizacion DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY(id_paquete),
    FOREIGN KEY(id_estado_paquete) REFERENCES estado_paquete(id_estado_paquete),
    FOREIGN KEY(id_apartamento) REFERENCES apartamento(id_apartamento),
    FOREIGN KEY(id_persona) REFERENCES persona(id_persona)
);

CREATE TABLE recibo(
    id_recibo INT AUTO_INCREMENT,
    id_tipo_servicio INT NOT NULL,
    periodo VARCHAR(20) NOT NULL,
    valor DECIMAL(12,2) NULL,
    fecha_emision DATE NOT NULL,
    fecha_vencimiento DATE NULL,
    id_estado_recibo INT NOT NULL DEFAULT 1,
    id_apartamento INT NOT NULL,
    fecha_creacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_actualizacion DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    comprobante VARCHAR(255) NULL,
    fecha_pago DATE NULL,
    PRIMARY KEY(id_recibo),
    FOREIGN KEY(id_tipo_servicio) REFERENCES tipo_servicio(id_tipo_servicio),
    FOREIGN KEY(id_estado_recibo) REFERENCES estado_recibo(id_estado_recibo),
    FOREIGN KEY(id_apartamento) REFERENCES apartamento(id_apartamento)
);

-- ---------------------------------------------------------------------
-- ZONAS COMUNES Y RESERVAS
-- ---------------------------------------------------------------------
CREATE TABLE zona_comun(
    id_zona INT AUTO_INCREMENT,
    nombre VARCHAR(50) NOT NULL,
    descripcion VARCHAR(200) NOT NULL,
    PRIMARY KEY(id_zona)
);

CREATE TABLE reserva_zona(
    id_reserva INT AUTO_INCREMENT,
    fecha_reserva DATE NOT NULL,
    hora_inicio TIME NOT NULL,
    hora_fin TIME NOT NULL,
    cantidad_invitados INT,
    id_estado_reserva INT NOT NULL DEFAULT 1,
    id_zona INT NOT NULL,
    id_apartamento INT NOT NULL,
    fecha_creacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_actualizacion DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY(id_reserva),
    INDEX idx_reserva_disponibilidad(id_zona, fecha_reserva, hora_inicio, hora_fin, id_estado_reserva),
    FOREIGN KEY(id_estado_reserva) REFERENCES estado_reserva(id_estado_reserva),
    FOREIGN KEY(id_zona) REFERENCES zona_comun(id_zona),
    FOREIGN KEY(id_apartamento) REFERENCES apartamento(id_apartamento)
);

-- ---------------------------------------------------------------------
-- NOTIFICACIONES, HISTORIAL Y RECUPERACION DE CONTRASEÑA
-- ---------------------------------------------------------------------
CREATE TABLE notificacion(
    id_notificacion INT AUTO_INCREMENT,
    titulo VARCHAR(100) NOT NULL,
    mensaje TEXT NOT NULL,
    leida BOOLEAN DEFAULT FALSE,
    fecha DATETIME DEFAULT CURRENT_TIMESTAMP,
    id_usuario INT NOT NULL,
    PRIMARY KEY(id_notificacion),
    FOREIGN KEY(id_usuario) REFERENCES usuario(id_usuario)
);

CREATE TABLE historial(
    id_historial INT AUTO_INCREMENT,
    accion VARCHAR(50) NOT NULL,
    tabla_afectada VARCHAR(50) NOT NULL,
    id_registro INT NOT NULL,
    valor_anterior LONGTEXT,
    valor_nuevo LONGTEXT,
    descripcion TEXT,
    ip_usuario VARCHAR(50),
    fecha DATETIME DEFAULT CURRENT_TIMESTAMP,
    id_usuario INT NOT NULL,
    PRIMARY KEY(id_historial),
    FOREIGN KEY(id_usuario) REFERENCES usuario(id_usuario)
);

CREATE TABLE recuperacion_solicitud(
    id BIGINT NOT NULL AUTO_INCREMENT,
    username VARCHAR(50) NOT NULL,
    tipo_documento VARCHAR(50) NOT NULL,
    numero_documento VARCHAR(10) NOT NULL,
    nombres VARCHAR(100) NOT NULL,
    apellidos VARCHAR(100) NOT NULL,
    apartamento VARCHAR(80) NOT NULL,
    apartamento_id BIGINT UNSIGNED NOT NULL,
    correo VARCHAR(100) NOT NULL,
    usuario_id BIGINT UNSIGNED NULL,
    fecha_solicitud DATETIME(6) NOT NULL,
    contrasena_expira DATETIME(6) NULL,
    completada_en DATETIME(6) NULL,
    PRIMARY KEY(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- =====================================================================
-- DATOS INICIALES
-- =====================================================================

-- Dos torres, cada una con 5 pisos x 4 apartamentos (101-104 ... 501-504)
INSERT INTO torre (id_torre, nombre_torre) VALUES (1,'A'),(2,'B');

INSERT INTO apartamento (id_apartamento, numero_apartamento, piso, id_torre) VALUES
(1,'101',1,1),
(2,'102',1,1),
(3,'103',1,1),
(4,'104',1,1),
(5,'201',2,1),
(6,'202',2,1),
(7,'203',2,1),
(8,'204',2,1),
(9,'301',3,1),
(10,'302',3,1),
(11,'303',3,1),
(12,'304',3,1),
(13,'401',4,1),
(14,'402',4,1),
(15,'403',4,1),
(16,'404',4,1),
(17,'501',5,1),
(18,'502',5,1),
(19,'503',5,1),
(20,'504',5,1),
(21,'101',1,2),
(22,'102',1,2),
(23,'103',1,2),
(24,'104',1,2),
(25,'201',2,2),
(26,'202',2,2),
(27,'203',2,2),
(28,'204',2,2),
(29,'301',3,2),
(30,'302',3,2),
(31,'303',3,2),
(32,'304',3,2),
(33,'401',4,2),
(34,'402',4,2),
(35,'403',4,2),
(36,'404',4,2),
(37,'501',5,2),
(38,'502',5,2),
(39,'503',5,2),
(40,'504',5,2);

-- Zonas comunes de ejemplo (para poder probar reservas)
INSERT INTO zona_comun (nombre, descripcion) VALUES
('Salón social','Salón para reuniones y eventos'),
('Zona BBQ','Zona de asados con parrilla'),
('Gimnasio','Gimnasio comunitario');

-- Personas: 1 administrador, 1 vigilante y 2 residentes (documento tipo CC)
INSERT INTO persona (id_persona, id_tipo_documento, numero_documento, nombres, apellidos, telefono, correo, activo) VALUES
(1,1,'1000000001','Administrador','Sistema','3000000001',NULL,1),
(2,1,'1000000002','Vigilante','Portería','3000000002',NULL,1),
(3,1,'1000000003','Antony','Mercado','3000000003','antonymercadobet53@gmail.com',1),
(4,1,'1000000004','Tony','Mercado','3000000004','antonymercadobet56@gmail.com',1);

-- Usuarios (contraseña de todos: 12345678, guardada como hash PBKDF2 de Django)
-- Roles: 1 Administrador, 2 Vigilante, 3 Residente. Estado 1 = Activo.
INSERT INTO usuario (id_usuario, username, password, id_estado_usuario, id_persona, id_rol) VALUES
(1,'admin','pbkdf2_sha256$1500000$8JPkpSqBkxaJ7Opt9EqZVH$fT1cW/XekKvRNPZfEqTBpc3tnDrVOSampG5PTeQMXME=',1,1,1),
(2,'vigilante','pbkdf2_sha256$1500000$PXpOlsa8ACidwxknroJNUD$bkEQB8vpdot0FxBuJe3oZ1s1axoo2Oim1F75om074vM=',1,2,2),
(3,'antony','pbkdf2_sha256$1500000$4ZQFTBAQDk21RTBqw3Lcty$4rXkwAZ3SCQYY8gy0OKjIrWs/h9UE3U0s44VvhFDgBA=',1,3,3),
(4,'tony','pbkdf2_sha256$1500000$Zh666N6PsCPFrApRlWPrWo$Ub8L4HvzpFgCj2AgeDrG2qV+iteUxLc1w78f9u/UNRM=',1,4,3);

-- Vínculos residente-apartamento: antony es propietario de A-101; tony es arrendatario de B-101
INSERT INTO apartamento_persona (id_apartamento, id_persona, id_tipo_residente, fecha_ingreso, fecha_salida) VALUES
(1,3,1,CURDATE(),NULL),
(21,4,2,CURDATE(),NULL);

-- =====================================================================
-- COMPROBACION RAPIDA (debe mostrar 2 torres, 40 apartamentos, 4 usuarios, 2 vínculos)
-- =====================================================================
SELECT
  (SELECT COUNT(*) FROM torre) AS torres,
  (SELECT COUNT(*) FROM apartamento) AS apartamentos,
  (SELECT COUNT(*) FROM usuario) AS usuarios,
  (SELECT COUNT(*) FROM apartamento_persona) AS vinculos;

SELECT u.username, r.nombre AS rol, e.nombre AS estado, p.correo
FROM usuario u
JOIN rol r ON r.id_rol = u.id_rol
JOIN estado_usuario e ON e.id_estado_usuario = u.id_estado_usuario
JOIN persona p ON p.id_persona = u.id_persona
ORDER BY u.id_usuario;