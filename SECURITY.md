# Política de seguridad

## Versiones soportadas

| Versión | Soporte            |
|---------|--------------------|
| 1.x     | ✅ Activa          |
| < 1.0   | ❌ Sin soporte     |

## Reportar una vulnerabilidad

Si descubres una vulnerabilidad, **no abras un issue público**. Usa la opción
[*Report a vulnerability*](https://github.com/D-D-SanchezVillafane17/Workspace-hub/security/advisories/new)
de GitHub (Security Advisories) e incluye:

- Descripción del problema y su impacto.
- Pasos para reproducirlo.
- Versión o commit afectado.

Se confirmará la recepción en un plazo razonable y se coordinará la divulgación una vez publicada la corrección.

## Medidas de seguridad implementadas

### Contraseñas con bcrypt
Las contraseñas de usuario nunca se almacenan en texto plano. Se derivan con **bcrypt** (sal aleatoria por usuario y factor de coste adaptativo), lo que dificulta ataques de fuerza bruta y tablas *rainbow*.

### Cifrado de datos sensibles con Fernet
Las credenciales de terceros (por ejemplo, contraseñas de correo IMAP) se cifran en reposo con **Fernet** (`cryptography`): AES-128-CBC + HMAC-SHA256, que garantiza confidencialidad e integridad. La clave se guarda fuera del repositorio (archivos `*.key` y `data/` están excluidos en `.gitignore`).

### Sesiones con cookies HttpOnly
La sesión se mantiene mediante una cookie **`HttpOnly`**, inaccesible desde JavaScript, lo que mitiga el robo de sesión por XSS. Se recomienda servir la aplicación tras HTTPS en producción para que la cookie viaje cifrada.

### Aislamiento por `user_id`
Cada registro (notas, eventos, mensajes, configuración de correo, etc.) está asociado a un `user_id` con clave foránea y borrado en cascada. Todas las consultas se filtran por el usuario autenticado, de modo que un usuario no puede leer ni modificar datos de otro.

### Otras medidas
- Parseo de XML/RSS con **defusedxml** para prevenir ataques XXE y *billion laughs*.
- Validación de entradas con **Pydantic**.
- Secretos y bases de datos excluidos del control de versiones.

## Buenas prácticas para despliegue

- Ejecuta siempre detrás de HTTPS.
- Respalda y protege la clave Fernet: si se pierde, los datos cifrados no se pueden recuperar.
- Mantén las dependencias actualizadas (`pip install -U -r requirements.txt`).
