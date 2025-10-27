# Contribuir al proyecto BNC_Integration_Service

Gracias por querer contribuir. Este documento recoge pasos y normas rápidas para facilitar aportes claros y reproducibles.

## Antes de empezar
- Lee el `README.md` para entender el propósito y ejecución básica del proyecto.
- Asegúrate de tener Python 3.8+ y crear un entorno virtual:

  ```bash
  python -m venv .venv
  source .venv/bin/activate
  pip install -r requirements.txt
  ```

- No subas credenciales ni archivos sensibles (por ejemplo `bnc_session.json`).

## Flujo de trabajo (fork/branch)
1. Haz un fork del repositorio si no tienes acceso directo.
2. Crea una rama descriptiva desde `main`:
   - feature/nombre-corto
   - fix/numero-issue-breve
3. Haz commits claros y atómicos. Sigue el estilo: verbo en imperativo y referencia a la issue cuando aplique.

Ejemplo de mensaje de commit:
```
feat: añadir validación en client.py para X
fix(#123): corregir manejo de error en crypto_utils
```

## Estilo de código
- Para Python, sigue PEP8. Usa type hints cuando sea práctico.
- Añade docstrings (formato Google o reStructuredText) en funciones públicas.
- Si añades dependencias, incluye la entrada en `requirements.txt`.

## Tests y verificación
- Añade pruebas unitarias para la nueva funcionalidad cuando corresponda.
- Ejecuta las pruebas locales con pytest:

  ```bash
  pytest -q
  ```

- Asegúrate de que los cambios no rompan las funcionalidades existentes.

## Checklist para Pull Requests
- [ ] El PR tiene descripción clara y referencia a la issue (si aplica).
- [ ] Pruebas nuevas o actualizadas incluidas.
- [ ] Código formateado y chequeado contra linters (si aplican).
- [ ] No hay secretos ni datos sensibles en el diff.
- [ ] README/documentación actualizada cuando sea necesario.

## Reportar issues
Al abrir un issue, incluye:
- Descripción clara del problema o de la mejora propuesta.
- Pasos para reproducir (si hay un bug).
- Logs relevantes, traceback y entorno (SO, versión de Python, dependencias).

## Responsables / Mantenedores
- Los mantenedores revisarán PRs y pueden pedir cambios antes de fusionar.

## Contacto
- Abre un issue para discutir cambios grandes antes de implementarlos.

---
Gracias por colaborar — tu aporte ayuda a que este proyecto mejore y sea más robusto.
