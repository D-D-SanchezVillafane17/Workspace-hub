"""Edición de archivo de la Gaceta: piezas atemporales usadas sin conexión.

No son noticias de actualidad: son notas de divulgación escritas para el
campamento, y la interfaz las presenta como «edición de archivo».
"""
from __future__ import annotations

ARCHIVE_SOURCE = "Archivo de la Gaceta"

FALLBACK: dict[str, list[dict]] = {
    "ciberseguridad": [
        {"title": "Cuaderno de guardia: por qué activar la verificación en dos pasos",
         "summary": "Una contraseña filtrada deja de ser suficiente si cada inicio de sesión pide un segundo factor. Las apps autenticadoras y las llaves físicas resisten mejor el phishing que los códigos por SMS.",
         "link": "https://www.cisa.gov/secure-our-world"},
        {"title": "Frases de paso: largas, raras y únicas",
         "summary": "La longitud pesa más que los símbolos. Un gestor de contraseñas permite usar una frase distinta en cada servicio sin memorizarlas todas.",
         "link": "https://pages.nist.gov/800-63-4/"},
        {"title": "Actualizar también es defenderse",
         "summary": "Muchas intrusiones aprovechan fallos ya corregidos. Mantener sistema, navegador y librerías al día cierra puertas conocidas.",
         "link": "https://owasp.org/www-project-top-ten/"},
        {"title": "Copias de seguridad 3-2-1 para la cabaña digital",
         "summary": "Tres copias, en dos soportes distintos y una fuera de casa: la receta clásica contra el ransomware y los discos que fallan.",
         "link": "https://www.cisa.gov/stopransomware"},
    ],
    "ciencia": [
        {"title": "Cómo leer un estudio sin perderse en el bosque",
         "summary": "Tamaño de muestra, grupo de control y revisión por pares: tres señales para distinguir un hallazgo sólido de un titular apresurado.",
         "link": "https://www.nature.com/"},
        {"title": "Guía de campo para observar el cielo nocturno",
         "summary": "Lejos de la ciudad y con 20 minutos de adaptación a la oscuridad, a simple vista se distinguen la Vía Láctea, planetas brillantes y estaciones espaciales.",
         "link": "https://science.nasa.gov/skywatching/"},
        {"title": "El método científico alrededor de la fogata",
         "summary": "Observar, preguntar, proponer una hipótesis y ponerla a prueba: el mismo ciclo sirve para un laboratorio y para averiguar por qué no prende la leña húmeda.",
         "link": "https://undsci.berkeley.edu/"},
    ],
    "actualidad": [
        {"title": "Leer las noticias con lupa",
         "summary": "Contrasta la fuente, busca la fecha original y desconfía de los titulares que buscan enojarte: tres hábitos para informarse mejor.",
         "link": "https://www.unesco.org/es/media-information-literacy"},
        {"title": "Cómo funciona la separación de poderes",
         "summary": "Ejecutivo, Legislativo y Judicial se controlan mutuamente para evitar la concentración del poder. Repaso de bolsillo para entender la política diaria.",
         "link": "https://www.un.org/es/"},
        {"title": "Datos abiertos: la información pública también es tuya",
         "summary": "Muchos gobiernos publican presupuestos, contratos y estadísticas en portales de datos abiertos que cualquiera puede consultar.",
         "link": "https://www.gob.pe/datosabiertos"},
    ],
}
